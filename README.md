![Bakelor It’s a Plan](assets/bakelor-itsaplan.svg)

# It’s a Plan project tracking

A skill for Codex, Gemini CLI, Google Antigravity, and Claude Code. Track confirmed work in the background while development continues.

## Installation

Requires Node.js 18+ and Python 3.9+. This command installs the shared skill for all four clients.

```sh
npx --yes --package=https://github.com/MesutARIDORU/itsaplan-tracking/releases/latest/download/itsaplan-tracking.tgz itsaplan-tracking --latest
```

Each run installs the latest stable GitHub release and upgrades an existing shared installation. Use `--clients codex claude` to select clients or `--help` to see the options.

[Direct Python installation](references/setup.md#install-directly-with-python)

## Updates

On explicit invocation or after eligible background work, the skill checks GitHub at most once per local calendar day. If a new version is available, it offers **Update now** or **Ask again tomorrow** in the user's language. The four clients share the daily check under the same user account. Approval installs the exact revision shown in the offer. [Upgrade an existing installation or schedule checks](references/setup.md)

## First use

Open the project you want to track. Start a new chat and say **“Track this project with It’s a Plan.”** Include the project's URL and the skill verifies the site and project through MCP. If you provide only the site, it asks for the project name, key, or URL.

## What gets tracked

| Request | Result |
| --- | --- |
| “Show three designs” or “I like the second one” | Stays in chat. No tracker requests, issues or files. |
| “Implement the second design” | A background agent finds or creates one issue while implementation starts. |
| “Tighten the spacing” | Part of the same work, with no separate update. |
| “The rollout is blocked pending approval” | The worker records one actionable blocker. |
| Verified delivery | A short result with evidence. Files are uploaded only when requested or agreed. |

Automatic tracking requires a client that permits background sub-agents with MCP access. When unavailable, development continues with tracking unsynced. The main task never waits for the board. Click a confirmed issue identifier to open it. The `AI` label identifies issues and subtasks created by this skill.

## Browse in chat

Open the issue menu and choose **Pending issues**, **In progress**, or **By priority**. Select an issue in the chat list to see its title and scope. Choose **Do this** or type the same instruction to start or resume it. **Back to list** lets you choose another issue. In clients without buttons, type the item number or issue identifier. [Browse issues in chat](references/project-queries.md)

[Client-specific MCP setup and authentication](references/setup.md) · [Skill instructions](SKILL.md) · [Evidence, measurements, and blockers](references/delivery.md)
