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
            board = Board(q, call)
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
    if not path.exists() and args.action not in ("record", "pause") and not getattr(args, "session", None):
        return {"status": "empty", "pending": []}
    q = Outbox(root, binding)
    with closing(q.db):
        if args.action == "_worker":
            worker(q)
            return
        if args.action == "status":
            return q.status(args.key)
        if args.action == "record":
            if args.session:
                q.control("open", args.session)
            result = q.record(args.key, args.title, args.summary, args.state, args.issue,
                              args.parent, args.before, args.after)
        else:
            q.control(args.action, getattr(args, "session", None))
            result = "paused" if q.paused() else "pending" if q.next_due() is not None else "empty"
        if not q.paused():
            try:
                launch(q)
            except OSError:
                return {"status": "saved_locally", "error": "worker_unavailable"}
        return {"status": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True,
                                metavar="{open,record,status,flush,pause,resume}")
    for name in ("open", "record", "status", "flush", "pause", "resume", "_worker"):
        c = sub.add_parser(name)
        c.add_argument("--workspace", default=".")
        if name in ("open", "record"):
            c.add_argument("--session", help="Stable client session ID for repeated startup events")
        if name == "status":
            c.add_argument("--key", help="Show the latest pending or delivered outcome")
        if name == "record":
            for field in ("key", "title", "summary"):
                c.add_argument("--" + field, required=True)
            c.add_argument("--state", choices=["progress", *sorted(URGENT)], default="progress")
            c.add_argument("--issue")
            c.add_argument("--parent")
            for role in ("before", "after"):
                c.add_argument("--" + role, type=Path, help="Approved PNG or JPEG screenshot")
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
