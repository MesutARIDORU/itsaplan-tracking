"""Bound MCP transports for the worker. No model turn and no interactive prompts."""

from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import threading
import time
from urllib.parse import urlsplit

from common import normalized_url

TIMEOUT = 12


class SyncError(Exception):
    def __init__(self, reason, retryable=False):
        super().__init__(reason)
        self.retryable = retryable


def unpack(result):
    body = result.get("structuredContent")
    if body is None:
        text = next((x["text"] for x in result.get("content", []) if x.get("type") == "text"), "")
        try:
            body = json.loads(text)
        except ValueError:
            raise SyncError("invalid_mcp_response")
    if not isinstance(body, dict) or body.get("ok") is not True or result.get("isError"):
        code = body.get("status") if isinstance(body, dict) else None
        if code in (401, 403):
            raise SyncError("authorization_required")
        raise SyncError("mcp_rejected", code in (408, 429, 500, 502, 503, 504))
    return body["data"]


class Codex:
    """Use the client's registered login through tool RPC, without exporting credentials."""
    def __init__(self, endpoint):
        exe = shutil.which("codex")
        if not exe:
            raise SyncError("worker_login_required")
        # Never load configuration from the tracked repository.
        options = dict(cwd=Path.home(), stderr=subprocess.DEVNULL)
        result = subprocess.run([exe, "mcp", "list", "--json"], **options, timeout=TIMEOUT,
                                stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
        if result.returncode:
            raise SyncError("worker_login_required")
        aliases = [s["name"] for s in json.loads(result.stdout)
                   if s.get("enabled", True) and (s.get("transport") or {}).get("url") == endpoint]
        if len(aliases) != 1:
            raise SyncError("worker_login_required")
        self.alias = aliases[0]
        self.process = subprocess.Popen([exe, "app-server"], **options,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.messages = Queue()
        self.seq = 0
        threading.Thread(target=self._read, daemon=True).start()
        try:
            self.rpc("initialize", {"clientInfo": {"name": "itsaplan_sync", "version": "1.2.0"},
                                    "capabilities": {"experimentalApi": True}})
            self.send({"method": "initialized"})
            # The app server scopes MCP tools to a thread. No turn/start or agent invocation.
            result = self.rpc("thread/start", {"ephemeral": True, "cwd": str(Path.home()),
                                               "sandbox": "read-only"})
            self.thread = result["thread"]["id"]
        except Exception:
            self.close()
            raise

    def _read(self):
        try:
            for line in self.process.stdout:
                msg = json.loads(line)
                if "id" in msg:
                    self.messages.put(msg)
        finally:
            self.messages.put(None)

    def send(self, msg):
        self.process.stdin.write(json.dumps(msg).encode() + b"\n")
        self.process.stdin.flush()

    def rpc(self, method, params):
        self.seq += 1
        self.send({"id": self.seq, "method": method, "params": params})
        try:
            msg = self.messages.get(timeout=TIMEOUT)
        except Empty:
            raise SyncError("client_timeout", True)
        if msg is None:
            raise SyncError("client_unavailable", True)
        if msg.get("method") or msg.get("id") != self.seq:
            raise SyncError("client_action_required")
        if "error" in msg:
            raise SyncError("client_rpc_error", True)
        return msg["result"]

    def call(self, name, args):
        return unpack(self.rpc("mcpServer/tool/call", {"threadId": self.thread, "server": self.alias,
                                                      "tool": name, "arguments": args}))

    def close(self):
        self.process.terminate()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdin.close()
        self.process.stdout.close()


class Http:
    """Streamable HTTP with an explicitly endpoint-scoped bearer supplied by the user."""
    def __init__(self, endpoint):
        if not os.environ.get("ITSAPLAN_MCP_URL") or normalized_url(os.environ["ITSAPLAN_MCP_URL"]) != endpoint:
            raise SyncError("worker_endpoint_mismatch")
        self.url = urlsplit(endpoint)
        self.headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                        "Authorization": "Bearer " + os.environ["ITSAPLAN_MCP_TOKEN"]}
        self.seq = 0
        info = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                       "clientInfo": {"name": "itsaplan-sync", "version": "1.2.0"}})
        self.headers["MCP-Protocol-Version"] = info["protocolVersion"]
        self.rpc("notifications/initialized", {}, notify=True)

    def rpc(self, method, params, notify=False):
        self.seq += 1
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            msg["id"] = self.seq
        factory = http.client.HTTPSConnection if self.url.scheme == "https" else http.client.HTTPConnection
        conn = factory(self.url.hostname, self.url.port, timeout=TIMEOUT)
        try:
            conn.request("POST", self.url.path or "/", json.dumps(msg).encode(), self.headers)
            res = conn.getresponse()
            if res.status in (401, 403):
                raise SyncError("authorization_required")
            if not 200 <= res.status < 300:
                raise SyncError("transport_rejected", res.status in (408, 429) or res.status >= 500)
            if method == "initialize" and res.getheader("Mcp-Session-Id"):
                self.headers["Mcp-Session-Id"] = res.getheader("Mcp-Session-Id")
            if notify:
                return
            if res.getheader("Content-Type", "").startswith("text/event-stream"):
                deadline = time.monotonic() + TIMEOUT
                data = []
                for line in res:
                    if time.monotonic() > deadline:
                        raise SyncError("transport_timeout", True)
                    if line.startswith(b"data:"):
                        data.append(line[5:].strip())
                    if not line.strip() and data:
                        response = json.loads(b"\n".join(data))
                        data.clear()
                        if response.get("id") == self.seq:
                            break
                else:
                    raise SyncError("transport_disconnected", True)
            else:
                response = json.loads(res.read(8 * 1024 * 1024))
            if response.get("id") != self.seq or "error" in response:
                raise SyncError("invalid_mcp_response")
            return response["result"]
        finally:
            conn.close()

    def call(self, name, args):
        return unpack(self.rpc("tools/call", {"name": name, "arguments": args}))


@contextmanager
def connect(endpoint):
    client = Http(endpoint) if os.environ.get("ITSAPLAN_MCP_TOKEN") else Codex(endpoint)
    try:
        yield client.call
    finally:
        if isinstance(client, Codex):
            client.close()
