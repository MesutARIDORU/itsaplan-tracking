"""End-to-end checks with a temporary home and an isolated, loopback MCP stub."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import base64
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Event, Thread
import time
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/panel":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(self.server.html)
            return
        self.send_error(405)

    def do_DELETE(self):
        self.send_response(204)
        self.end_headers()

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        method = req["method"]
        if method == "notifications/initialized":
            self.send_response(202)
            self.end_headers()
            return
        if method == "initialize":
            result = {"protocolVersion": req["params"]["protocolVersion"], "capabilities": {"tools": {}},
                      "serverInfo": {"name": "demo", "version": "0.0.1"}}
        elif method == "tools/list":
            result = {"tools": [{"name": name, "description": "Stub", "inputSchema": {"type": "object"}}
                                for name in ("get_project", "search_issues", "create_issue", "list_cycles",
                                             "create_cycle", "list_initiatives", "create_initiative",
                                             "list_attachments", "add_attachment")]}
        elif method == "tools/call":
            params = req["params"]
            self.server.calls.append(params)
            name = params["name"]
            self.server.entered.set()
            self.server.release.wait(6)
            data = {"get_project": {"project": {"id": 1, "ref": "team.T", "teamRef": "team", "key": "T"},
                                    "labels": [{"id": 7, "name": "AI"}],
                                    "columns": [{"id": 2, "stateType": "started"},
                                                {"id": 3, "stateType": "completed"}]},
                    "search_issues": [],
                    "list_cycles": [],
                    "list_initiatives": {"items": [], "total": 0, "page": 1, "pageSize": 100},
                    "create_initiative": {**params["arguments"], "id": 56, "projectId": 1},
                    "create_cycle": {**params["arguments"], "id": 76, "projectId": 1, "status": "upcoming"},
                    "list_attachments": [],
                    "add_attachment": {"id": len(self.server.calls),
                                       "filename": params["arguments"].get("filename")},
                    "create_issue": {"id": 22, "projectId": 1, "columnId": params["arguments"].get("columnId"),
                                     "cycle": {"id": params["arguments"].get("cycleId")},
                                     "initiative": {"id": params["arguments"].get("initiativeId")},
                                     "identifier": "T-5"}}[name]
            body = {"status": 200, "ok": True, "data": data}
            result = {"content": [{"type": "text", "text": json.dumps(body)}], "structuredContent": body}
        else:
            result = {}
        raw = json.dumps({"jsonrpc": "2.0", "id": req["id"], "result": result}).encode()
        sse = self.server.sse and method == "tools/call"
        if sse:
            raw = b"event: message\ndata: " + raw + b"\n\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream" if sse else "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class WorkerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.root = self.home / "demo"
        self.root.mkdir()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.calls = []
        self.server.sse = True
        self.server.entered = Event()
        self.server.release = Event()
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.server.release.set)
        url = f"http://127.0.0.1:{self.server.server_port}"
        self.env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP") if k in os.environ}
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home), CODEX_HOME=str(self.home / ".codex"),
                        ITSAPLAN_MCP_URL=url + "/api/mcp", ITSAPLAN_MCP_TOKEN="fixture-only")
        self.run_helper("project.py", "bind", "--site", url, "--endpoint", url + "/api/mcp", "--team", "team", "--key", "T",
                        "--id", "1", "--name", "Test", "--ref", "team.T")

    def run_helper(self, helper, *args):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / helper), *args, "--workspace", str(self.root)],
                                env=self.env, cwd=self.root, text=True, capture_output=True, timeout=14)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def sync(self, *args):
        return self.run_helper("sync.py", *args)

    def wait_for_delivery(self, *extra, before_issue=()):
        for _ in range(100):
            status = self.sync("status")
            if not status["pending"] or status["pending"][0]["error"]:
                break
            time.sleep(0.1)
        self.assertEqual(status["pending"], [])
        self.assertEqual([c["name"] for c in self.server.calls],
                         ["get_project", "search_issues", *before_issue, "create_issue", *extra])

    def test_planning_is_delivered_by_the_detached_worker(self):
        receipt = self.sync("record", "--key", "delivery", "--title", "Export", "--state", "done",
                            "--summary", "Verified", "--no-ui", "--phase", "Pilot", "--cycle", "First rollout",
                            "--cycle-start", "2027-01-02", "--cycle-end", "2027-01-12")
        self.assertEqual(receipt, {"status": "queued"})
        self.assertTrue(self.server.entered.wait(5))
        self.assertTrue(self.sync("status")["pending"])
        self.server.release.set()
        self.wait_for_delivery(before_issue=("list_initiatives", "list_cycles", "create_initiative",
                                            "create_cycle"))
        state = self.sync("status", "--key", "delivery")["outcome"]
        self.assertEqual((state["initiativeId"], state["cycleId"], state["issue"]), (56, 76, "T-5"))

    def test_browser_pair_delivered_by_detached_worker(self):
        sys.path.insert(0, str(SCRIPTS))
        self.addCleanup(sys.path.pop, 0)
        from capture import browser_path, CaptureError
        try:
            from PIL import Image
            self.env["CHROME_BIN"] = browser_path()
        except (ImportError, CaptureError):
            self.skipTest("Requires Pillow and a local Chromium browser")
        if not shutil.which("node"):
            self.skipTest("Requires Node.js")
        self.server.html = (b'<style>#panel{width:50vw;height:100px;background:#a00}</style>'
                            b'<div id="panel">Original</div><p>Outside the captured area</p>')
        url = f"http://127.0.0.1:{self.server.server_port}/panel"
        draft = ["capture", "--key", "panel", "--url", url, "--selector", "#panel", "--width", "800"]
        self.assertEqual(self.sync(*draft)["status"], "staged")
        self.assertFalse(self.server.calls)
        self.server.html = self.server.html.replace(b"#a00", b"#0a0").replace(b"Original", b"Verified")
        self.assertEqual(self.sync(*draft)["status"], "already_captured")
        self.assertNotIn(url, json.dumps(self.sync("status")))
        result = self.sync("record", "--key", "panel", "--state", "done",
                           "--title", "Panel", "--summary", "Verified")
        self.assertEqual(result, {"status": "queued", "queuedImages": 2, "confirmedImages": 0})
        self.assertTrue(self.server.entered.wait(5))
        self.assertFalse(self.server.release.is_set())
        self.assertEqual(self.sync("status")["pending"][0]["images"], 2)
        self.server.release.set()
        self.wait_for_delivery("list_attachments", "add_attachment", "add_attachment")
        for call, label, channel in zip(self.server.calls[-2:], ("before", "after"), (0, 1)):
            args = call["arguments"]
            self.assertEqual(args["issueId"], 22)
            self.assertTrue(args["filename"].startswith(label + "-"))
            self.assertEqual(args["contentType"], "image/jpeg")
            with Image.open(BytesIO(base64.b64decode(args["contentBase64"]))) as image:
                self.assertEqual(image.size, (400, 100))
                self.assertGreater(image.getpixel((250, 75))[channel], 160)
        self.assertEqual(self.sync("status")["captures"], [])
        self.server.html = b'<form id="panel"><input type="password"></form>'
        blocked = self.sync("capture", "--key", "private", "--url", url, "--selector", "#panel")
        self.assertEqual(blocked, {"status": "capture_failed", "warning": "view_unavailable"})
        self.assertFalse(self.sync("status")["captures"])

    def test_client_pair_and_extra_view_are_queued_without_an_after_argument(self):
        assets = SCRIPTS.parent / "assets"
        before = assets / "bakelor-itsaplan.png"
        after = assets / "bakelor-itsaplan-dark.png"
        other = assets / "bakelor-itsaplan@2x.png"
        draft = ("capture", "--key", "ui", "--before", str(before))
        dest = Path(self.sync(*draft)["afterPath"])
        self.assertEqual(self.sync(*draft)["afterPath"], str(dest))
        self.assertFalse(dest.is_relative_to(self.root))
        dest.write_bytes(after.read_bytes())
        result = self.sync("record", "--key", "ui", "--state", "done", "--title", "List",
                           "--summary", "Verified", "--detail", str(other))
        self.assertEqual(result["queuedImages"], 3)
        self.assertFalse(dest.exists())
        self.server.release.set()
        self.wait_for_delivery("list_attachments", *["add_attachment"] * 3)
        self.assertEqual([c["arguments"]["filename"].split("-")[0] for c in self.server.calls[-3:]],
                         ["before", "after", "detail"])
        state = self.sync("status", "--key", "ui")["outcome"]
        self.assertEqual((state["confirmedImages"], state["queuedImages"]), (3, 0))
        self.assertFalse(self.sync("status")["missingEvidence"])

    def test_unclassified_text_completion_reports_gap_across_restarts(self):
        self.server.release.set()
        args = ("record", "--key", "missing", "--state", "done", "--title", "List", "--summary", "Ready")
        result = self.sync(*args)
        self.assertEqual(result["warning"], "capture_not_started")
        self.wait_for_delivery()
        gap = self.sync("open")["missingEvidence"][0]
        self.assertEqual((gap["issue"], gap["key"]), ("T-5", "missing"))
        self.assertEqual(self.sync(*args, "--no-ui")["status"], "unchanged")
        self.assertFalse(self.sync("status")["missingEvidence"])

    def test_detached_worker_does_not_hold_cli_or_database(self):
        self.assertEqual(self.sync("open")["status"], "empty")
        args = ["record", "--key", "test", "--title", "Test", "--summary", "Approved"]
        self.assertEqual(self.sync(*args, "--session", "first")["status"], "queued")
        self.assertEqual(self.sync(*args, "--session", "first")["status"], "unchanged")
        self.assertFalse(self.server.entered.is_set())
        self.sync(*args, "--session", "reopened")
        self.assertTrue(self.server.entered.wait(5))
        # The server still hasn't answered. Both commands must return independently.
        self.assertTrue(self.sync("status")["pending"])
        self.assertEqual(self.sync(*args)["status"], "unchanged")
        self.assertFalse(self.server.release.is_set())
        self.server.release.set()
        self.wait_for_delivery()
        self.assertNotIn(b"fixture-only", next(self.home.rglob("queue.sqlite3")).read_bytes())
        self.assertFalse(list(self.root.rglob("*.sqlite3")))

    @unittest.skipUnless(os.environ.get("ITSAPLAN_TEST_CODEX") == "1" and shutil.which("codex"),
                         "Requires an installed Codex CLI. Only uses a temporary client profile.")
    def test_codex_tool_rpc_with_isolated_profile(self):
        self.server.sse = False
        self.server.release.set()
        endpoint = self.env.pop("ITSAPLAN_MCP_URL")
        self.env.pop("ITSAPLAN_MCP_TOKEN")
        profile = self.home / ".codex"
        profile.mkdir()
        (profile / "config.toml").write_text('[mcp_servers.itsaplan]\nurl = "' + endpoint + '"\n')
        self.sync("record", "--key", "test", "--title", "Test", "--summary", "Verified", "--state", "done")
        self.wait_for_delivery()
