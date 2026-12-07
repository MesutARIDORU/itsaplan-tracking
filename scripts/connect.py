"""Reuse or register the selected deployment's Streamable HTTP MCP connection."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from common import connection_urls, locked, normalized_url, read_json, workspace_root, write_json


def codex_cli(executable, *args):
    result = subprocess.run([executable, "mcp", *args], text=True, capture_output=True, check=False)
    if result.returncode:
        raise ValueError("Codex MCP komutu başarısız. Bu istemcinin 'codex mcp' desteğini kontrol edin.")
    return result.stdout


def http_address(value):
    if isinstance(value, str):
        try:
            return normalized_url(value)
        except ValueError:
            pass
    return None


def register_codex(endpoint, executable):
    executable = executable or shutil.which("codex")
    if not executable:
        raise ValueError("Codex çalıştırılabilir dosyasını --codex-bin ile verin.")
    config_root = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    with locked(config_root / "config.toml"):
        active = {}
        for server in json.loads(codex_cli(executable, "list", "--json")):
            transport = server.get("transport") or {}
            address = http_address(transport.get("url")) if server.get("enabled", True) else None
            active[server["name"]] = {address}
        name, exists = choose_alias(active, endpoint)
        if not exists:
            codex_cli(executable, "add", name, "--url", endpoint)
            stored = json.loads(codex_cli(executable, "get", name, "--json"))
            if not stored.get("enabled", True) or http_address(stored.get("transport", {}).get("url")) != endpoint:
                raise ValueError("Codex'in kaydettiği MCP adresi doğrulanamadı.")
    return name, exists


def choose_alias(existing, endpoint):
    for name in sorted(existing, key=lambda n: (n != "itsaplan", n)):
        if existing[name] == {endpoint}:
            return name, True
    if "itsaplan" not in existing:
        return "itsaplan", False
    suffix = hashlib.sha256(endpoint.encode()).hexdigest()[:10]
    name = f"itsaplan-{suffix}"
    index = 2
    while name in existing:
        name = f"itsaplan-{suffix}-{index}"
        index += 1
    return name, False


def config_files(client, root, home, legacy):
    if client == "claude":
        return ([home / ".claude.json"], root / ".mcp.json", "url")
    if client == "gemini":
        return ([home / ".gemini/settings.json"], root / ".gemini/settings.json", "httpUrl")
    current = home / ".gemini/config/mcp_config.json"
    old = home / ".gemini/antigravity/mcp_config.json"
    if legacy:
        return ([], old, "serverUrl")
    return ([current], root / ".agents/mcp_config.json", "serverUrl")


def server_entries(config):
    entries = config.get("mcpServers", {})
    if not isinstance(entries, dict):
        raise ValueError("mcpServers alanının biçimini istemcide kontrol edin.")
    return entries


def collect(config, client, addresses):
    for name, data in server_entries(config).items():
        address = None
        if isinstance(data, dict) and not data.get("disabled") and not data.get("command"):
            if client == "claude" and data.get("type") in ("http", "streamable-http"):
                address = data.get("url")
            elif client == "gemini":
                address = data.get("httpUrl")
            elif client == "antigravity":
                address = data.get("serverUrl") or data.get("url")
        addresses.setdefault(name, set()).add(http_address(address))


def register_json(client, root, endpoint, legacy):
    home = Path.home()
    sources, target, field = config_files(client, root, home, legacy)
    boundary = (home if legacy else root).resolve()
    if not target.resolve().is_relative_to(boundary) or target.is_symlink():
        raise ValueError("MCP dosyası seçilen ayar klasörünün dışında.")
    with locked(target):
        addresses = {}
        for source in sources:
            user_config = read_json(source)
            collect(user_config, client, addresses)
            if client == "claude":
                local = user_config.get("projects", {}).get(str(root), {})
                collect(local, client, addresses)
        config = read_json(target)
        collect(config, client, addresses)
        name, exists = choose_alias(addresses, endpoint)
        if not exists:
            entry = {"type": "http", field: endpoint} if client == "claude" else {field: endpoint}
            config.setdefault("mcpServers", {})[name] = entry
            write_json(target, config)
            if server_entries(read_json(target)).get(name) != entry:
                raise ValueError("İstemciye yazılan MCP bağlantısı doğrulanamadı.")
    return name, exists


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client", choices=("codex", "gemini", "antigravity", "claude"), required=True)
    p.add_argument("--site", required=True)
    p.add_argument("--endpoint")
    p.add_argument("--separate-endpoint", action="store_true",
                   help="Kullanıcının bu site için doğruladığı ayrı MCP ağ geçidini kullan")
    p.add_argument("--workspace", default=".")
    p.add_argument("--codex-bin")
    p.add_argument("--legacy-antigravity", action="store_true", help="Eski IDE'nin kişisel MCP dosyasını kullan")
    args = p.parse_args()
    if args.legacy_antigravity and args.client != "antigravity":
        p.error("--legacy-antigravity yalnızca Antigravity için kullanılabilir.")
    site, endpoint = connection_urls(args.site, args.endpoint, args.separate_endpoint)
    if args.client == "codex":
        alias, reused = register_codex(endpoint, args.codex_bin)
    else:
        root = workspace_root(args.workspace)
        alias, reused = register_json(args.client, root, endpoint, args.legacy_antigravity)
    print(json.dumps({"client": args.client, "site": site, "endpoint": endpoint, "alias": alias,
                      "registration": "existing" if reused else "created"}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
