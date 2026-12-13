"""Shared local I/O and URL handling for the It’s a Plan skill."""

import contextlib
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
from urllib.parse import unquote, urlsplit, urlunsplit


def workspace_root(directory):
    directory = Path(directory).resolve(strict=True)
    if not directory.is_dir():
        raise ValueError("Çalışma klasörü bulunamadı.")
    try:
        git = subprocess.run(["git", "-C", str(directory), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, check=False)
    except FileNotFoundError:
        git = None
    if git and git.returncode == 0:
        return Path(git.stdout.strip()).resolve()
    for parent in (directory, *directory.parents):
        if (parent / ".itsaplan" / "project.json").is_file():
            return parent
    return directory


def normalized_url(value, *, share_link=False):
    if not isinstance(value, str):
        raise ValueError("Geçerli bir web adresi gerekli.")
    value = value.strip()
    if any(c.isspace() or ord(c) < 32 for c in value) or "\\" in value:
        raise ValueError("Web adresinin biçimini kontrol edin.")
    u = urlsplit(value)
    host = u.hostname
    if not host or u.username is not None or u.password is not None:
        raise ValueError("Sunucu adresini kullanıcı adı veya parola eklemeden verin.")
    try:
        local = ipaddress.ip_address(host).is_loopback
    except ValueError:
        local = host == "localhost"
    if u.scheme != "https" and not (local and u.scheme == "http"):
        raise ValueError("HTTPS adresi gerekli. Yerel denemede HTTP kullanılabilir.")
    if not share_link and (u.query or u.fragment):
        raise ValueError("Site ve MCP adreslerini sorgu parametresi veya anahtar olmadan verin.")
    path = u.path.rstrip("/")
    for part in path.split("/"):
        decoded = unquote(part)
        if decoded in (".", "..") or "/" in decoded or "\\" in decoded or any(ord(c) < 32 for c in decoded):
            raise ValueError("Adres yolu geçersiz.")
    authority = f"[{host}]" if ":" in host else host
    if u.port is not None and u.port != (443 if u.scheme == "https" else 80):
        authority += f":{u.port}"
    return urlunsplit((u.scheme, authority, path, "", ""))


def in_site(site, other):
    return other == site or other.startswith(site + "/")


def connection_urls(site, endpoint=None, separate=False):
    site = normalized_url(site)
    endpoint = normalized_url(endpoint) if endpoint else site + "/api/mcp"
    if not in_site(site, endpoint) and not separate:
        raise ValueError("MCP adresi seçilen kurulumun dışında. Site ve MCP adresini kontrol edin.")
    return site, endpoint


def read_json(path):
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(value, dict):
            raise ValueError
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"{path.name} geçerli bir JSON nesnesi değil. İstemcinin yerleşik MCP ayarlarını kullanın.") from exc
    return value


def write_bytes(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() == data:
            return
        mode = stat.S_IMODE(path.stat().st_mode)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def write_json(path, value):
    write_bytes(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


@contextlib.contextmanager
def locked(resource, *, blocking=True):
    """Serialize runs from different clients without leaving locks in the project."""
    lock_dir = Path.home() / ".cache" / "itsaplan-tracking" / "locks"
    lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    digest = hashlib.sha256(str(resource).encode()).hexdigest()
    with (lock_dir / digest).open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            if not handle.tell():
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX if blocking else fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
