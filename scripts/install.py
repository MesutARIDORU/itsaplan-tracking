"""Install the portable skill in the selected clients' discovery directories."""

import argparse
from pathlib import Path
import os
import shutil
import sys
import tempfile

from common import locked


NAME = "itsaplan-tracking"
FILES = (
    "SKILL.md", "agents/openai.yaml", "assets/bakelor-itsaplan.svg", "assets/chat-header.html.in",
    "assets/bakelor-itsaplan.png", "assets/bakelor-itsaplan@2x.png",
    "assets/bakelor-itsaplan-dark.png", "assets/bakelor-itsaplan-dark@2x.png",
    "references/setup.md", "references/project-queries.md",
    "scripts/install.py", "scripts/common.py", "scripts/connect.py",
    "scripts/project.py", "scripts/evidence.py", "scripts/chat_header.py",
)
CLIENTS = ("codex", "gemini", "antigravity", "claude")


def install_copy(source, destination):
    if destination.is_symlink() and not destination.exists():
        raise ValueError(f"Bozuk bağlantı var: {destination}")
    if destination.exists():
        if all((destination / f).is_file() and (source / f).read_bytes() == (destination / f).read_bytes()
               for f in FILES):
            return
        raise ValueError(f"Bu konumda farklı bir sürüm var: {destination}. İki kopyayı karşılaştırın.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        stage = Path(temporary) / NAME
        for relative in FILES:
            (stage / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / relative, stage / relative)
        stage.rename(destination)


def install_client(canonical, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() or destination.is_symlink():
        install_copy(canonical, destination)
        return
    try:
        destination.symlink_to(canonical, target_is_directory=True)
    except OSError:
        install_copy(canonical, destination)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--clients", nargs="+", choices=CLIENTS, default=CLIENTS)
    args = p.parse_args()
    home = Path.home()
    source = Path(__file__).resolve().parents[1]
    canonical = home / ".agents/skills" / NAME
    directories = {"codex": Path(os.environ.get("CODEX_HOME") or home / ".codex") / "skills",
                   "gemini": home / ".gemini/skills", "antigravity": home / ".gemini/config/skills",
                   "claude": home / ".claude/skills"}
    with locked(canonical):
        install_copy(source, canonical)
        for client in dict.fromkeys(args.clients):
            install_client(canonical, directories[client] / NAME)
            print(f"{client}: {directories[client] / NAME}")
        legacy = home / ".gemini/antigravity/skills"
        if "antigravity" in args.clients and legacy.is_dir():
            install_client(canonical, legacy / NAME)
            print(f"antigravity (legacy): {legacy / NAME}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(str(error))
