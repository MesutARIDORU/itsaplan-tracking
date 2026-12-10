![Bakelor It’s a Plan](assets/bakelor-itsaplan.svg)

# It’s a Plan project tracking

A skill for Codex, Gemini CLI, Google Antigravity, and Claude Code. Bind a workspace to a project in It’s a Plan, then find existing issues, update progress, and attach verification evidence.

## Installation

Requires Node.js 18+ and Python 3.9+. This command installs the shared skill for all four clients.

```sh
npx --yes --package=https://github.com/MesutARIDORU/itsaplan-tracking/releases/latest/download/itsaplan-tracking.tgz itsaplan-tracking --latest
```

Each run installs the latest stable GitHub release and upgrades an existing shared installation. Use `--clients codex claude` to select clients or `--help` to see the options.

[Direct Python installation](references/setup.md#install-directly-with-python)

## Updates

When invoked, the skill checks GitHub at most once per local calendar day. If a new version is available, it offers **Update now** or **Ask again tomorrow** in the user's language. The four clients share the daily check under the same user account. Approval installs the exact revision shown in the offer. [Upgrade an existing installation or schedule checks](references/setup.md)

## First use

Open the project you want to track. Start a new chat and say **“Track this project with It’s a Plan.”** Include the project's URL and the skill verifies the site and project through MCP. If you provide only the site, it asks for the project name, key, or URL.

In Codex Desktop, the 140 × 24 pixel Bakelor It’s a Plan signature appears above the first response. It follows the light or dark theme and lets you select and copy the name. Clients without inline signature support show **Bakelor It’s a Plan** as text.

The skill saves the project binding in the workspace. Before work begins, it shows the active issue's identifier, title, and status, plus its due date, related issues, or high priority when present. Click an issue identifier in chat to open it. On the board, filter by the `AI` label to find issues and subtasks created by the skill.

After the issue summary, choose **Pending issues**, **In progress**, or **By priority**. Select an issue in the chat list to see its title and scope. Choose **Do this** or type the same instruction to start or resume it. **Back to list** lets you choose another issue. In clients without buttons, type the item number or issue identifier. [Browse issues in chat](references/project-queries.md)

[Client-specific MCP setup and authentication](references/setup.md) · [Skill instructions](SKILL.md) · [Evidence, measurements, and blockers](references/delivery.md)
