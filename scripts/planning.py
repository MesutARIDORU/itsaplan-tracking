"""Translate confirmed scope and schedule into project-scoped It’s a Plan records."""

from datetime import date
import re
import unicodedata

from mcp_client import SyncError
from outbox import compact


def arguments(parser, standalone):
    group = parser.add_argument_group("Confirmed scope and delivery window")
    group.add_argument("--initiative", "--phase", "--milestone", metavar="TITLE",
                       help="Shared objective or delivery milestone. Reuse it or create once.")
    group.add_argument("--initiative-id", type=int, help="Select an existing initiative by ID")
    group.add_argument("--initiative-start", metavar="YYYY-MM-DD")
    group.add_argument("--target-date", metavar="YYYY-MM-DD", help="Initiative target, independent of a cycle")
    group.add_argument("--cycle", metavar="NAME", help="Explicitly scheduled sprint or time box")
    group.add_argument("--cycle-id", type=int, help="Select an existing cycle by ID")
    group.add_argument("--cycle-start", metavar="YYYY-MM-DD")
    group.add_argument("--cycle-end", metavar="YYYY-MM-DD")
    group.add_argument("--goal", help="Agreed goal for a new initiative or cycle")
    if not standalone:
        group.add_argument("--issue-type", help="Project issue type for a new issue")
        group.add_argument("--priority", choices=("low", "medium", "high", "urgent"))
        group.add_argument("--due-date", metavar="YYYY-MM-DD", help="Deadline for this issue only")
        for kind in ("blocks", "blocked-by", "relates"):
            group.add_argument("--" + kind, action="append", metavar="TEAM-42")
        group.add_argument("--checklist", help="Named acceptance checklist on this issue")
        group.add_argument("--criterion", action="append", help="Agreed acceptance criterion, repeatable")
        group.add_argument("--passed", action="append", help="Verified checklist item text, repeatable")


def day(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Use a calendar date in YYYY-MM-DD format")
    return date.fromisoformat(value).isoformat()


def options(args, project_key):
    plan = {}
    for kind, name, start, end, end_key in (
        ("initiative", "title", args.initiative_start, args.target_date, "targetDate"),
        ("cycle", "name", args.cycle_start, args.cycle_end, "endDate"),
    ):
        title, selected = getattr(args, kind), getattr(args, kind + "_id")
        if title is None and selected is None:
            if start or end:
                raise ValueError(f"Specify the {kind} for those dates")
            continue
        if selected is not None and selected < 1:
            raise ValueError("Select a positive project record ID")
        item = {}
        if title is not None:
            item[name] = compact(title, 160)
        if selected:
            item["id"] = selected
        if kind == "cycle" and bool(start) != bool(end):
            raise ValueError("Provide both cycle dates or select an existing cycle")
        if start:
            item["startDate"] = day(start)
        if end:
            item[end_key] = day(end)
        if start and end and start > end:
            raise ValueError("The start cannot follow the end")
        plan[kind] = item
    if args.goal is not None:
        if not plan:
            raise ValueError("A goal requires an initiative or cycle")
        plan["goal"] = compact(args.goal, 600)
    if args.action == "plan":
        if not (args.initiative or args.cycle):
            raise ValueError("Name the agreed initiative, phase, milestone or cycle")
        return plan
    if args.issue_type:
        plan["type"] = compact(args.issue_type, 100)
    if args.priority:
        plan["priority"] = args.priority
    if args.due_date:
        plan["dueDate"] = day(args.due_date)
    for kind in ("blocks", "blocked_by", "relates"):
        for identifier in getattr(args, kind) or []:
            if not re.fullmatch(re.escape(project_key) + r"-[1-9]\d*", identifier) or identifier == args.issue:
                raise ValueError("Choose a different issue in this project")
            links = plan.setdefault("links", {})
            if identifier in links and links[identifier] != kind:
                raise ValueError("Choose one relationship per issue")
            links[identifier] = kind
    if args.checklist or args.criterion or args.passed:
        if not args.checklist or not (args.criterion or args.passed):
            raise ValueError("Supply a checklist title and its criteria or verified items")
        items = {}
        for values, done in ((args.criterion, False), (args.passed, True)):
            for value in values or ():
                items[compact(value, 500)] = done
        if len(items) > 100 or len({normal(text) for text in items}) != len(items):
            raise ValueError("Use at most 100 distinct checklist items")
        plan["checklist"] = {"title": compact(args.checklist, 200), "items": list(items.items())}
    return plan


def normal(value):
    text = unicodedata.normalize("NFKC", value).casefold().replace("i\u0307", "i")
    return " ".join(text.split())


def merge(previous, changes):
    """Add new decisions to the pending snapshot without losing earlier checks or dates."""
    result = {**previous, **changes}
    for kind, label in (("initiative", "title"), ("cycle", "name")):
        current, new = previous.get(kind), changes.get(kind)
        if current and new and label in current and label in new and normal(current[label]) == normal(new[label]):
            result[kind] = {**current, **new}
    if "links" in previous and "links" in changes:
        result["links"] = {**previous["links"], **changes["links"]}
    old, new = previous.get("checklist"), changes.get("checklist")
    if old and new and normal(old["title"]) == normal(new["title"]):
        items = {}
        for text, done in old["items"] + new["items"]:
            key = normal(text)
            if key not in items or done:
                items[key] = [text, done]
        if len(items) > 100:
            raise ValueError("Use at most 100 distinct checklist items")
        result["checklist"] = {"title": old["title"], "items": list(items.values())}
    return result


def value(issue, field):
    # Full issue responses use nested objects, writes use scalar IDs.
    if field in ("initiativeId", "cycleId"):
        return (issue.get(field[:-2]) or {}).get("id", issue.get(field))
    if field == "dueDate" and issue.get(field):
        return issue[field][:10]
    return issue.get(field)


def unique(rows, label, title, conflict):
    hits = [row for row in rows if normal(row[label]) == normal(title)]
    if len(hits) > 1:
        raise SyncError(conflict)
    return hits[0] if hits else None


class Planner:
    """Share catalogs within this worker batch only. Never plan from the wall clock."""

    def __init__(self, board):
        self.board = board
        self.project = board.data["project"]
        self.catalogs = {}

    def require(self, feature, action):
        if self.project.get(feature + "Enabled") is False:
            raise SyncError(feature + "_disabled")
        rights = self.board.data.get("permissions", {}).get(feature, {})
        if isinstance(rights, dict) and rights.get(action) is False:
            raise SyncError(feature + "_" + action + "_denied")

    def validate(self, kind, row):
        if (not isinstance(row, dict) or row.get("projectId") != self.project["id"]
                or not isinstance(row.get("id"), int) or row["id"] < 1):
            raise SyncError(kind + "_mismatch")

    def catalog(self, kind):
        if kind in self.catalogs:
            return self.catalogs[kind]
        self.require(kind + "s", "read")
        if kind == "cycle":
            rows = self.board.request("list_cycles", projectKey=self.board.ref)
        else:
            rows, page, total = [], 1, None
            while True:
                data = self.board.request("list_initiatives", projectKey=self.board.ref, page=page, pageSize=100)
                if data["page"] != page or (total is not None and data["total"] != total):
                    raise SyncError("incomplete_initiatives")
                total = data["total"]
                rows.extend(data["items"])
                if len(rows) == total:
                    break
                if not data["items"] or len(rows) > total:
                    raise SyncError("incomplete_initiatives")
                page += 1
        for row in rows:
            self.validate(kind, row)
        if len({r["id"] for r in rows}) != len(rows):
            raise SyncError("incomplete_" + kind + "s")
        self.catalogs[kind] = rows
        return rows

    def check(self, kind, spec, row, *, existing=False):
        self.validate(kind, row)
        label = "title" if kind == "initiative" else "name"
        if label in spec and normal(row[label]) != normal(spec[label]):
            raise SyncError(kind + "_mismatch")
        valid = ("active", "planned", "upcoming") if kind == "cycle" else ("proposed", "planned", "active")
        if row.get("completedAt") or row.get("archivedAt") or row.get("status") not in valid:
            raise SyncError(kind + "_closed")
        for field in ("startDate", "endDate", "targetDate"):
            if field in spec and (row.get(field) or "")[:10] != spec[field]:
                if existing and kind == "initiative" and not row.get(field):
                    self.require("initiatives", "edit")
                    continue
                raise SyncError(kind + "_date_conflict")
        start = spec.get("startDate") or row.get("startDate")
        target = spec.get("targetDate") or row.get("targetDate")
        if start and target and start[:10] > target[:10]:
            raise SyncError("initiative_date_conflict")

    def match(self, kind, spec):
        rows = self.catalog(kind)
        label = "title" if kind == "initiative" else "name"
        if "id" in spec:
            row = next((r for r in rows if r["id"] == spec["id"]), None)
            if not row:
                raise SyncError(kind + "_mismatch")
        else:
            row = unique(rows, label, spec[label], "select_" + kind)
        if row:
            self.check(kind, spec, row, existing=True)
            return row
        if kind == "cycle":
            if "startDate" not in spec or "endDate" not in spec:
                raise SyncError("cycle_dates_required")
            # Both endpoints are inclusive, including for finished cycles.
            if any(r["startDate"][:10] <= spec["endDate"] and spec["startDate"] <= r["endDate"][:10]
                   for r in rows):
                raise SyncError("cycle_overlap")
        self.require(kind + "s", "create")
        return None

    def resolve(self, job, plan, issue=None):
        fields = {}
        if plan.get("type") and issue is None:
            row = unique(self.board.data.get("issueTypes", []), "name", plan["type"], "select_issue_type")
            if not row:
                raise SyncError("select_issue_type")
            fields["typeId"] = row["id"]
        for key in ("priority", "dueDate"):
            if key in plan and (issue is None or value(issue, key) is None or job["intent"] == "assign_plan"):
                fields[key] = plan[key]
        if "checklist" in plan:
            self.require("checklists", "read")
        # Preflight every requested scope before creating either one.
        matches = {}
        for kind in ("initiative", "cycle"):
            if kind not in plan:
                continue
            row = self.match(kind, plan[kind])
            existing = value(issue, kind + "Id") if issue else None
            if existing is not None and (not row or existing != row["id"]):
                raise SyncError(kind + "_conflict")
            matches[kind] = row
        for kind, row in matches.items():
            intent = "plan_" + kind
            if job["intent"] == intent:
                if not row:
                    raise SyncError("check_" + kind)
                self.board.save(job, intent=None)
            if kind == "initiative" and row:
                # A target may be agreed after the objective was first opened.
                dates = {k: plan[kind][k] for k in ("startDate", "targetDate")
                         if k in plan[kind] and not row.get(k)}
                if dates:
                    updated = self.board.write(job, "initiative_dates", "update_initiative",
                                               initiativeId=row["id"], **dates)
                    self.check(kind, plan[kind], updated)
                    if updated["id"] != row["id"]:
                        raise SyncError("initiative_mismatch")
                    row.update(updated)
                if job["intent"] == "initiative_dates":
                    self.board.save(job, intent=None)
            if not row:
                attrs = dict(plan[kind])
                if plan.get("goal"):
                    attrs["description" if kind == "initiative" else "goal"] = plan["goal"]
                if kind == "initiative":
                    attrs["status"] = "planned" if job["state"] == "plan" else "active"
                try:
                    row = self.board.write(job, intent, "create_" + kind, projectKey=self.board.ref, **attrs)
                    self.check(kind, plan[kind], row)
                except Exception:
                    # A later job must not see a stale inventory after an uncertain write.
                    self.catalogs.pop(kind, None)
                    raise
                self.catalogs[kind].append(row)
                self.board.save(job, intent=None)
            fields[kind + "Id"] = row["id"]
        return fields

    def assign(self, job, issue, fields):
        missing = {k: v for k, v in fields.items() if value(issue, k) != v}
        if job["intent"] == "assign_plan":
            if missing:
                raise SyncError("check_assignment")
            self.board.save(job, intent=None)
        if not missing:
            return issue
        updated = self.board.verify(self.board.write(job, "assign_plan", "update_issue",
                                                     issueId=issue["id"], view="full", **missing))
        if updated["id"] != issue["id"] or any(value(updated, k) != v for k, v in fields.items()):
            raise SyncError("check_assignment")
        self.board.save(job, intent=None)
        return updated

    def dependencies(self, plan, issue):
        result = []
        for identifier, kind in plan.get("links", {}).items():
            other = self.board.by_number(identifier)
            if issue and other["id"] == issue["id"]:
                raise SyncError("self_link")
            result.append((kind, other["id"]))
        return result

    def link(self, job, issue, kind, other):
        intent = f"link:{kind}:{other}"
        def matches(link):
            if link["issue"]["id"] != other:
                return False
            if kind == "relates":
                return link["kind"] == "relates"
            return link["kind"] == "blocks" and link["direction"] == (
                "inward" if kind == "blocked_by" else "outward")
        if any(matches(link) for link in issue.get("links", [])):
            if job["intent"] == intent:
                self.board.save(job, intent=None)
            return
        if kind != "relates" and any(link["kind"] == "blocks" and link["issue"]["id"] == other
                                     for link in issue.get("links", [])):
            raise SyncError("link_conflict")
        result = self.board.write(job, intent, "link_issues", issueId=issue["id"],
                                  targetIssueId=other, kind=kind)
        if not matches(result):
            raise SyncError("check_link")
        self.board.save(job, intent=None)

    def checklist(self, job, issue, spec):
        title = spec["title"]
        lists = issue.setdefault("checklists", [])
        checklist = unique(lists, "title", title, "select_checklist")
        if not checklist:
            checklist = self.board.write(job, "checklist", "create_checklist", issueId=issue["id"], title=title)
            if checklist["title"] != title or not checklist.get("id"):
                raise SyncError("check_checklist")
            lists.append(checklist)
        if job["intent"] == "checklist":
            self.board.save(job, intent=None)
        items = checklist["items"]
        missing = [{"content": text} for text, _ in spec["items"]
                   if not unique(items, "content", text, "select_criterion")]
        if missing:
            added = self.board.write(job, "criteria", "create_checklist_items",
                                     checklistId=checklist["id"], items=missing)
            if [item["content"] for item in added] != [item["content"] for item in missing]:
                raise SyncError("check_criteria")
            items.extend(added)
        if job["intent"] == "criteria":
            self.board.save(job, intent=None)
        for text, verified in spec["items"]:
            if not verified:
                continue
            item = unique(items, "content", text, "select_criterion")
            intent = "pass:" + str(item["id"])
            if not item["done"]:
                checked = self.board.write(job, intent, "update_checklist_item", itemId=item["id"], done=True)
                if checked["id"] != item["id"] or not checked["done"]:
                    raise SyncError("check_criterion")
                item["done"] = True
            if job["intent"] == intent:
                self.board.save(job, intent=None)
        # Never infer that the other criteria passed from the job's state.
        if job["state"] == "done" and any(not item["done"] for item in items):
            raise SyncError("open_checklist")
