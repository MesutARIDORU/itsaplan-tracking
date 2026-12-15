"""Resolve a project link and persist an MCP-verified workspace binding."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit, urlunsplit

from common import connection_urls, in_site, locked, normalized_url, read_json, workspace_root, write_bytes, write_json


BEGIN = "<!-- itsaplan-tracking:start -->"
END = "<!-- itsaplan-tracking:end -->"
LEGACY_RULE = """For every development task in this workspace, use the itsaplan-tracking skill.
Read .itsaplan/project.json and verify that project's identity through its MCP connection.
Find or open the issue, update progress and blockers, then record verification and share the issue ID.
Only assign a cycle when the user schedules the work. If the connection is unavailable, report it."""

DELEGATE_RULE = """Respect any pause of It’s a Plan tracking. Skip experiments, prototypes, previews and routine iterations entirely.
For confirmed deliverables in this workspace, use itsaplan-tracking and delegate automatic MCP/HTTP tracking to one background sub-agent.
Start and deliver the main work without waiting. If delegation is unavailable, skip automatic sync.
Reuse the issue and record only material decisions, real blockers and verified outcomes. No automatic attachments."""


HOURLY_RULE = """Respect any pause of It’s a Plan tracking. Skip experiments, prototypes, previews and routine iterations.
For confirmed deliverables use itsaplan-tracking. On first use in a new session run its local open command once.
Save only agreed decisions, real blockers and verified results to its local queue. No automatic attachments.
Continue without waiting. The skill sends hourly summaries in the background. Never delegate tracking to an agent."""

CAPTURE_RULE = """Respect any pause of It’s a Plan tracking. Skip experiments, prototypes, previews and routine iterations.
For confirmed deliverables use itsaplan-tracking. On first use in a new session run its local open command once.
For approved UI changes automatically capture the affected view before the first edit and again after verification.
Use the skill's capture command and the same key for done. Include an approved design if available. Exclude sensitive data.
Save only agreed decisions, real blockers and verified results. Continue without waiting. The worker uploads UI screenshots
on completion and sends hourly summaries in the background. Never delegate tracking to an agent."""

PLANNING_RULE = """Respect any pause of It’s a Plan tracking. Skip experiments, prototypes, previews and routine iterations.
For confirmed deliverables use itsaplan-tracking. On first use in a new session run its local open command once.
Apply the skill's planning rules to the bound project. Reuse or create initiatives for approved phases and milestones,
and cycles for confirmed work periods. Respect project scheduling rules. Keep ordinary fixes as issues.
For approved UI changes automatically capture the affected view before the first edit and again after verification.
Use the skill's capture command and the same key for done. Include an approved design if available. Exclude sensitive data.
Save only agreed plans, decisions, real blockers and verified results. Continue without waiting. The worker uploads UI
screenshots on completion and sends hourly summaries in the background. Never delegate tracking to an agent."""

RULE = """Respect any pause of It’s a Plan tracking. Skip experiments, prototypes, previews and routine iterations.
For confirmed deliverables use itsaplan-tracking. On first use in a new session run its local open command once.
Apply the skill's planning rules. Reuse or create initiatives for approved phases and milestones, and cycles for confirmed work periods.
For approved UI changes capture the actual shareable view before the first edit and again after verification.
Run sync.py capture with the same workspace and key as record. Use --url with --selector for local pages.
For signed-in or mobile views stage --before PATH, then save the verified screenshot to afterPath or pass --after PATH.
On done check queuedImages, confirmedImages and warning. Recover missingEvidence on the same key. Use --no-ui only for nonvisual work.
Never share sensitive data. Save only decisions, blockers and verified results. Continue without waiting.
The worker uploads screenshots on completion and sends hourly summaries in the background. Never delegate tracking to an agent."""


def receipt(root):
    key = hashlib.sha256(str(root).encode()).hexdigest()
    return Path.home() / ".config" / "itsaplan-tracking" / "workspaces" / (key + ".json")


def identity(binding):
    return {key: binding.get(key) for key in ("site", "endpoint", "projectId")}


def resolve_link(link, site=None):
    url = normalized_url(link, share_link=True)
    parsed = urlsplit(url)
    parts = parsed.path.strip("/").split("/")
    if len(parts) >= 4 and parts[-2] in ("view", "cycles") and parts[-1].isdecimal():
        parts = parts[:-2]
        url = urlunsplit((parsed.scheme, parsed.netloc, "/" + "/".join(parts), "", ""))
    if site:
        site = normalized_url(site)
        if not in_site(site, url):
            raise ValueError("Proje bağlantısı seçilen siteye ait değil.")
        relative = url[len(site):].strip("/").split("/")
        if len(relative) != 2 or not all(relative):
            raise ValueError("Projenin ana sayfasına ait takım/proje bağlantısını verin.")
    else:
        if len(parts) < 2 or not all(parts):
            raise ValueError("Projenin ana sayfa bağlantısı gerekli. Site adresiyse ardından proje adını sorun.")
        relative = parts[-2:]
        prefix = "/".join(parts[:-2])
        site = urlunsplit((parsed.scheme, parsed.netloc, "/" + prefix if prefix else "", "", ""))
    return {"site": site, "projectUrl": url, "team": unquote(relative[0]), "key": unquote(relative[1])}


def instructions(path):
    existing = path.read_bytes() if path.exists() else b""
    text = existing.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    if BEGIN in text or END in text:
        if text.count(BEGIN) != 1 or text.count(END) != 1 or text.index(BEGIN) > text.index(END):
            raise ValueError(f"{path.name} içinde eksik veya yinelenen It’s a Plan bloğu var.")
        # Preserve pauses, hand-edited instructions and the original line endings.
        new = newline.join((BEGIN, RULE.replace("\n", newline), END))
        for previous in (LEGACY_RULE, DELEGATE_RULE, HOURLY_RULE, CAPTURE_RULE, PLANNING_RULE):
            old = newline.join((BEGIN, previous.replace("\n", newline), END))
            text = text.replace(old, new, 1)
        return text.encode("utf-8")
    gap = "" if not text else newline if text.endswith("\n") else newline * 2
    body = "\n".join([BEGIN, RULE, END, ""]).replace("\n", newline)
    return existing + (gap + body).encode("utf-8")


def refresh_rules(root):
    """Upgrade only exact, generated blocks in a confirmed, enabled workspace."""
    with locked(root / ".itsaplan/project.json"):
        for name in ("AGENTS.md", "GEMINI.md", "CLAUDE.md"):
            target = root / name
            if target.is_symlink() or not target.is_file():
                continue
            existing = target.read_bytes()
            if BEGIN.encode() not in existing:
                continue
            upgraded = instructions(target)
            if existing != upgraded and target.read_bytes() == existing:
                write_bytes(target, upgraded, mode=target.stat().st_mode & 0o777)


def bind(args):
    root = workspace_root(args.workspace)
    path = root / ".itsaplan" / "project.json"
    site, endpoint = connection_urls(args.site, args.endpoint, args.separate_endpoint)
    if args.id < 1 or not all(s.strip() for s in (args.ref, args.name, args.team, args.key)):
        raise ValueError("MCP'den dönen proje kimliği, referansı, adı, takım ve proje kodu gerekli.")
    binding = {"version": 1, "site": site, "endpoint": endpoint, "projectId": args.id,
               "projectRef": args.ref, "name": args.name, "team": args.team, "key": args.key}
    if args.project_url:
        target = resolve_link(args.project_url, site)
        if target["team"].casefold() != args.team.casefold() or target["key"].casefold() != args.key.casefold():
            raise ValueError("Bağlantının takım/proje kodu MCP sonucuyla uyuşmuyor.")
        binding["projectUrl"] = target["projectUrl"]
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise ValueError("Proje eşlemesi çalışma klasörünün içinde saklanmalı.")
    with locked(path):
        current = read_json(path)
        same = current.get("site") == site and current.get("projectId") == args.id
        if current and not same and not args.replace:
            raise ValueError("Bu klasör başka bir projeye bağlı. Hedef değişimi istendiğinde --replace kullanın.")
        if same and not args.project_url and current.get("team") == args.team and current.get("key") == args.key:
            if current.get("projectUrl"):
                binding["projectUrl"] = current["projectUrl"]
        # Prepare all files first. Several clients may link their instructions to the same file.
        updates = {}
        for name in ("AGENTS.md", "GEMINI.md", "CLAUDE.md"):
            target = (root / name).resolve()
            if not target.is_relative_to(root):
                raise ValueError(f"{name} bu klasörün dışında. Takip talimatı proje içinde tutulmalı.")
            updates[target] = instructions(target)
        for target, data in updates.items():
            write_bytes(target, data, mode=0o644)
        write_json(path, binding)
        write_json(receipt(root), identity(binding))
    return binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    link = sub.add_parser("link", help="Projenin ana sayfa bağlantısından site ve proje adayını al")
    link.add_argument("--project-url", required=True)
    link.add_argument("--site")
    status = sub.add_parser("status", help="Bu klasöre kaydedilmiş proje eşlemesini göster")
    status.add_argument("--workspace", default=".")
    c = sub.add_parser("bind", help="Salt okunur MCP doğrulamasından sonra projeyi eşle")
    c.add_argument("--workspace", default=".")
    for flag in ("site", "endpoint", "ref", "name", "team", "key"):
        c.add_argument("--" + flag, required=True)
    c.add_argument("--id", type=int, required=True)
    c.add_argument("--project-url")
    c.add_argument("--replace", action="store_true")
    c.add_argument("--separate-endpoint", action="store_true",
                   help="Kullanıcının bu site için doğruladığı ayrı MCP ağ geçidini kullan")
    args = parser.parse_args()
    if args.command == "link":
        result = resolve_link(args.project_url, args.site)
    elif args.command == "status":
        root = workspace_root(args.workspace)
        path = root / ".itsaplan" / "project.json"
        binding = read_json(path)
        result = {"bound": bool(binding), "confirmed": bool(binding) and read_json(receipt(root)) == identity(binding),
                  "binding": binding or None}
    else:
        result = bind(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
