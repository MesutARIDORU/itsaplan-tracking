# Setup and first use

## Install the skill

Run the following command with Node.js 18+ and Python 3.9+.

```sh
npx --yes --package=https://github.com/MesutARIDORU/itsaplan-tracking/releases/latest/download/itsaplan-tracking.tgz itsaplan-tracking --latest
```

The installer selects all four clients by default. To select specific clients, append `--clients gemini claude`. It installs a shared copy under your personal `.agents/skills` directory and links to it from each client's skill directory. When directory links are unavailable, it copies the files. You can run the installer again.

`--latest` downloads the latest stable GitHub Release and upgrades an existing shared installation. Use the numbered package to install a specific release. You can also approve subsequent updates in chat. If you run the skill directly from a Git checkout, update it with Git.

The daily check uses the machine's local calendar date. The personal `.config/itsaplan-tracking/updates.json` file shares the check and the pending offer across clients under the same user account. Project and MCP settings are stored separately. To check while the client is closed, schedule a `check` call to the installed helper. Show an offer only for `update_available` and wait for explicit approval of that offer before installing.

Open the project you want to track. In a new chat, say **“Track this project with It’s a Plan.”** You can also use `$itsaplan-tracking` in Codex or `/itsaplan-tracking` in Claude Code. You can include the project URL in that first message.

### Install directly with Python

Extract the GitHub archive and run this command from the extracted directory. On Windows, you can use `py -3` in place of `python3` if the Python launcher is installed.

```sh
python3 scripts/install.py
```

### Publish a GitHub release

Increase the version in `package.json` and push the changes to GitHub. Then run `bash scripts/publish-release.sh RELEASE_NOTES.md`. The script publishes both the numbered package and the `itsaplan-tracking.tgz` asset used by the stable installer link.

## Configure the MCP connection

Replace uppercase placeholders with real values. Run these commands from the skill directory and use the project's root as the workspace. Apply your shell's quoting rules in PowerShell or other shells.

```sh
python3 scripts/project.py status --workspace "WORKSPACE"
python3 scripts/project.py link --project-url "PROJECT_URL"
python3 scripts/connect.py --client codex --workspace "WORKSPACE" --site "SITE_URL"
```

Use the active client's name for `--client`. The helper reuses an existing connection to the same address. If the same name points to another server, the helper picks a separate name and returns the `alias` to use. If necessary, pass the executable path with `--codex-bin`.

| Client | Where the MCP connection is registered | How to enable it |
| --- | --- | --- |
| `codex` | User configuration through the built-in `codex mcp add` command | If OAuth is required, run `codex mcp login CONNECTION_NAME`. Reload tools in a new session. |
| `gemini` | `mcpServers` and `httpUrl` in the project's `.gemini/settings.json` | Check with `/mcp` in Gemini CLI. If prompted, sign in with `/mcp auth CONNECTION_NAME`. |
| `antigravity` | `mcpServers` and `serverUrl` in the project's `.agents/mcp_config.json` | Refresh the MCP servers screen and sign in if prompted. Pass `--legacy-antigravity` if the older IDE uses the personal `.gemini/antigravity/mcp_config.json` file. |
| `claude` | `type: http` and `url` in the project's `.mcp.json` | Open the project in Claude Code, approve the connection if needed, and authenticate through `/mcp`. |

The helper uses `api/mcp` under the selected site by default. If the deployment uses another path, pass the exact URL from its MCP settings with `--endpoint`. The project URL and MCP endpoint are separate inputs. Check the actual endpoint if the request returns a sign-in page or a 404. For a separate corporate MCP gateway, confirm the site administrator's address with the user. Pass `--separate-endpoint` to both `connect.py` and `project.py bind` for that binding. Use the new server's authentication.

Have the user complete OAuth in their client. If the server needs a key, use the client's secure credential store or secret provider. Keep keys out of chat, project files, command-line arguments, and issues. If the helper cannot edit a custom or commented config file, add the connection in the client's MCP settings. Local JSON or CLI configuration registers the connection. Verify access with real `list_projects` and `get_project` calls on that connection.

## Save and use the project binding

The site and endpoint must belong to the same deployment. If the user gave a direct URL, match the returned `teamRef` and `key`. Use the verified project's `id`, `ref`, `name`, `teamRef`, and `key` values as shown below.

```sh
python3 scripts/project.py bind --workspace "WORKSPACE" \
  --site "SITE_URL" --endpoint "MCP_URL" \
  --id PROJECT_ID --ref "FULL_REF" --name "PROJECT_NAME" \
  --team "TEAM_REF" --key "PROJECT_KEY" --project-url "PROJECT_URL"
```

`--project-url` is optional when selecting by name or key. In a Git repository, the helper saves the binding at the repository root. Otherwise, it uses the selected folder. `.itsaplan/project.json` records the project identity. Your personal `.config/itsaplan-tracking/workspaces` directory stores the site, endpoint, and project ID you approved for that folder. The short instructions added to `AGENTS.md`, `GEMINI.md`, and `CLAUDE.md` enable tracking in future chats. Another client reads the same project file and can register its own MCP connection if needed. To switch projects, confirm the new selection with the user, then add `--replace` to `bind`.

On the next explicit bind, the helper upgrades the previous generated tracking block in place. Custom instructions and tracking pauses are preserved. A skill update alone leaves workspace files untouched.

## Visual evidence

For approved UI changes, follow [automatic UI evidence](delivery.md#automatic-ui-evidence). The built-in local capture uses Node.js 18+ and a Chromium browser. Set `CHROME_BIN` to the browser executable if necessary. Signed-in, interactive and device views use the client's capture tools. The queue and worker handle conversion and upload.

To check a JPEG copy locally, run

```sh
python3 scripts/evidence.py "SCREENSHOT" "verification.jpg"
```

The helper uses Pillow, ImageMagick, or macOS sips. If none is available, use the client's JPEG export at 70% quality. Before uploading, check that the image shows the relevant work, that text is legible, and that it is safe to share.

## Worker access

The installed Python helpers include the SQLite queue and worker. They run under the current user. Nothing needs to be scheduled in the operating system. The first eligible skill use in a new project session triggers recovery. Clients that provide a workspace startup event can invoke the same `open` command once with a stable session ID. Respect workspace tracking pauses before doing so.

By default the worker uses a matching, enabled user-level Codex CLI MCP connection. The CLI needs to support app-server tool calls. The worker opens a temporary MCP context and makes no model turn. Complete the normal client login when required. The worker never reads an OAuth cache. All four clients can share this transport.

For installations without a compatible Codex CLI, supply `ITSAPLAN_MCP_URL` and `ITSAPLAN_MCP_TOKEN` through a trusted user-level secret provider in the launching client's environment. Use the verified MCP endpoint and a bearer accepted by that deployment. The URL must match exactly. The worker refuses redirects. Never put credentials in a project, chat or CLI argument. If neither transport is available, the queue waits locally. Once the connection is ready, use the [queue commands](delivery.md#scheduling-and-recovery) to retry.
