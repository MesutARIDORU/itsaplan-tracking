"""Install the portable skill in the selected clients' discovery directories."""

import argparse
import os
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile

from common import locked, write_bytes


NAME = "itsaplan-tracking"
MANIFEST = "skill-files.txt"
CLIENTS = ("codex", "gemini", "antigravity", "claude")


def package_paths(manifest):
    paths = manifest.decode("utf-8").splitlines()
    if len(paths) != len(set(paths)) or not {"SKILL.md", MANIFEST, "scripts/update.py"}.issubset(paths):
        raise ValueError("Skill paketinin dosya listesi eksik veya geçersiz.")
    for relative in paths:
        if relative in ("SKILL.md", MANIFEST):
            continue
        path = PurePosixPath(relative)
        if not (
            len(path.parts) >= 2
            and path.parts[0] in {"agents", "assets", "references", "scripts"}
            and all(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.@-]*", part) for part in path.parts)
            and path.as_posix() == relative
        ):
            raise ValueError(f"Skill paketinde geçersiz yol: {relative}")
    return paths


def package_file(directory, relative):
    path = directory
    for part in relative.split("/"):
        path = path / part
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise ValueError(f"Skill dosya yolunda bağlantı var: {path}")
    return path


def snapshot(directory, paths):
    contents = {}
    for relative in paths:
        file = package_file(directory, relative)
        if file.exists():
            contents[relative] = file.read_bytes()
    return contents


def installed_directory(home):
    return home / ".agents/skills" / NAME


def client_destinations(home, clients):
    directories = {"codex": Path(os.environ.get("CODEX_HOME") or home / ".codex") / "skills",
                   "gemini": home / ".gemini/skills", "antigravity": home / ".gemini/config/skills",
                   "claude": home / ".claude/skills"}
    for client in dict.fromkeys(clients):
        yield client, directories[client] / NAME
    legacy = home / ".gemini/antigravity/skills"
    if "antigravity" in clients and legacy.is_dir():
        yield "antigravity (legacy)", legacy / NAME


def install_copy(package, destination):
    if destination.is_symlink() and not destination.exists():
        raise ValueError(f"Bozuk bağlantı var: {destination}")
    if destination.exists():
        if snapshot(destination, package) == package:
            return
        raise ValueError(f"Bu konumda farklı bir sürüm var: {destination}. İki kopyayı karşılaştırın.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        stage = Path(temporary) / NAME
        for relative, data in package.items():
            file = stage / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        stage.rename(destination)


def install_client(canonical, destination, package):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() or destination.is_symlink():
        install_copy(package, destination)
        return
    try:
        destination.symlink_to(canonical, target_is_directory=True)
    except OSError:
        install_copy(package, destination)


def managed_paths(directory, incoming):
    manifest = package_file(directory, MANIFEST)
    if manifest.is_file():
        return set(package_paths(manifest.read_bytes())) | incoming.keys()
    # Existing installations from before the manifest have the original layout.
    return incoming.keys()


def update_installation(canonical, package, destinations):
    if not canonical.is_dir() or canonical.is_symlink() or (canonical / ".git").exists():
        raise ValueError("Güncelleme için ortak kullanıcı kurulumu gerekli.")
    paths = managed_paths(canonical, package)
    previous = snapshot(canonical, paths)
    targets = {canonical.resolve(): previous}
    skipped = []
    for _, destination in destinations:
        target = destination.resolve()
        if target in targets or not destination.exists():
            continue
        if destination.is_symlink() or (target / ".git").exists():
            skipped.append(str(destination))
            continue
        current = snapshot(target, paths)
        if current == previous:
            targets[target] = current
        elif current != package:
            skipped.append(str(destination))

    # Keep the previous entry point available until its supporting files are in place.
    ordered_paths = sorted(paths, key=lambda relative: (relative == "SKILL.md", relative))
    applied = []
    try:
        for folder, before in targets.items():
            for relative in ordered_paths:
                if before.get(relative) == package.get(relative):
                    continue
                path = package_file(folder, relative)
                if relative in package:
                    write_bytes(path, package[relative])
                else:
                    path.unlink()
                applied.append((path, before.get(relative)))
    except (OSError, ValueError):
        for path, data in reversed(applied):
            if data is None:
                path.unlink(missing_ok=True)
            else:
                write_bytes(path, data)
        raise
    return skipped


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--clients", nargs="+", choices=CLIENTS, default=CLIENTS)
    p.add_argument("--upgrade", action="store_true", help="Kurulu ortak kopyayı bu paketle güncelle.")
    p.add_argument("--latest", action="store_true", help="GitHub’daki son kararlı sürümü bul ve kur.")
    args = p.parse_args()
    home = Path.home()
    source = Path(__file__).resolve().parents[1]
    canonical = installed_directory(home)
    if args.latest:
        from update import UPDATE_ERRORS, github_latest_release, github_package
        try:
            tag, revision = github_latest_release()
            package = github_package(revision)
        except UPDATE_ERRORS as error:
            raise ValueError(f"GitHub’daki son skill sürümü alınamadı. {error}") from error
        print(f"It’s a Plan {tag} ({revision[:7]})")
    else:
        paths = package_paths((source / MANIFEST).read_bytes())
        package = snapshot(source, paths)
        if len(package) != len(paths):
            raise ValueError("Skill paketinde eksik dosya var.")
    destinations = list(client_destinations(home, args.clients))
    with locked(canonical):
        upgrading = (args.upgrade or args.latest) and canonical.exists()
        skipped = update_installation(canonical, package, destinations) if upgrading else []
        install_copy(package, canonical)
        for client, destination in destinations:
            if str(destination) in skipped:
                print(f"{client}: Yerel kopya korundu ({destination})", file=sys.stderr)
            else:
                install_client(canonical, destination, package)
                print(f"{client}: {destination}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
