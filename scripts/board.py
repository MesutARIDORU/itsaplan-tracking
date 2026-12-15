"""Reconcile a due snapshot with the verified project, preserving human edits."""

import base64
import json
from pathlib import Path
import tempfile

from evidence import prepare
from mcp_client import SyncError
from outbox import digest
from planning import Planner, value


ISSUE_LIMIT = 500  # Maximum supported by both list_issues and search_issues.


def fingerprint(text):
    return digest(text.encode())


class Board:
    def __init__(self, outbox, call, *, batch=False):
        self.q = outbox
        self.call = call
        self.ref = outbox.binding["projectRef"]
        self.data = self.request("get_project", projectKey=self.ref)
        p = self.data["project"]
        if (p["id"] != outbox.binding["projectId"] or p["ref"] != self.ref or
                p["teamRef"] != outbox.binding["team"] or p["key"] != outbox.binding["key"] or
                p.get("archivedAt") or p.get("mcpEnabled") is False):
            raise SyncError("project_mismatch")
        self.columns = {c["id"]: c["stateType"] for c in self.data["columns"]}
        self.planner = Planner(self)
        # A Board lives for one drain only. Never reuse titles across projects or batches.
        self.titles = None
        self.columns_truncated = False
        if batch:
            rows = self.request("list_issues", projectKey=self.ref, limit=ISSUE_LIMIT, view="compact")
            if len(rows) < ISSUE_LIMIT:
                self.index_titles(rows)

    def request(self, method, **args):
        if not self.q.allowed():
            raise SyncError("tracking_disabled")
        return self.call(method, args)

    def column(self, state):
        target = "completed" if state == "done" else "started"
        for cid, kind in self.columns.items():
            if kind == target:
                return cid
        raise SyncError("missing_column")

    def by_number(self, code):
        issue = self.request("get_issue_by_number", projectKey=self.ref,
                             sequenceNumber=int(code.rsplit("-", 1)[1]))
        if issue["identifier"] != code:
            raise SyncError("issue_mismatch")
        return self.verify(issue)

    def verify(self, issue):
        if (issue["projectId"] != self.q.binding["projectId"] or issue.get("archived") or
                issue["columnId"] not in self.columns):
            raise SyncError("issue_mismatch")
        return issue

    def save(self, job, **fields):
        self.q.checkpoint(job["key"], **fields)
        job.update(fields)

    def write(self, job, intent, method, **args):
        current = self.q.one("SELECT revision FROM jobs WHERE key=?", job["key"])
        if current[0] != job["revision"]:
            raise SyncError("superseded")
        # Persist the intent before crossing the network. An ambiguous write is
        # reconciled by reading its result before any potentially duplicate POST.
        if job["intent"] and not job["intent"].startswith("move:"):
            raise SyncError("check_" + job["intent"].split(":")[0])
        self.save(job, intent=intent)
        return self.request(method, **args)

    def index_titles(self, rows):
        titles = {}
        for row in rows:
            titles.setdefault(row["title"].strip().casefold(), set()).add(row["id"])
        self.titles = titles

    def matching_ids(self, title):
        key = title.strip().casefold()
        if self.titles is None:
            hits = self.request("search_issues", projectKey=self.ref, q=title,
                                view="compact", limit=ISSUE_LIMIT)
            if len(hits) < ISSUE_LIMIT:
                return {row["id"] for row in hits if row["title"].strip().casefold() == key}
            # A full fuzzy search page cannot prove that a title is unique or absent.
            # Only accept a complete inventory, even if a partial one has an exact hit.
            if self.columns_truncated or not self.columns:
                raise SyncError("incomplete_search")
            rows = []
            for cid in self.columns:
                page = self.request("list_issues", projectKey=self.ref, columnId=cid,
                                    limit=ISSUE_LIMIT, view="compact")
                if len(page) >= ISSUE_LIMIT:
                    self.columns_truncated = True
                    raise SyncError("incomplete_search")
                rows.extend(page)
            self.index_titles(rows)
        return self.titles.get(key, set())

    def find(self, job):
        if job["issue"]:
            return self.by_number(job["issue"])
        exact = self.matching_ids(job["title"])
        if len(exact) > 1:
            raise SyncError("select_issue")
        if exact:
            issue_id, = exact
            issue = self.request("get_issue", issueId=issue_id)
            if (issue["id"] != issue_id or
                    issue["title"].strip().casefold() != job["title"].casefold()):
                raise SyncError("issue_mismatch")
            return self.verify(issue)
        if job["intent"] == "create":
            raise SyncError("check_create")
        return None

    def label(self, job):
        for label in self.data["labels"]:
            if label["name"].casefold() == "ai":
                if job["intent"] == "label":
                    self.save(job, intent=None)
                return label["id"]
        label = self.write(job, "label", "create_label", projectKey=self.ref, name="AI")
        if label["projectId"] != self.q.binding["projectId"] or label["name"].casefold() != "ai":
            raise SyncError("label_mismatch")
        self.data["labels"].append(label)
        self.save(job, intent=None)
        return label["id"]

    def create(self, job, parent, planning, checklist):
        fields = dict(projectKey=self.ref, title=job["title"], description=job["summary"],
                      columnId=self.column("progress" if checklist else job["state"]), view="full")
        if parent:
            fields["parentId"] = parent["id"]
        default = next((t for t in self.data.get("issueTypes", []) if t.get("isDefault")), None)
        if default:
            fields["typeId"] = default["id"]
        fields.update(planning)
        fields["labelIds"] = [self.label(job)]
        issue = self.verify(self.write(job, "create", "create_issue", **fields))
        if self.titles is not None:
            self.titles.setdefault(job["title"].casefold(), set()).add(issue["id"])
        self.save(job, issue=issue["identifier"], intent=None, note=fingerprint(job["summary"]))
        if any(value(issue, k) != v for k, v in planning.items()):
            raise SyncError("check_assignment")
        return issue

    def note(self, job, issue):
        body = job["summary"]
        key = fingerprint(body)
        if job["note"] == key or issue.get("description") == body:
            return
        activity = self.request("list_issue_activity", issueId=issue["id"], filter="comments", limit=25)
        seen = {fingerprint(item["body"]) for item in activity["items"] if item.get("body")}
        if (job["intent"] or "").startswith("comment:") and job["intent"][8:] in seen:
            self.save(job, intent=None)
        if key not in seen:
            result = self.write(job, "comment:" + key, "add_comment", issueId=issue["id"], body=body)
            if result["issueId"] != issue["id"] or not result["id"]:
                raise SyncError("check_comment")
        self.save(job, note=key, intent=None)

    def images(self, job, issue):
        rows = self.q.db.execute("""SELECT * FROM images WHERE key=?
                                  ORDER BY CASE slot WHEN 'before' THEN 0 WHEN 'proposal' THEN 1
                                           WHEN 'after' THEN 2 ELSE 3 END, rowid""",
                                 (job["key"],)).fetchall()
        if not rows:
            return
        names = {a["filename"] for a in self.request("list_attachments", issueId=issue["id"])}
        if (job["intent"] or "").startswith("image:") and job["intent"][6:] in names:
            self.save(job, intent=None)
        for row in rows:
            with tempfile.TemporaryDirectory() as tmp:
                source = Path(tmp) / ("capture.png" if row["data"].startswith(b"\x89") else "capture.jpg")
                source.write_bytes(row["data"])
                jpeg, _ = prepare(source, 1600)
            suffix = digest(jpeg)[:24] + ".jpg"
            name = row["slot"].split("-", 1)[0] + "-" + suffix
            if not any(n.endswith("-" + suffix) for n in names):
                result = self.write(job, "image:" + name, "add_attachment", issueId=issue["id"],
                                    filename=name, contentType="image/jpeg",
                                    contentBase64=base64.b64encode(jpeg).decode("ascii"))
                if not result["id"] or result["filename"] != name:
                    raise SyncError("check_image")
                names.add(name)
            with self.q.transaction():
                self.q.db.execute("INSERT OR IGNORE INTO sent VALUES(?,?)", (issue["identifier"], row["hash"]))
                self.q.db.execute("DELETE FROM images WHERE key=? AND slot=? AND hash=?",
                                  (job["key"], row["slot"], row["hash"]))
                self.save(job, intent=None)

    def deliver(self, job):
        plan = json.loads(job.get("plan") or "{}")
        if job["state"] == "plan":
            if not plan:
                raise SyncError("missing_plan")
            self.q.acknowledge(job, self.planner.resolve(job, plan))
            return
        issue = self.find(job)
        parent = self.by_number(job["parent"]) if job["parent"] else None
        if parent and self.columns[parent["columnId"]] in ("completed", "canceled"):
            raise SyncError("parent_closed")
        if issue is not None:
            if ((parent and issue.get("parentId") != parent["id"]) or
                    (not job["issue"] and not parent and issue.get("parentId"))):
                raise SyncError("select_issue")
            current = self.columns[issue["columnId"]]
            if current == "canceled" or (current == "completed" and
                    not (job["state"] == "done" and (job["issue"] or job["intent"] == "create"))):
                raise SyncError("issue_closed")
            if job["intent"] in ("create", "label") or (job["intent"] or "").startswith("move:"):
                self.save(job, intent=None)
            if not job["issue"]:
                self.save(job, issue=issue["identifier"])
        if issue and job["state"] == "done" and any(
                not sub.get("archived") and self.columns.get(sub["columnId"]) not in ("completed", "canceled")
                for sub in issue.get("subtasks", [])):
            raise SyncError("open_subtasks")
        if plan:
            self.planner.require("work_items", "edit" if issue else "create")
            self.column("progress" if not issue and plan.get("checklist") else job["state"])
        links = self.planner.dependencies(plan, issue)
        fields = self.planner.resolve(job, plan, issue)
        if issue is None:
            issue = self.create(job, parent, fields, plan.get("checklist"))
        elif fields:
            issue = self.planner.assign(job, issue, fields)
        for kind, target in links:
            self.planner.link(job, issue, kind, target)
        if "checklist" in plan:
            self.planner.checklist(job, issue, plan["checklist"])
        if job["state"] == "done" and self.data["project"].get("requireClosedChecklists") and any(
                not item["done"] for group in issue.get("checklists", []) for item in group["items"]):
            raise SyncError("open_checklist")
        self.note(job, issue)
        self.images(job, issue)
        # Preserve project-specific columns such as review or blocked within started.
        dest = self.column(job["state"])
        current = self.columns[issue["columnId"]]
        if current != self.columns[dest] and (job["state"] == "done" or job["state"] == "progress"):
            changed = self.verify(self.write(job, "move:" + str(dest), "update_issue",
                                             issueId=issue["id"], columnId=dest, view="full"))
            if changed["id"] != issue["id"] or changed["columnId"] != dest:
                raise SyncError("check_move")
            self.save(job, intent=None)
        placement = {key: value(issue, key) for key in ("cycleId", "initiativeId") if value(issue, key)}
        self.q.acknowledge(job, placement)
