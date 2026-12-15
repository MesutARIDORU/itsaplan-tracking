from argparse import Namespace
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import capture
import project
import sync
from mcp_client import SyncError
from outbox import Outbox, RETRY


class Stub:
    def __init__(self):
        self.calls = []
        self.items = {}
        self.files = []
        self.comments = []
        self.project = {"project": {"id": 1, "key": "K", "teamRef": "demo", "ref": "demo.K"},
                        "columns": [{"id": i, "stateType": s} for i, s in enumerate(
                            ("unstarted", "started", "completed", "canceled"))], "labels": []}
        self.interceptor = lambda method: None

    @contextmanager
    def connect(self, endpoint):
        yield self.call

    def call(self, method, a):
        self.calls.append((method, a))
        self.interceptor(method)
        if method == "get_project":
            return json.loads(json.dumps(self.project))
        if method == "get_issue_by_number":
            return self.items[a["sequenceNumber"]]
        if method == "get_issue":
            return self.items[a["issueId"]]
        if method in ("search_issues", "list_issues"):
            hits = [i.copy() for i in self.items.values()
                    if a.get("q", "").casefold() in i["title"].casefold()
                    and i["columnId"] == a.get("columnId", i["columnId"])]
            return hits[:a.get("limit", 50)]
        if method == "create_label":
            label = {"id": 83, "name": a["name"], "projectId": 1}
            self.project["labels"].append(label)
            return label
        if method == "create_issue":
            return self.add(len(self.items) + 1, **a)
        if method == "list_issue_activity":
            return {"items": self.comments}
        if method == "add_comment":
            self.comments.append(dict(a, id=len(self.comments) + 1))
            return self.comments[-1]
        if method == "list_attachments":
            return self.files.copy()
        if method == "add_attachment":
            self.files.append(dict(a, id=len(self.files) + 1))
            return self.files[-1]
        if method == "update_issue":
            self.items[a["issueId"]].update(a)
            return self.items[a["issueId"]]
        raise AssertionError(method)

    def add(self, number, **fields):
        item = dict(id=number, identifier="K-" + str(number), projectId=1, columnId=0, title="Human")
        item.update(fields)
        self.items[number] = item
        return item

    def count(self, name):
        return sum(m == name for m, _ in self.calls)


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.root = self.home / "project"
        self.root.mkdir()
        self.now = 1000
        for target, options in (("pathlib.Path.home", {"return_value": self.home}),
                                ("time.time", {"side_effect": lambda: self.now})):
            stub = patch(target, **options)
            stub.start()
            self.addCleanup(stub.stop)
        binding = project.bind(Namespace(workspace=self.root, site="https://example.test", endpoint=None,
                                         separate_endpoint=False, key="K", id=1, name="Demo",
                                         team="demo", ref="demo.K", project_url=None, replace=False))
        self.q = Outbox(self.root, binding)
        self.addCleanup(self.q.db.close)
        self.board = Stub()

    def drain(self):
        sync.drain(self.q, self.board.connect)

    def record(self, summary="Work approved", **kw):
        return self.q.record("one", "Deliver a report", summary, **kw)

    def capture_args(self, **overrides):
        fields = dict(key="one", before=None, proposal=None, after=None, url=None, selector=None,
                      width=1280, height=800, new_screen=False, discard=False, title="Deliver a report",
                      summary="Verified", state="done", issue=None, parent=None)
        return Namespace(**{**fields, **overrides})

    def test_staged_ui_survives_restart_and_only_ships_with_done(self):
        first = self.home / "before.png"
        first.write_bytes((ROOT / "assets/bakelor-itsaplan.png").read_bytes())
        final = ROOT / "assets/bakelor-itsaplan-dark.png"
        proposal = ROOT / "assets/bakelor-itsaplan@2x.png"
        args = self.capture_args(before=first, proposal=proposal)
        self.assertEqual(capture.stage(self.q, args), "staged")
        first.unlink()
        self.assertEqual(capture.stage(self.q, self.capture_args(before=final)), "already_captured")
        self.assertFalse(self.q.next_due())
        self.record()
        self.q.control("open")
        self.drain()
        self.assertFalse(self.board.files)
        self.assertEqual(self.board.count("list_attachments"), 0)
        reopened = Outbox(self.root, self.q.binding)
        self.addCleanup(reopened.db.close)
        self.assertEqual(reopened.status("one")["captures"][0]["proposal"], 1)
        self.assertEqual(capture.record(reopened, self.capture_args(after=final)), ("queued", None))
        self.assertFalse(self.q.staged("one"))
        self.drain()
        self.assertEqual([f["filename"].split("-")[0] for f in self.board.files],
                         ["before", "proposal", "after"])
        self.assertEqual({f["issueId"] for f in self.board.files}, {1})
        self.assertFalse(self.q.one("SELECT 1 FROM images"))
        self.assertEqual(capture.record(reopened, self.capture_args(after=final)), ("unchanged", None))
        self.drain()
        self.assertEqual(self.board.count("add_attachment"), 3)

    def test_missing_view_preserves_baseline_and_does_not_hold_up_delivery(self):
        args = self.capture_args(url="http://127.0.0.1:8083/report", selector="#report")
        with patch.object(capture, "render", return_value=ROOT / "assets/bakelor-itsaplan.png"):
            capture.stage(self.q, args)
        with patch.object(capture, "render", side_effect=capture.CaptureError("view_unavailable")):
            self.assertEqual(capture.record(self.q, args), ("queued", "view_unavailable"))
        self.drain()
        self.assertEqual(self.board.count("create_issue"), 1)
        self.assertFalse(self.board.files)
        self.assertTrue(self.q.staged("one"))
        args.after = ROOT / "assets/bakelor-itsaplan-dark.png"
        self.assertEqual(capture.record(self.q, args), ("queued", None))
        self.drain()
        self.assertEqual(len(self.board.files), 2)
        self.assertEqual(self.board.count("create_issue"), 1)
        self.assertEqual(self.board.count("add_comment"), 0)

    def test_incomplete_or_identical_view_is_not_a_pair(self):
        original = ROOT / "assets/bakelor-itsaplan.png"
        capture.stage(self.q, self.capture_args(before=original))
        self.assertEqual(capture.record(self.q, self.capture_args())[1], "after_required")
        self.assertEqual(capture.record(self.q, self.capture_args(after=original))[1], "unchanged_view")
        self.assertTrue(self.q.staged("one"))
        self.assertFalse(self.q.one("SELECT 1 FROM images"))

    def test_retries_do_not_send_partial_images_or_replace_the_original(self):
        first = ROOT / "assets/bakelor-itsaplan.png"
        other = ROOT / "assets/bakelor-itsaplan@2x.png"
        final = ROOT / "assets/bakelor-itsaplan-dark.png"
        with self.assertRaises(ValueError):
            capture.record(self.q, self.capture_args(state="progress", before=first))
        capture.stage(self.q, self.capture_args(before=first))
        dest = capture.final_path(self.q, self.q.staged("one"))
        dest.write_bytes(b"incomplete")
        self.assertEqual(capture.record(self.q, self.capture_args(before=first, detail=[other])),
                         ("queued", "invalid_after"))
        self.drain()
        self.assertFalse(self.board.files)
        self.assertTrue(self.q.staged("one"))
        dest.write_bytes(final.read_bytes())
        with self.assertRaises(ValueError):
            capture.record(self.q, self.capture_args(before=other))
        self.assertTrue(dest.exists())
        self.assertEqual(capture.record(self.q, self.capture_args()), ("queued", None))
        self.drain()
        self.assertEqual(len(self.board.files), 2)
        self.assertFalse(self.q.evidence_gaps())
        self.assertFalse(dest.exists())

    def test_client_destination_is_private_and_isolated_and_discarded(self):
        original = ROOT / "assets/bakelor-itsaplan.png"
        capture.stage(self.q, self.capture_args(before=original))
        dest = capture.final_path(self.q, self.q.staged("one"))
        capture.stage(self.q, self.capture_args(key="two", before=original))
        other = capture.final_path(self.q, self.q.staged("two"))
        self.assertNotEqual(dest, other)
        dest.write_bytes((ROOT / "assets/bakelor-itsaplan-dark.png").read_bytes())
        self.assertEqual(capture.record(self.q, self.capture_args(key="two"))[1], "after_required")
        self.assertTrue(self.q.staged("two"))
        with self.assertRaises(ValueError):
            capture.record(self.q, self.capture_args(no_ui=True))
        self.q.control("pause")
        self.assertEqual(capture.record(self.q, self.capture_args())[0], "paused")
        self.assertTrue(dest.is_file())
        self.q.control("resume")
        capture.stage(self.q, self.capture_args(discard=True))
        self.assertFalse(dest.exists())
        self.assertFalse(self.q.one("SELECT 1 FROM images"))

    def test_correction_on_existing_issue_clears_gap_without_reposting(self):
        original = ROOT / "assets/bakelor-itsaplan.png"
        final = ROOT / "assets/bakelor-itsaplan-dark.png"
        extra = ROOT / "assets/bakelor-itsaplan@2x.png"
        self.assertEqual(capture.record(self.q, self.capture_args())[1], "capture_not_started")
        self.drain()
        self.assertTrue(self.q.evidence_gaps())
        args = self.capture_args(before=original, after=final, detail=[extra, extra])
        self.assertEqual(capture.record(self.q, args), ("queued", None))
        self.assertEqual(self.q.status("one")["outcome"]["queuedImages"], 3)
        self.drain()
        self.assertEqual(capture.record(self.q, args), ("unchanged", None))
        self.assertFalse(self.q.evidence_gaps())
        self.assertEqual(self.q.status("one")["outcome"]["confirmedImages"], 3)
        self.assertEqual(self.board.count("create_issue"), 1)
        self.assertEqual(self.board.count("add_comment"), 0)
        self.assertEqual(self.board.count("add_attachment"), 3)
        detail = self.capture_args(detail=[ROOT / "assets/bakelor-itsaplan-dark@2x.png"])
        self.assertEqual(capture.record(self.q, detail), ("queued", None))
        self.drain()
        self.assertEqual(capture.record(self.q, detail), ("unchanged", None))
        self.assertEqual(self.board.count("add_attachment"), 4)
        self.assertEqual(self.board.count("add_comment"), 0)

    def test_ui_capture_respects_pause_key_and_discard(self):
        self.q.control("pause")
        args = self.capture_args(url="http://localhost:8083/report", selector="#report")
        with patch.object(capture, "render") as render:
            self.assertEqual(capture.stage(self.q, args), "paused")
            self.q.control("resume")
            args.new_screen = True
            self.assertEqual(capture.stage(self.q, args), "staged")
            self.assertFalse(self.q.status("one")["captures"][0]["before"])
            capture.record(self.q, self.capture_args(key="other"))
            args.selector = "#different"
            with self.assertRaises(ValueError):
                capture.stage(self.q, args)
            self.assertEqual(capture.stage(self.q, self.capture_args(discard=True)), "discarded")
            self.assertFalse(self.q.status()["captures"])
            render.assert_not_called()

    def test_no_sensitive_or_remote_capture_targets(self):
        for url in ("https://example.com", "http://localhost@other.test", "file:///etc/hosts",
                    "http://name:pass@localhost", "http://localhost:8083/?key=secret",
                    "https://127.0.0.1/#session", "http://localhost.example.com"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                capture.recipe(url, "section", 1200, 800)
        with self.assertRaises(ValueError):
            capture.recipe("http://localhost", "", 1280, 900)

    def test_upgrade_existing_queue_preserves_pending_work(self):
        self.record("Pending")
        self.q.db.executescript("DROP TABLE captures; PRAGMA user_version=1;")
        reopened = Outbox(self.root, self.q.binding)
        self.addCleanup(reopened.db.close)
        self.assertEqual(reopened.status()["pending"][0]["key"], "one")
        self.assertFalse(reopened.staged("one"))

    def test_hourly_snapshot_not_debounce_and_no_idle_requests(self):
        self.drain()
        self.record()
        for i in range(1, 60):
            self.now += 60
            self.record(f"Latest result {i}")
            self.drain()
        self.assertFalse(self.board.calls)
        self.assertEqual(len(self.q.status()["pending"]), 1)
        self.now += 60
        self.drain()
        self.assertEqual(self.board.items[1]["description"], "Latest result 59")
        self.assertEqual(self.board.items[1]["labelIds"], [83])
        self.assertEqual(self.board.count("create_issue"), 1)
        self.assertEqual(self.record("Latest result 59"), "unchanged")
        before = self.board.calls.copy()
        self.now += 10000
        self.drain()
        self.assertEqual(self.board.calls, before)
        self.assertEqual(self.q.status()["pending"], [])

    def test_open_before_hour_and_new_deadline(self):
        self.record()
        self.now += 300
        other = Outbox(self.root, self.q.binding)
        self.addCleanup(other.db.close)
        other.control("open", "new-session")
        sync.drain(other, self.board.connect)
        self.assertEqual(self.board.count("create_issue"), 1)
        self.record("One material change")
        other.control("open", "new-session")
        self.now += 3599
        self.drain()
        self.assertFalse(self.board.comments)
        self.now += 1
        self.drain()
        self.assertEqual([c["body"] for c in self.board.comments], ["One material change"])

    def test_immediate_transitions_and_existing_issue_without_relabel(self):
        existing = self.board.add(1, labelIds=[42], description="Human instructions")
        self.record(issue="K-1")
        for state, text in [("blocked", "Awaiting keys"), ("suspended", "Waiting for approval"),
                            ("done", "Verified offline")]:
            self.record(text, state=state)
            self.drain()
            self.assertEqual(self.board.comments[-1]["body"], text)
            self.assertIsNone(self.q.next_due())
        self.assertEqual(existing["columnId"], 2)
        self.assertEqual(existing["labelIds"], [42])
        self.assertEqual(existing["description"], "Human instructions")
        self.assertFalse(self.board.count("create_issue"))
        self.assertFalse(self.board.count("create_label"))
        self.assertEqual(self.board.count("update_issue"), 1)
        self.assertEqual(self.record("Verified offline", state="done"), "unchanged")

    def test_same_project_one_connection_reuse_ai_and_subtask(self):
        self.board.add(1)
        self.board.project["labels"].append({"id": 95, "name": "ai"})
        self.record(state="done", parent="K-1")
        self.q.record("second", "Second outcome", "Verified", state="done")
        self.drain()
        self.assertEqual(self.board.count("get_project"), 1)
        self.assertFalse(self.board.count("create_label"))
        self.assertEqual(self.board.items[2]["parentId"], 1)
        self.assertEqual(self.board.items[2]["labelIds"], [95])
        self.assertEqual(self.board.items[3]["columnId"], 2)

    def test_pause_stops_pending_and_inflight_writes(self):
        self.record()
        self.q.control("pause")
        self.q.control("open")
        self.q.control("flush")
        self.assertEqual(self.record(state="done"), "paused")
        self.now += 7200
        self.drain()
        self.assertFalse(self.board.calls)
        self.q.control("resume")
        self.board.interceptor = lambda name: self.q.control("pause") if name == "search_issues" else None
        self.drain()
        self.assertFalse(self.board.count("create_label"))
        self.assertFalse(self.board.count("create_issue"))
        self.assertTrue(self.q.status()["paused"])

    def test_endpoint_changed_and_wrong_project_rejected(self):
        self.record(state="done")
        file = self.root / ".itsaplan/project.json"
        saved = file.read_bytes()
        file.write_text(json.dumps(dict(self.q.binding, endpoint="https://other.example/api/mcp")))
        self.drain()
        self.assertFalse(self.board.calls)
        file.write_bytes(saved)
        self.board.project["project"]["id"] = 2
        self.drain()
        self.assertEqual(self.q.status()["pending"][0]["error"], "project_mismatch")
        self.assertEqual(len(self.board.calls), 1)

    def test_retries_bounded_and_never_log_errors_or_drop_data(self):
        self.record(state="done")
        def offline(name):
            raise OSError("Private information")
        self.board.interceptor = offline
        for delay in RETRY:
            self.drain()
            self.assertEqual(self.q.next_due(), self.now + delay)
            self.now += delay
        self.drain()
        self.assertIsNone(self.q.next_due())
        self.assertNotIn(b"Private information", self.q.path.read_bytes())
        self.board.interceptor = lambda _: None
        self.q.control("open")
        self.drain()
        self.assertEqual(self.board.count("create_issue"), 1)

    def test_create_timeout_reconciled_after_server_success(self):
        self.record(state="done")
        def dropped(name):
            if name == "create_issue":
                self.board.add(1, title="Deliver a report", columnId=2, description="Work approved")
                raise SyncError("client_timeout", True)
        self.board.interceptor = dropped
        self.drain()
        self.now += 60
        self.drain()
        self.assertEqual(self.board.count("create_issue"), 1)
        self.assertEqual(self.q.status()["pending"], [])
        self.assertFalse(self.board.comments)

    def test_unconfirmed_create_never_replayed(self):
        self.record(state="done")
        def uncertain(name):
            if name == "create_issue":
                raise OSError("Response lost")
        self.board.interceptor = uncertain
        self.drain()
        self.q.control("flush")
        self.drain()
        self.assertEqual(self.board.count("create_issue"), 1)
        self.assertEqual(self.q.status()["pending"][0]["error"], "check_create")

    def test_new_data_during_request_survives_ack(self):
        self.record(state="blocked")
        def edit(method):
            if method == "create_issue":
                self.record("Resolved and verified", state="done")
        self.board.interceptor = edit
        self.drain()
        self.assertEqual(self.q.ready()[0]["summary"], "Resolved and verified")
        self.drain()
        self.assertEqual(self.board.count("create_issue"), 1)
        self.assertEqual(self.board.items[1]["columnId"], 2)
        self.assertFalse(self.q.ready())

    def test_screenshots_snapshot_dedup_recover_and_cleanup(self):
        source = self.home / "example.png"
        source.write_bytes((ROOT / "assets/bakelor-itsaplan.png").read_bytes())
        self.record(before=source)
        self.record("Measured result", state="done", after=source)
        source.unlink()
        def lost(method):
            if method == "list_attachments":
                raise TimeoutError
        self.board.interceptor = lost
        self.drain()
        self.assertEqual(self.q.status()["pending"][0]["images"], 2)
        self.board.interceptor = lambda _: None
        self.now += 60
        self.drain()
        self.assertEqual(self.board.count("create_issue"), 1)
        self.assertEqual(len(self.board.files), 1)
        self.assertTrue(self.board.files[0]["contentBase64"].startswith("/9j/"))
        self.assertEqual(self.board.files[0]["contentType"], "image/jpeg")
        self.assertFalse(self.q.one("SELECT 1 FROM images"))
        self.assertFalse(self.q.status()["pending"])
        self.assertEqual(self.record("Measured result", state="done", after=ROOT / "assets/bakelor-itsaplan.png"),
                         "unchanged")

    def test_no_state_change_when_ambiguous_or_children_open(self):
        self.board.add(1, title="Deliver a report", subtasks=[{"columnId": 1}])
        self.board.add(2, title="Deliver a report")
        self.record(state="done")
        self.drain()
        self.assertEqual(self.q.status()["pending"][0]["error"], "select_issue")
        self.record(state="done", issue="K-1")
        self.drain()
        self.assertEqual(self.q.status()["pending"][0]["error"], "open_subtasks")
        self.assertFalse(self.board.count("update_issue"))

    def test_fifty_related_issues_do_not_block_a_new_title(self):
        for i in range(1, 51):
            self.board.add(i, title=f"Deliver a report for {i}")
        self.record(state="done")
        self.drain()
        self.assertEqual(self.q.status("one")["outcome"]["issue"], "K-51")
        self.assertEqual(self.board.count("create_issue"), 1)

    def test_exact_match_beyond_default_search_page(self):
        for i in range(1, 71):
            self.board.add(i, title=f"Deliver a report for {i}")
        self.board.add(71, title="Deliver a report")
        self.record(state="done")
        self.drain()
        self.assertEqual(self.q.status("one")["outcome"]["issue"], "K-71")
        self.assertFalse(self.board.count("create_issue"))

    def test_batch_reuses_compact_titles_and_sees_its_own_creates(self):
        for i in range(1, 212):
            self.board.add(i, title=f"Related task {i}")
        for i in range(15):
            self.q.record(str(i), f"Work {i}", "Verified", state="done")
        self.q.record("repeat", "Work 0", "Verified", state="done")
        self.drain()
        self.assertEqual(self.board.count("list_issues"), 1)
        self.assertEqual(self.board.count("search_issues"), 0)
        self.assertEqual(self.board.count("create_issue"), 15)
        self.assertEqual(self.q.status("repeat")["outcome"]["error"], "issue_closed")
        self.assertEqual(len(self.q.status()["pending"]), 1)

    def test_project_at_limit_checks_columns_before_matching(self):
        for i in range(1, 501):
            self.board.add(i, title=f"Deliver a report for {i}", columnId=i % 2)
        self.board.add(501, title="Deliver a report")
        self.record(state="done")
        self.drain()
        self.assertEqual(self.q.status("one")["outcome"]["issue"], "K-501")
        self.assertFalse(self.board.count("create_issue"))

    def test_incomplete_search_does_not_create_or_move(self):
        self.board.add(1, title="Deliver a report")
        for i in range(2, 501):
            self.board.add(i, title=f"Deliver a report for {i}")
        self.board.add(501, title="Deliver a report")
        self.record(state="done")
        self.drain()
        self.assertEqual(self.q.status("one")["outcome"]["error"], "incomplete_search")
        self.assertFalse(self.board.count("create_issue"))
        self.assertFalse(self.board.count("update_issue"))

    def test_changed_title_is_not_updated_from_stale_search(self):
        self.board.add(1, title="Deliver a report")
        def rename(method):
            if method == "get_issue":
                self.board.items[1]["title"] = "Someone else's work"
        self.board.interceptor = rename
        self.record(state="done")
        self.drain()
        self.assertEqual(self.q.status("one")["outcome"]["error"], "issue_mismatch")
        self.assertFalse(self.board.count("add_comment"))
        self.assertFalse(self.board.count("update_issue"))

    def test_other_delivery_and_edits_keep_the_original_hour(self):
        self.record()
        self.now += 200
        self.q.record("incident", "Export", "Waiting for access", state="blocked")
        self.drain()
        self.assertEqual(self.board.count("create_issue"), 1)
        self.assertFalse(self.q.status("incident")["outcome"]["pending"])
        self.assertEqual(self.q.status("incident")["outcome"]["issue"], "K-1")
        self.now += 400
        self.q.record("incident", "Export", "Waiting for test access", state="blocked")
        self.record("Updated result")
        self.q.record("other", "Another feature", "Scope agreed")
        self.assertEqual({item["due"] for item in self.q.status()["pending"]}, {4600})
        self.assertEqual(len(self.q.status()["pending"]), 3)
        self.now = 4600
        self.drain()
        self.assertEqual(self.board.count("get_project"), 2)
        self.assertFalse(self.q.status()["pending"])

    def test_record_immediately_after_reopening_does_not_postpone_recovery(self):
        self.q.control("open", "old")
        self.record()
        self.q.control("open", "old")
        self.assertEqual(self.q.next_due(), 4600)
        self.now += 40
        self.q.control("open", "new")
        self.record("A fresh observation")
        self.drain()
        self.assertEqual(self.board.items[1]["description"], "A fresh observation")
        self.record("Subsequent update")
        self.assertEqual(self.q.next_due(), self.now + 3600)

    def test_existing_history_survives_lost_acknowledgement(self):
        self.board.add(1)
        self.record("Ready for review", issue="K-1", state="done")
        def dropped(method):
            if method == "add_comment":
                self.board.comments.append({"body": "Ready for review", "issueId": 1})
                raise TimeoutError
        self.board.interceptor = dropped
        self.drain()
        self.now += 60
        self.drain()
        self.assertEqual(self.board.count("add_comment"), 1)
        self.assertEqual(self.board.count("update_issue"), 1)
        self.assertFalse(self.q.status()["pending"])

    def test_privacy_guards(self):
        with self.assertRaises(ValueError):
            self.record("x" * 601)
        with self.assertRaises(ValueError):
            self.record(issue="OTHER-9")
        with self.assertRaises(ValueError):
            self.record(before=ROOT / "SKILL.md")
        self.assertFalse(self.q.status()["pending"])
        self.assertFalse(self.board.calls)
