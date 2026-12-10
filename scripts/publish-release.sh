#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || ! -f "$1" ]]; then
  printf '%s\n' 'Kullanım: scripts/publish-release.sh SURUM_NOTLARI.md' >&2
  exit 1
fi

notes="$(cd -- "$(dirname -- "$1")" && pwd)/$(basename -- "$1")"
cd -- "$(dirname -- "$0")/.."

if [[ -n "$(git status --porcelain)" ]]; then
  printf '%s\n' 'Paketi yayımlamadan önce çalışma ağacını temizleyin.' >&2
  exit 1
fi

version="$(node -p 'require("./package.json").version')"
if [[ ! "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  printf '%s\n' 'Kararlı sürüm numarası major.minor.patch biçiminde olmalı.' >&2
  exit 1
fi

release_dir="$(mktemp -d)"
trap 'rm -r -- "$release_dir"' EXIT
npm pack --pack-destination "$release_dir"
cp -- "$release_dir/itsaplan-tracking-$version.tgz" "$release_dir/itsaplan-tracking.tgz"

gh release create "v$version" \
  "$release_dir/itsaplan-tracking-$version.tgz" "$release_dir/itsaplan-tracking.tgz" \
  --repo MesutARIDORU/itsaplan-tracking --target "$(git rev-parse HEAD)" \
  --title "It’s a Plan $version" --notes-file "$notes" --latest
