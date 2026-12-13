"""Prepare a compact JPEG copy of an actual verification screenshot."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from common import write_bytes


def convert(source, dest, edge, quality):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        Image = None
    if Image is not None:
        with Image.open(source) as picture:
            picture = ImageOps.exif_transpose(picture).convert("RGBA")
            picture.thumbnail((edge, edge), getattr(Image, 'Resampling', Image).LANCZOS)
            canvas = Image.new("RGB", picture.size, "white")
            canvas.paste(picture, mask=picture.getchannel("A"))
            canvas.save(dest, format="JPEG", quality=quality, optimize=True)
    elif shutil.which("magick"):
        subprocess.run(["magick", str(source), "-auto-orient", "-resize", f"{edge}x{edge}>",
                        "-background", "white", "-alpha", "remove", "-alpha", "off", "-strip",
                        "-quality", str(quality), str(dest)], check=True, capture_output=True)
    elif shutil.which("sips"):
        info = subprocess.check_output(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(source)], text=True)
        dimensions = [int(x) for x in re.findall(r"pixel(?:Width|Height):\s*(\d+)", info)]
        if len(dimensions) != 2:
            raise ValueError("Görselin boyutu okunamadı.")
        size = ["--resampleHeightWidthMax", str(edge)] if max(dimensions) > edge else []
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(quality),
                        *size, str(source), "--out", str(dest)], check=True, capture_output=True)
    else:
        raise ValueError("JPEG dönüşümü için Pillow, ImageMagick veya macOS sips gerekli.")


def prepare(source, edge):
    with tempfile.TemporaryDirectory() as temporary:
        jpg = Path(temporary) / "evidence.jpg"
        for quality in (70, 65, 60):
            convert(source, jpg, edge, quality)
            data = jpg.read_bytes()
            if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9"):
                raise ValueError("Geçerli bir JPEG üretilemedi.")
            if len(data) <= 150 * 1024:
                break
        return data, quality


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--max-edge", type=int, default=1600)
    args = p.parse_args()
    source, dest = args.source.resolve(strict=True), args.output.resolve()
    if dest == source or dest.suffix.lower() != ".jpg" or args.max_edge < 1:
        p.error("Kaynak korunmalı, çıktı ayrı bir .jpg olmalı ve boyut pozitif olmalı.")
    data, quality = prepare(source, args.max_edge)
    write_bytes(dest, data)
    print(f"{dest.name} | image/jpeg | {len(data)} bayt | JPEG %{quality}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
