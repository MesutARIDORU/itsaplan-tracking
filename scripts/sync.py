"""Queue milestones locally. Only the detached worker communicates with the board."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

from common import locked, workspace_root
from outbox import Outbox, binding_for, database_path, URGENT


def failure(error):
    import http.client
    from mcp_client import SyncError
    if isinstance(error, SyncError):
        return str(error), error.retryable
    if isinstance(error, (OSError, subprocess.TimeoutExpired, http.client.HTTPException)):
        return "connection_failed", True
    # Never persist server responses, paths, environment, transport errors or credentials.
    return "delivery_needs_review", False


def drain(q, connection=None):
    jobs = q.ready()
    if not jobs or not q.allowed():
        return
    from board import Board
    from mcp_client import connect
    completed = 0
    try:
        with (connection or connect)(q.binding["endpoint"]) as call:
            board = Board(q, call, batch=sum(not job["issue"] and job["state"] != "plan" for job in jobs) > 1)
            for job in jobs:
                if not q.allowed():
                    return
                try:
                    board.deliver(job)
                except Exception as error:
                    reason, retry = failure(error)
                    if retry or reason in ("authorization_required", "tracking_disabled", "client_action_required"):
                        raise
                    q.fail(job, reason, False)
                completed += 1
    except Exception as error:
        if q.allowed():
            for job in jobs[completed:]:
                q.fail(job, *failure(error))


def worker(q):
    # Idle waits observe only local SQLite changes. Exit as soon as no work is scheduled.
    while True:
        try:
            with locked(q.path, blocking=False):
                while not q.paused():
                    version = q.one("PRAGMA data_version")[0]
                    due = q.next_due()
                    if due is None:
                        break
                    while due > time.time():
                        time.sleep(max(0, min(2, due - time.time())))
                        if version != q.one("PRAGMA data_version")[0]:
                            break
                    if not q.allowed():
                        return
                    if due <= time.time():
                        drain(q)
        except (BlockingIOError, PermissionError):
            return
        # A record arriving while the worker was releasing its lock must not be stranded.
        if q.paused() or q.next_due() is None:
            return


def launch(q):
    if q.paused() or q.next_due() is None:
        return
    try:
        with locked(q.path, blocking=False):
            pass
    except (BlockingIOError, PermissionError):
        return
    opts = {"start_new_session": True} if os.name != "nt" else {
        "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS}
    subprocess.Popen([sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
                      "_worker", "--workspace", str(q.root), "--queue", q.path.parent.name],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     close_fds=True, cwd=Path.home(), **opts)


def run(args):
    root = Path(args.workspace).resolve(strict=True)
    if not (root / ".itsaplan/project.json").is_file():
        root = workspace_root(root)
    binding = binding_for(root)
    if not binding:
        return {"status": "unconfirmed"}
    path = database_path(root, binding)
    if args.action == "_worker" and args.queue != path.parent.name:
        return {"status": "binding_changed"}
    if not path.exists() and args.action not in ("open", "record", "plan", "capture", "pause") and not getattr(args, "session", None):
        return {"status": "empty", "pending": []}
    q = Outbox(root, binding)
    with closing(q.db):
        if args.action == "_worker":
            worker(q)
            return
        if args.action == "status":
            return q.status(args.key)
        if args.action == "capture":
            from capture import CaptureError, stage, final_path
            try:
                receipt = {"status": stage(q, args)}
                if receipt["status"] in ("staged", "already_captured"):
                    output = final_path(q, q.staged(args.key))
                    if output:
                        receipt["afterPath"] = str(output)
                return receipt
            except CaptureError as exc:
                return {"status": "capture_failed", "warning": str(exc)}
        receipt = {}
        if args.action in ("record", "plan"):
            from planning import options
            args.plan = options(args, binding["key"])
            if args.session:
                q.control("open", args.session)
        if args.action == "plan":
            title = args.initiative or args.cycle
            result = q.record(args.key, title, args.goal or title, "plan", plan=args.plan)
        elif args.action == "record":
            from capture import record
            result, warning = record(q, args)
            if warning:
                receipt["warning"] = warning
            if args.state == "done" and not q.paused() and not args.no_ui:
                outcome = q.status(args.key)["outcome"]
                if outcome:
                    receipt.update({k: outcome[k] for k in ("queuedImages", "confirmedImages")})
        else:
            q.control(args.action, getattr(args, "session", None))
            result = "paused" if q.paused() else "pending" if q.next_due() is not None else "empty"
        if not q.paused():
            if args.action == "open" or getattr(args, "session", None):
                from project import refresh_rules
                try:
                    if q.allowed():
                        refresh_rules(root)
                except (OSError, ValueError):
                    receipt["rulesWarning"] = "workspace_instructions_unchanged"
                gaps = q.evidence_gaps()
                if gaps:
                    receipt["missingEvidence"] = gaps
            try:
                launch(q)
            except OSError:
                return {"status": "saved_locally", "error": "worker_unavailable", **receipt}
        return {"status": result, **receipt}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    names = ("open", "capture", "record", "plan", "status", "flush", "pause", "resume")
    sub = parser.add_subparsers(dest="action", required=True, metavar="{" + ",".join(names) + "}")
    for name in (*names, "_worker"):
        c = sub.add_parser(name)
        c.add_argument("--workspace", default=".")
        if name in ("open", "record", "plan"):
            c.add_argument("--session", help="Stable client session ID for repeated startup events")
        if name in ("record", "plan"):
            from planning import arguments
            arguments(c, standalone=name == "plan")
            c.add_argument("--key", required=True)
        if name == "status":
            c.add_argument("--key", help="Show the latest pending or delivered outcome")
        if name == "capture":
            c.add_argument("--key", required=True)
            source = c.add_mutually_exclusive_group(required=True)
            source.add_argument("--url", help="Local view to capture before editing and on verified completion")
            source.add_argument("--before", type=Path, help="Original UI captured by the client's browser or device")
            source.add_argument("--discard", action="store_true", help="Forget the unpublished capture for this key")
            c.add_argument("--selector", help="Unique CSS selector of the affected view")
            c.add_argument("--width", type=int, default=1440)
            c.add_argument("--height", type=int, default=900)
            c.add_argument("--new-screen", action="store_true", help="Only capture the new view on completion")
            c.add_argument("--proposal", type=Path, help="Approved design for this change")
        if name == "record":
            for field in ("title", "summary"):
                c.add_argument("--" + field, required=True)
            c.add_argument("--state", choices=["progress", *sorted(URGENT)], default="progress")
            c.add_argument("--issue")
            c.add_argument("--parent")
            for role in ("before", "proposal", "after"):
                c.add_argument("--" + role, type=Path, help="Approved PNG or JPEG screenshot")
            c.add_argument("--detail", type=Path, action="append", default=[],
                           help="Additional verified UI state for this outcome (repeatable)")
            c.add_argument("--no-ui", action="store_true", help="Confirm there was no visible UI change")
        if name == "_worker":
            c.add_argument("--queue", required=True)
    args = parser.parse_args()
    try:
        result = run(args)
        if result is not None:
            print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, sqlite3.Error) as exc:
        if isinstance(exc, ValueError):
            parser.error(str(exc))
        parser.error("Local outbox unavailable")


if __name__ == "__main__":
    main()
