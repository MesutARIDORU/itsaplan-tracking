"""End-to-end checks with a temporary home and an isolated, loopback MCP stub."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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
                                for name in ("get_project", "search_issues", "create_issue")]}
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
                    "create_issue": {"id": 22, "projectId": 1, "columnId": params["arguments"].get("columnId"),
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
                                env=self.env, cwd=self.root, text=True, capture_output=True, timeout=8)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def sync(self, *args):
        return self.run_helper("sync.py", *args)

    def wait_for_delivery(self):
        for _ in range(100):
            status = self.sync("status")
            if not status["pending"] or status["pending"][0]["error"]:
                break
            time.sleep(0.1)
        self.assertEqual(status["pending"], [], str(self.server.calls))
        self.assertEqual([c["name"] for c in self.server.calls], ["get_project", "search_issues", "create_issue"])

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
