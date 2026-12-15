"""Exercise the real CLI parser and queue against the MCP planning response shapes."""

from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_sync
import project
import sync
from outbox import Outbox


class PlanningBoard(test_sync.Stub):
    def __init__(self):
        super().__init__()
        self.project["issueTypes"] = [{"id": 4, "name": "Task", "isDefault": True},
                                      {"id": 6, "name": "Bug"}]
        self.project["project"].update(cyclesEnabled=True, initiativesEnabled=True, checklistsEnabled=True)
        self.cycles = []
        self.initiatives = []
        self.lost = None
        self.page_size = 100

    def call(self, method, a):
        if method in ("create_issue", "update_issue"):
            row = super().call(method, a)
            for key, rows in (("initiative", self.initiatives), ("cycle", self.cycles)):
                if key + "Id" in row:
                    ident = row.pop(key + "Id")
                    row[key] = next(r for r in rows if r["id"] == ident)
            result = row
        elif method in ("list_cycles", "list_initiatives", "create_cycle", "create_initiative", "update_initiative",
                        "link_issues", "create_checklist", "create_checklist_items", "update_checklist_item"):
            self.calls.append((method, a))
            if method == "list_cycles":
                result = self.cycles
            elif method == "list_initiatives":
                size = min(a["pageSize"], self.page_size)
                start = (a["page"] - 1) * size
                result = dict(items=self.initiatives[start:start + size], page=a["page"], pageSize=size,
                              total=len(self.initiatives))
            elif method == "create_cycle":
                result = dict(a, id=len(self.cycles) + 20, projectId=1, status="upcoming", completedAt=None)
                self.cycles.append(result)
            elif method == "create_initiative":
                result = dict(a, id=len(self.initiatives) + 10, projectId=1)
                self.initiatives.append(result)
            elif method == "update_initiative":
                result = next(row for row in self.initiatives if row["id"] == a["initiativeId"])
                result.update(a)
            elif method == "link_issues":
                inward = a["kind"] == "blocked_by"
                result = dict(kind="blocks" if inward else a["kind"], direction="inward" if inward else "outward",
                              issue={"id": a["targetIssueId"]})
                self.items[a["issueId"]].setdefault("links", []).append(result)
            elif method == "create_checklist":
                result = dict(id=31, title=a["title"], items=[])
                self.items[a["issueId"]].setdefault("checklists", []).append(result)
            elif method == "create_checklist_items":
                items = self.items[1]["checklists"][0]["items"]
                result = [dict(r, id=i, done=False) for i, r in enumerate(a["items"], len(items) + 1)]
                items.extend(result)
            else:
                result = self.items[1]["checklists"][0]["items"][a["itemId"] - 1]
                result["done"] = a["done"]
        else:
            result = super().call(method, a)
        if method == self.lost:
            self.lost = None
            raise TimeoutError()
        return deepcopy(result)


class PlanningTests(unittest.TestCase):
    phase = ["--phase", "Rollout", "--target-date", "2027-02-01"]
    sprint = ["--cycle", "Pilot window", "--cycle-start", "2027-01-16", "--cycle-end", "2027-01-30"]

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home = Path(folder.name).resolve()
        self.root = home / "app"
        self.root.mkdir()
        for stub in (patch.object(Path, "home", return_value=home), patch.object(sync, "launch")):
            stub.start()
            self.addCleanup(stub.stop)
        binding = project.bind(Namespace(workspace=self.root, site="https://example.test", endpoint=None,
                                         separate_endpoint=False, key="K", id=1, name="Demo",
                                         team="demo", ref="demo.K", project_url=None, replace=False))
        self.q = Outbox(self.root, binding)
        self.addCleanup(self.q.db.close)
        self.board = PlanningBoard()

    def run_cli(self, *args):
        output = StringIO()
        with patch.object(sys, "argv", ["sync.py", *args, "--workspace", str(self.root)]), redirect_stdout(output):
            sync.main()
        return json.loads(output.getvalue())

    def record(self, *args, key="first", state="done"):
        return self.run_cli("record", "--key", key, "--title", key, "--summary", "Approved",
                            "--state", state, *args)

    def drain(self):
        sync.drain(self.q, self.board.connect)

    def status(self, key="first"):
        return self.q.status(key)["outcome"]

    def test_phase_and_sprint_are_shared_with_no_extra_issue_or_network_at_record_time(self):
        self.record(*self.phase, *self.sprint, "--goal", "First release", "--issue-type", "Bug",
                    "--priority", "high", "--due-date", "2027-01-24", state="progress")
        self.record(state="done")
        self.record("--milestone", "Rollout", "--cycle", "Pilot window", key="second")
        self.assertFalse(self.board.calls)
        self.drain()
        self.assertEqual(len(self.board.items), 2)
        for method in ("list_cycles", "list_initiatives", "create_cycle", "create_initiative"):
            self.assertEqual(self.board.count(method), 1)
        self.assertEqual(self.board.initiatives[0]["targetDate"], "2027-02-01")
        self.assertEqual(self.board.cycles[0]["goal"], "First release")
        self.assertEqual(self.board.items[1]["typeId"], 6)
        self.assertEqual(self.board.items[1]["priority"], "high")
        self.assertEqual(self.board.items[1]["dueDate"], "2027-01-24")
        for key in ("first", "second"):
            status = self.status(key)
            self.assertEqual((status["initiativeId"], status["cycleId"], status["pending"]), (10, 20, 0))
        self.assertIsNone(self.q.one("SELECT plan FROM jobs WHERE key='first'")[0])

    def test_umbrella_only_no_placeholder_issue(self):
        args = ("plan", "--key", "phase", "--phase", "Deployment", "--goal", "Roll out to all sites")
        self.run_cli(*args)
        self.drain()
        self.assertFalse(self.board.calls)
        self.q.control("open")
        self.drain()
        self.assertFalse(self.board.items)
        self.assertEqual(self.board.initiatives[0]["status"], "planned")
        self.assertEqual(self.status("phase")["initiativeId"], 10)
        self.assertEqual(self.run_cli(*args)["status"], "unchanged")
        self.assertIsNone(self.q.next_due())

    def test_same_phase_and_key_are_scoped_to_each_bound_project(self):
        root = self.root.parent / "second"
        root.mkdir()
        binding = project.bind(Namespace(workspace=root, site="https://other.test", endpoint=None,
                                         separate_endpoint=False, key="OPS", id=19, name="Operations",
                                         team="other", ref="other.OPS", project_url=None, replace=False))
        second = Outbox(root, binding)
        self.addCleanup(second.db.close)
        board = PlanningBoard()
        board.project["project"].update(id=19, ref="other.OPS", teamRef="other", key="OPS")
        board.initiatives.append(dict(id=207, projectId=19, title="Deployment", status="active"))
        self.run_cli("plan", "--key", "release", "--phase", "Deployment")
        second.record("release", "Deployment", "Deployment", state="plan",
                      plan={"initiative": {"title": "Deployment"}})
        self.q.control("open")
        second.control("open")
        self.drain()
        sync.drain(second, board.connect)
        self.assertEqual(self.status("release")["initiativeId"], 10)
        self.assertEqual(second.status("release")["outcome"]["initiativeId"], 207)
        self.assertFalse(board.count("create_initiative"))
        self.assertEqual({a["projectKey"] for _, a in board.calls}, {"other.OPS"})

    def test_hourly_merge_keeps_scope_and_incremental_criteria(self):
        self.record(*self.phase, "--checklist", "Ready", "--criterion", "Publish",
                    "--criterion", "Read", state="progress")
        self.record(*self.sprint, "--checklist", "Ready", "--passed", "Publish", state="progress")
        self.record("--checklist", "Ready", "--passed", "Read")
        self.drain()
        self.assertFalse(self.status()["pending"])
        self.assertEqual(self.status()["initiativeId"], 10)
        self.assertEqual(self.status()["cycleId"], 20)
        checks = self.board.items[1]["checklists"][0]["items"]
        self.assertEqual([item["content"] for item in checks if item["done"]], ["Publish", "Read"])

    def test_missing_issue_permission_suppresses_container_creation(self):
        self.board.project["permissions"] = {"work_items": {"create": False}}
        self.record(*self.phase, *self.sprint)
        self.drain()
        self.assertEqual(self.status()["error"], "work_items_create_denied")
        self.assertFalse(self.board.initiatives)
        self.assertFalse(self.board.cycles)

    def test_later_milestone_adds_missing_date_and_preserves_human_schedule(self):
        self.board.initiatives = [dict(id=44, projectId=1, title="Release", status="planned",
                                       startDate="2027-02-01", targetDate=None)]
        self.record("--milestone", "Release", "--target-date", "2027-02-20")
        self.drain()
        self.assertEqual(self.status()["initiativeId"], 44)
        self.record("--milestone", "Release", "--target-date", "2027-02-21", key="next")
        self.drain()
        self.assertEqual(self.status("next")["error"], "initiative_date_conflict")
        self.assertEqual([a for m, a in self.board.calls if m == "update_initiative"],
                         [{"initiativeId": 44, "targetDate": "2027-02-20"}])

    def test_no_auto_assignment_from_words_or_active_cycle(self):
        self.board.cycles.append(dict(id=1, projectId=1, name="Build window", status="active"))
        self.record(key="Fix phase and milestone form", state="done")
        self.drain()
        self.assertEqual(self.board.count("list_cycles") + self.board.count("list_initiatives"), 0)
        self.assertNotIn("cycle", self.board.items[1])

    def test_paginated_match_with_turkish_case_and_existing_human_fields(self):
        self.board.page_size = 1
        self.board.initiatives = [dict(id=1, projectId=1, title="Other", status="planned"),
                                  dict(id=2, projectId=1, title="İlk  Faz", status="active")]
        self.board.add(1, priority="high", typeId=6, description="Original", labelIds=[28])
        self.record("--issue", "K-1", "--initiative", "ilk faz", "--priority", "low", "--issue-type", "Task")
        self.drain()
        self.assertEqual(self.board.count("list_initiatives"), 2)
        self.assertEqual(self.board.count("create_initiative"), 0)
        self.assertEqual(self.status()["initiativeId"], 2)
        issue = self.board.items[1]
        self.assertEqual((issue["priority"], issue["typeId"], issue["description"], issue["labelIds"]),
                         ("high", 6, "Original", [28]))

    def test_ambiguous_name_needs_id_and_never_overwrites_manual_placement(self):
        self.board.initiatives = [dict(id=i, projectId=1, title="Release", status="active") for i in (1, 2)]
        self.record("--initiative", "Release")
        self.drain()
        self.assertEqual(self.status()["error"], "select_initiative")
        self.assertFalse(self.board.items)
        self.record("--initiative-id", "2")
        self.drain()
        self.assertEqual(self.status()["initiativeId"], 2)
        self.assertEqual(self.board.count("create_initiative"), 0)
        self.board.add(2, initiative={"id": 81})
        self.record("--initiative", "New", "--issue", "K-2", key="next")
        self.drain()
        self.assertEqual(self.status("next")["error"], "initiative_conflict")
        self.assertEqual(self.board.count("create_initiative"), 0)

    def test_no_partial_creation_on_overlap_or_unknown_dates(self):
        self.board.cycles = [dict(id=1, projectId=1, name="Build window", status="active",
                                  startDate="2027-01-02", endDate="2027-01-16")]
        self.record(*self.phase, *self.sprint)
        self.record("--cycle", "Missing", key="undated")
        self.record("--cycle", "Build window", "--cycle-start", "2027-01-01", "--cycle-end", "2027-01-16", key="different")
        self.drain()
        self.assertEqual(self.status()["error"], "cycle_overlap")
        self.assertEqual(self.status("undated")["error"], "cycle_dates_required")
        self.assertEqual(self.status("different")["error"], "cycle_date_conflict")
        self.assertFalse(self.board.initiatives)
        self.assertFalse(self.board.items)

    def test_closed_foreign_disabled_and_no_permission_are_rejected(self):
        self.board.cycles = [dict(id=1, name="Finished", status="completed", projectId=1)]
        self.board.initiatives = [dict(id=2, title="Foreign", projectId=99, status="active")]
        self.record("--cycle", "Finished")
        self.record("--initiative-id", "2", key="other")
        self.drain()
        self.assertEqual(self.status()["error"], "cycle_closed")
        self.assertEqual(self.status("other")["error"], "initiative_mismatch")
        self.board.project["project"]["cyclesEnabled"] = False
        self.board.initiatives.clear()
        self.board.project["permissions"] = {"initiatives": {"create": False}}
        self.record(*self.sprint, key="disabled")
        self.record(*self.phase, key="denied")
        self.drain()
        self.assertEqual(self.status("disabled")["error"], "cycles_disabled")
        self.assertEqual(self.status("denied")["error"], "initiatives_create_denied")
        self.assertFalse(self.board.items)

    def test_recovery_after_lost_creations_and_assignment(self):
        self.board.add(1)
        self.record("--issue", "K-1", *self.phase, *self.sprint)
        for method in ("create_initiative", "create_cycle", "update_issue"):
            self.board.lost = method
            self.q.control("flush")
            self.drain()
            self.assertEqual(self.status()["error"], "connection_failed")
        self.q.control("flush")
        self.drain()
        self.assertFalse(self.status()["pending"])
        self.assertEqual(self.board.count("create_initiative"), 1)
        self.assertEqual(self.board.count("create_cycle"), 1)
        self.assertEqual(self.board.count("update_issue"), 2)

    def test_dependency_direction_and_retry(self):
        self.board.add(1)
        self.board.add(2)
        self.board.lost = "link_issues"
        self.record("--issue", "K-1", "--blocked-by", "K-2", state="blocked")
        self.drain()
        self.q.control("flush")
        self.drain()
        self.assertFalse(self.status()["pending"])
        self.assertEqual(self.board.count("link_issues"), 1)
        self.assertEqual(self.board.items[1]["links"][0]["direction"], "inward")

    def test_checklist_only_verified_items_and_no_duplicate_after_timeout(self):
        self.board.lost = "create_checklist_items"
        self.record("--checklist", "Acceptance", "--criterion", "Export", "--passed", "Import")
        self.drain()
        self.q.control("flush")
        self.drain()
        self.assertEqual(self.status()["error"], "open_checklist")
        self.assertEqual(self.board.items[1]["columnId"], 1)
        self.record("--checklist", "Acceptance", "--passed", "Export")
        self.drain()
        self.assertFalse(self.status()["pending"])
        self.assertEqual(self.board.items[1]["columnId"], 2)
        self.assertEqual(self.board.count("create_checklist"), 1)
        self.assertEqual(self.board.count("create_checklist_items"), 1)
        self.assertEqual(self.board.count("update_checklist_item"), 2)

    def test_reject_invalid_local_decisions_even_before_worker(self):
        with patch.object(sys, "stderr", StringIO()):
            for flags in (["--cycle", "Sprint", "--cycle-start", "2027-02-01"],
                          ["--target-date", "2027-04-01"], ["--blocks", "FOREIGN-1"],
                          ["--milestone", "Beta", "--target-date", "2027-02-30"],
                          ["--issue", "K-4", "--blocks", "K-4"]):
                with self.subTest(flags=flags), self.assertRaises(SystemExit):
                    self.record(*flags)
        self.assertFalse(self.q.status()["pending"])
