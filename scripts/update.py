"""Check the public GitHub source and apply only the revision offered in chat."""

import argparse
from datetime import date
from io import BytesIO
import json
from pathlib import Path
import re
import ssl
import sys
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

from common import locked, read_json, write_json
from install import (
    CLIENTS, MANIFEST, NAME, client_destinations, installed_directory,
    managed_paths, package_paths, snapshot, update_installation,
)


REPO = "MesutARIDORU/itsaplan-tracking"
REPO_API = f"https://api.github.com/repos/{REPO}"
HEAD_URL = f"{REPO_API}/commits/main"
MAX_ARCHIVE = 8 * 1024 * 1024
UPDATE_ERRORS = (OSError, ValueError, KeyError, BadZipFile)


def fetch(url, limit):
    request = Request(url, headers={"User-Agent": NAME})
    macos_certificates = Path("/etc/ssl/cert.pem")
    context = ssl.create_default_context()
    if sys.platform == "darwin" and not ssl.get_default_verify_paths().cafile and macos_certificates.is_file():
        context.load_verify_locations(cafile=str(macos_certificates))
    with urlopen(request, timeout=8, context=context) as response:
        if response.geturl() != url:
            raise ValueError("GitHub isteği beklenmeyen bir adrese yönlendirildi.")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("GitHub yanıtı beklenen boyutu aşıyor.")
    return data


def valid_revision(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("GitHub sürüm kimliği geçersiz.")
    return value


def github_head():
    return valid_revision(json.loads(fetch(HEAD_URL, 256 * 1024))["sha"])


def github_latest_release():
    latest = json.loads(fetch(f"{REPO_API}/releases/latest", 256 * 1024))
    tag = latest["tag_name"]
    if not isinstance(tag, str) or not re.fullmatch(r"v?[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("GitHub’daki sürüm etiketi geçersiz.")
    commit = json.loads(fetch(f"{REPO_API}/commits/refs%2Ftags%2F{tag}", 256 * 1024))
    return tag, valid_revision(commit["sha"])


def github_package(revision):
    revision = valid_revision(revision)
    url = f"https://codeload.github.com/{REPO}/zip/{revision}"
    prefix = f"{NAME}-{revision}/"
    with ZipFile(BytesIO(fetch(url, MAX_ARCHIVE))) as archive:
        manifest = archive.getinfo(prefix + MANIFEST)
        if manifest.file_size > 64 * 1024:
            raise ValueError("Skill dosya listesi beklenen boyutu aşıyor.")
        files = [archive.getinfo(prefix + relative) for relative in package_paths(archive.read(manifest))]
        if sum(file.file_size for file in files) > MAX_ARCHIVE:
            raise ValueError("Skill paketi beklenen boyutu aşıyor.")
        return {file.filename[len(prefix):]: archive.read(file) for file in files}


def older_package(canonical, package):
    """An unpublished local upgrade can be ahead of the GitHub branch."""
    def version(skill):
        field = re.search(rb'^  version: "(\d+)\.(\d+)\.(\d+)"\r?$', skill.split(b"\n---", 1)[0], re.M)
        return tuple(map(int, field.groups())) if field else (0, 0, 0)
    return version(package["SKILL.md"]) < version((canonical / "SKILL.md").read_bytes())


def check(canonical, state_path, state):
    today = date.today().isoformat()
    if state.get("checkedOn", "") >= today:
        return {"status": "already_checked"}

    state["checkedOn"] = today
    write_json(state_path, state)
    revision = github_head()
    if state.get("installedRevision") != revision:
        package = github_package(revision)
        if older_package(canonical, package):
            state.pop("offeredRevision", None)
            write_json(state_path, state)
            return {"status": "up_to_date"}
        if snapshot(canonical, managed_paths(canonical, package)) != package:
            state["offeredRevision"] = revision
            write_json(state_path, state)
            return {"status": "update_available", "revision": revision,
                    "url": f"https://github.com/{REPO}/commit/{revision}"}
        state["installedRevision"] = revision
    state.pop("offeredRevision", None)
    write_json(state_path, state)
    return {"status": "up_to_date"}


def respond(home, canonical, state_path, state, action, revision):
    if valid_revision(revision) != state.get("offeredRevision"):
        raise ValueError("Bu GitHub sürümü için bekleyen güncelleme teklifi yok.")
    result = {"status": "deferred"}
    if action == "apply":
        package = github_package(revision)
        if older_package(canonical, package):
            raise ValueError("Kurulu skill, önerilen sürümden daha yeni.")
        skipped = update_installation(canonical, package, client_destinations(home, CLIENTS))
        state["installedRevision"] = revision
        result = {"status": "updated", "revision": revision, "skipped": skipped}
    state.pop("offeredRevision")
    write_json(state_path, state)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("check")
    commands.add_parser("apply").add_argument("revision")
    commands.add_parser("defer").add_argument("revision")
    args = parser.parse_args()

    home = Path.home()
    canonical = installed_directory(home)
    state_path = home / ".config/itsaplan-tracking/updates.json"
    result = {"status": "not_installed"}
    if (canonical / MANIFEST).is_file() and not canonical.is_symlink() and not (canonical / ".git").exists():
        try:
            with locked(canonical):
                state = read_json(state_path)
                if args.action == "check":
                    result = check(canonical, state_path, state)
                else:
                    result = respond(home, canonical, state_path, state, args.action, args.revision)
        except UPDATE_ERRORS as error:
            result = {"status": "unavailable" if args.action == "check" else "error",
                      "message": str(error)}
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["status"] == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
