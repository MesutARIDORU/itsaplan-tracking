"""One private, durable outbox per confirmed workspace and destination."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import time

from common import normalized_url, read_json
from project import identity, receipt

HOUR = 3600
RETRY = (60, 300, 900, HOUR, HOUR, HOUR)
URGENT = {"done", "blocked", "suspended"}
MAX_IMAGE = 8 * 1024 * 1024


def digest(data):
    return sha256(data).hexdigest()


def binding_for(root):
    path = root / ".itsaplan/project.json"
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        return None
    binding = read_json(path)
    if not binding or read_json(receipt(root)) != identity(binding):
        return None
    for name in ("site", "endpoint"):
        if normalized_url(binding[name]) != binding[name]:
            return None
    if not all(binding.get(k) for k in ("projectId", "key", "team", "projectRef")):
        return None
    return binding


def database_path(root, binding):
    key = json.dumps([str(root), identity(binding)], sort_keys=True).encode()
    return Path.home() / ".local/state/itsaplan-tracking" / digest(key) / "queue.sqlite3"


def image_data(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular screenshot file")
    with path.open("rb") as f:
        data = f.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE or not data.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
        raise ValueError("Use a PNG or JPEG screenshot up to 8 MiB")
    return digest(data), data


def compact(text, size):
    text = " ".join(text.split())
    if not text or len(text) > size:
        raise ValueError(f"Use a short non-empty text of up to {size} characters")
    return text


class Outbox:
    def __init__(self, root, binding):
        self.root = root
        self.binding = binding
        self.path = database_path(root, binding)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.path.is_symlink():
            raise ValueError("Invalid outbox location")
        self.db = sqlite3.connect(self.path, timeout=0.5, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        if os.name != "nt":
            self.path.chmod(0o600)
        self.db.execute("PRAGMA secure_delete=ON")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if not version:
            self.db.executescript("""
                PRAGMA auto_vacuum=FULL;
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS settings(
                    id INTEGER PRIMARY KEY, paused INTEGER DEFAULT 0, session TEXT, deadline REAL);
                INSERT OR IGNORE INTO settings(id) VALUES(1);
                CREATE TABLE IF NOT EXISTS jobs(
                    key TEXT PRIMARY KEY, title TEXT, summary TEXT, state TEXT, issue TEXT, parent TEXT,
                    revision INTEGER DEFAULT 0, due REAL, failures INTEGER DEFAULT 0, error TEXT,
                    delivered TEXT, note TEXT, intent TEXT);
                CREATE TABLE IF NOT EXISTS images(
                    key TEXT, slot TEXT, hash TEXT, data BLOB, PRIMARY KEY(key,slot));
                CREATE TABLE IF NOT EXISTS sent(
                    issue TEXT, hash TEXT, PRIMARY KEY(issue,hash));
                CREATE INDEX IF NOT EXISTS schedule ON jobs(due) WHERE due IS NOT NULL;
                CREATE INDEX IF NOT EXISTS active_issue ON jobs(issue) WHERE summary IS NOT NULL;
                PRAGMA user_version=1;
                COMMIT;
            """)
        if version < 2:
            # A baseline must never be part of a progress, startup or hourly delivery.
            self.db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS captures(
                    key TEXT PRIMARY KEY, id TEXT, target TEXT, original BLOB, proposal BLOB);
                PRAGMA user_version=2;
                COMMIT;
            """)
        if version < 3:
            with self.transaction():
                columns = {row["name"] for row in self.db.execute("PRAGMA table_info(jobs)")}
                for name in ("plan", "plan_hash", "placement"):
                    if name not in columns:
                        self.db.execute("ALTER TABLE jobs ADD COLUMN " + name + " TEXT")
                self.db.execute("PRAGMA user_version=3")
        if version < 4:
            with self.transaction():
                if not any(r["name"] == "evidence_gap" for r in self.db.execute("PRAGMA table_info(jobs)")):
                    self.db.execute("ALTER TABLE jobs ADD COLUMN evidence_gap TEXT")
                self.db.execute("PRAGMA user_version=4")

    @contextmanager
    def transaction(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield

    def one(self, query, *args):
        return self.db.execute(query, args).fetchone()

    def paused(self):
        return bool(self.one("SELECT paused FROM settings")[0])

    def allowed(self):
        return not self.paused() and binding_for(self.root) == self.binding

    def control(self, action, session=None):
        with self.transaction():
            settings = self.one("SELECT * FROM settings")
            if action == "pause":
                self.db.execute("UPDATE settings SET paused=1")
                return
            if action == "resume":
                self.db.execute("UPDATE settings SET paused=0")
            elif settings["paused"]:
                return
            if action == "open" and session:
                current = digest(session.encode())
                if current == settings["session"]:
                    return
                self.db.execute("UPDATE settings SET session=?", (current,))
            # A new session drains the previous session even before its hour expires.
            if action in ("open", "flush", "resume"):
                self.db.execute("""UPDATE jobs SET due=?, failures=0, error=NULL
                                   WHERE summary IS NOT NULL""", (time.time(),))
                self.db.execute("UPDATE settings SET deadline=NULL")

    def staged(self, key):
        return self.one("SELECT id, target FROM captures WHERE key=?", compact(key, 128))

    def stage(self, key, target, original, proposal):
        key = compact(key, 128)
        with self.transaction():
            if not self.allowed():
                return "tracking_disabled"
            if self.staged(key):
                return "already_captured"
            if self.one("SELECT 1 FROM jobs WHERE key=? AND state='done'", key):
                raise ValueError("Use a new key for a separate deliverable")
            self.db.execute("INSERT INTO captures VALUES(?,?,?,?,?)",
                            (key, os.urandom(16).hex(), target, original, proposal))
        return "staged"

    def record(self, key, title, summary, state="progress", issue=None, parent=None,
               before=None, after=None, proposal=None, capture_id=None, *, plan=None, details=(), evidence_gap=None):
        key = compact(key, 128)
        title = compact(title, 160)
        summary = compact(summary, 600)
        if state not in URGENT | {"progress", "plan"}:
            raise ValueError("Unknown milestone")
        if state == "plan" and (not plan or issue or parent or before or proposal or after or details):
            raise ValueError("Use a separate key for a standalone plan")
        for code in (issue, parent):
            if code and not re.fullmatch(re.escape(self.binding["key"]) + r"-[1-9]\d*", code):
                raise ValueError("Use an issue identifier from the bound project")
        if self.paused():
            return "paused"
        paths = {"before": before, "proposal": proposal, "after": after}
        images = {slot: image_data(path) for slot, path in paths.items() if path}
        if details and state != "done":
            raise ValueError("Supplementary views require a verified completion")
        for path in details:
            fingerprint, data = image_data(path)
            # A distinct slot keeps additional views across retries and later corrections.
            images["detail-" + fingerprint[:16]] = fingerprint, data
        now = time.time()
        with self.transaction():
            if self.paused():
                return "paused"
            if capture_id:
                if not self.allowed():
                    return "tracking_disabled"
                staged = self.one("SELECT * FROM captures WHERE key=? AND id=?", key, capture_id)
                if not staged or state != "done" or not after:
                    raise ValueError("The UI capture changed. Check the outcome before completing it.")
                for slot, data in (("before", staged["original"]), ("proposal", staged["proposal"])):
                    if slot == "before" and data and slot in images and data != images[slot][1]:
                        raise ValueError("The original differs from the staged capture for this key")
                    if data is not None and slot not in images:
                        images[slot] = digest(data), data
                # Transfer all snapshots atomically. A failed record keeps the original.
                self.db.execute("DELETE FROM captures WHERE key=?", (key,))
            old = self.one("SELECT * FROM jobs WHERE key=?", key)
            if old:
                if (state == "plan") != (old["state"] == "plan"):
                    raise ValueError("Plans and issue outcomes must use different keys")
                if (issue and old["issue"] and old["issue"] != issue) or (parent and old["parent"] != parent):
                    raise ValueError("An outcome cannot change its issue or parent")
                issue = issue or old["issue"]
                parent = parent or old["parent"]
                if old["state"] == "done" and state != "done":
                    raise ValueError("Use a new key for a separate deliverable")
                if old["intent"] and title != old["title"]:
                    raise ValueError("Reconcile the outstanding write before renaming")
            if issue:
                other = self.one("SELECT key FROM jobs WHERE issue=? AND key<>? AND summary IS NOT NULL",
                                 issue, key)
                if other:
                    raise ValueError("Reuse the existing pending outcome key")
            # Ordinary follow-ups carry pending planning decisions through the hourly merge.
            if plan and old and old["plan"]:
                from planning import merge
                plan = merge(json.loads(old["plan"]), plan)
            draft = json.dumps(plan, sort_keys=True, ensure_ascii=False) if plan else (old and old["plan"])
            plan_hash = digest(draft.encode()) if draft else (old and old["plan_hash"])
            changed = bool(draft and (not old or plan_hash != old["plan_hash"]))
            if old and old["intent"] and changed:
                raise ValueError("Reconcile the outstanding write before changing the plan")
            if old and not old["plan"] and not changed:
                draft = None
            replan = bool(changed and old and old["error"])
            for slot, (fingerprint, data) in images.items():
                if self.one("SELECT 1 FROM sent WHERE issue=? AND hash=?", issue, fingerprint):
                    continue
                previous = self.one("SELECT hash FROM images WHERE key=? AND slot=?", key, slot)
                if previous and (slot == "before" or previous[0] == fingerprint):
                    continue
                self.db.execute("INSERT OR REPLACE INTO images VALUES(?,?,?,?)",
                                (key, slot, fingerprint, data))
                changed = True
            if old and not changed and old["issue"] == issue and old["state"] == state:
                if ((old["summary"] == summary and old["title"] == title) or
                        (old["summary"] is None and old["delivered"] == digest(summary.encode()))):
                    self.checkpoint(key, evidence_gap=evidence_gap)
                    return "unchanged"
            deadline = self.one("SELECT deadline FROM settings")[0]
            if deadline is None or deadline <= now:
                deadline = now + HOUR
                self.db.execute("UPDATE settings SET deadline=?", (deadline,))
            transition = not old or state != old["state"] or issue != old["issue"]
            due = now if state in URGENT and (transition or changed) else deadline
            if replan:
                due = now
                self.db.execute("UPDATE jobs SET failures=0, error=NULL WHERE key=?", (key,))
            elif old and old["summary"] and not transition:
                # Keep the earliest batch, a startup flush, or a retry already in progress.
                due = old["due"]
            elif old and transition:
                self.db.execute("UPDATE jobs SET failures=0, error=NULL WHERE key=?", (key,))
            self.db.execute("""INSERT INTO jobs(key,title,summary,state,issue,parent,due,plan,plan_hash,revision)
                VALUES(?,?,?,?,?,?,?,?,?,1) ON CONFLICT(key) DO UPDATE SET
                title=excluded.title, summary=excluded.summary, state=excluded.state,
                issue=excluded.issue, due=excluded.due, plan=excluded.plan,
                plan_hash=excluded.plan_hash, revision=revision+1""",
                            (key, title, summary, state, issue, parent, due, draft, plan_hash))
            self.checkpoint(key, evidence_gap=evidence_gap)
            return "queued"

    def next_due(self):
        return self.one("SELECT min(due) FROM jobs")[0]

    def ready(self):
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM jobs WHERE due<=? ORDER BY due, rowid", (time.time(),))]

    def checkpoint(self, key, **fields):
        if not fields or not fields.keys() <= {"issue", "note", "intent", "evidence_gap"}:
            raise ValueError("Invalid checkpoint")
        columns = ", ".join(field + "=?" for field in fields)
        self.db.execute("UPDATE jobs SET " + columns + " WHERE key=?", (*fields.values(), key))

    def acknowledge(self, job, placement=None):
        with self.transaction():
            # Keep a newer edit that arrived while the worker was online.
            self.db.execute("""UPDATE jobs SET summary=NULL, due=NULL, error=NULL, failures=0,
                               title=NULL, plan=NULL, placement=?,
                               delivered=? WHERE key=? AND revision=?""",
                            (json.dumps(placement) if placement else None,
                             digest(job["summary"].encode()), job["key"], job["revision"]))
            now = time.time()
            self.db.execute("UPDATE settings SET deadline=? WHERE deadline IS NULL OR deadline<=?",
                            (now + HOUR, now))

    def fail(self, job, reason, retryable):
        failures = job["failures"]
        delay = RETRY[failures] if retryable and failures < len(RETRY) else None
        self.db.execute("""UPDATE jobs SET error=?, failures=failures+1, due=?
                           WHERE key=? AND revision=?""",
                        (reason, time.time() + delay if delay else None, job["key"], job["revision"]))

    def evidence_gaps(self):
        return [dict(r) for r in self.db.execute("""SELECT key, issue, evidence_gap AS warning
                        FROM jobs WHERE evidence_gap IS NOT NULL ORDER BY rowid""")]

    def status(self, key=None):
        captures = [dict(row) for row in self.db.execute("""
            SELECT key, original IS NOT NULL AS before, proposal IS NOT NULL AS proposal,
                   target IS NOT NULL AS auto_after FROM captures WHERE ? IS NULL OR key=?""", (key, key))]
        if key:
            row = self.one("""SELECT key, issue, state, error, due, summary IS NOT NULL AS pending, placement,
                              evidence_gap AS evidenceGap,
                              (SELECT count(*) FROM images WHERE key=j.key) AS queuedImages,
                              (SELECT count(*) FROM sent WHERE issue=j.issue) AS confirmedImages
                              FROM jobs j WHERE key=?""", key)
            outcome = dict(row) if row else None
            if outcome:
                outcome.update(json.loads(outcome.pop("placement") or "{}"))
            return {"paused": self.paused(), "outcome": outcome, "captures": captures}
        pending = [dict(row) for row in self.db.execute("""SELECT key,issue,state,due,error,
                   (SELECT count(*) FROM images WHERE key=j.key) AS images
                   FROM jobs j WHERE summary IS NOT NULL""")]
        return {"paused": self.paused(), "pending": pending, "captures": captures,
                "missingEvidence": self.evidence_gaps()}
