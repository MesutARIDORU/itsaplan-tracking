"""Prepare the non-interactive It’s a Plan signature for the current Codex chat."""

import argparse
import hashlib
import json
from itertools import count
from pathlib import Path

from common import locked, write_bytes


def prepare(directory):
    assets = Path(__file__).resolve().parents[1] / "assets"
    template = (assets / "chat-header.html.in").read_text(encoding="utf-8")
    artwork = (assets / "bakelor-itsaplan.svg").read_text(encoding="utf-8")
    content = template.replace("<!-- artwork -->", artwork.strip()).encode("utf-8")
    stem = "bakelor-itsaplan-header-" + hashlib.sha256(content).hexdigest()[:12]
    with locked(directory / stem):
        for number in count(1):
            suffix = "" if number == 1 else f"-{number}"
            target = directory / f"{stem}{suffix}.html"
            if target.is_symlink():
                continue
            if not target.exists():
                write_bytes(target, content)
                return target
            if target.is_file() and target.read_bytes() == content:
                return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Bu sohbete ayrılmış görselleştirme dizini")
    args = parser.parse_args()
    directory = args.directory.expanduser().resolve()
    try:
        target = prepare(directory)
    except OSError as error:
        parser.exit(1, f"{error}\n")
    reference = json.dumps({"path": str(target)}, ensure_ascii=False, separators=(",", ":"))
    print(f"visualize{reference}")


if __name__ == "__main__":
    main()
