![Bakelor It’s a Plan](assets/bakelor-itsaplan.svg)

# It’s a Plan project tracking

A skill for Codex, Gemini CLI, Google Antigravity, and Claude Code. Save confirmed work locally and send a short summary each hour while development continues.

## Planning across projects

The assistant recognizes approved phases, milestones and time boxes in the conversation. It selects the appropriate structure for each connected project. The background worker reuses matching initiatives and cycles or creates missing ones. An issue can belong to both. Single-task deadlines stay on the issue.

The skill also supports dependencies, project-specific issue types, priorities and acceptance checklists. The worker checks names, dates and project access before writing. A conflict stays local for review. [Planning examples and native reports](references/planning.md)

## Installation

Requires Node.js 18+ and Python 3.9+. This command installs the shared skill for all four clients.

```sh
npx --yes --package=https://github.com/MesutARIDORU/itsaplan-tracking/releases/latest/download/itsaplan-tracking.tgz itsaplan-tracking --latest
```

Each run installs the latest stable GitHub release and upgrades an existing shared installation. Use `--clients codex claude` to select clients or `--help` to see the options.

[Direct Python installation](references/setup.md#install-directly-with-python)

## Updates

On explicit invocation or a scheduled update check, the skill checks GitHub at most once per local calendar day. If a new version is available, it offers **Update now** or **Ask again tomorrow** in the user's language. The four clients share the daily check under the same user account. Approval installs the exact revision shown in the offer. [Upgrade an existing installation or schedule checks](references/setup.md)

## First use

Open the project you want to track. Start a new chat and say **“Track this project with It’s a Plan.”** Include the project's URL and the skill verifies the site and project through MCP. If you provide only the site, it asks for the project name, key, or URL.

## What gets tracked

| Request | Result |
| --- | --- |
| “Show three designs” or “I like the second one” | Stays in chat. No tracker requests, issues or files. |
| “Implement the second design” | Capture the original UI before editing and keep the approved design with the same outcome. |
| “Tighten the spacing” | Part of the same work, with no separate update. |
| “The rollout is blocked pending approval” | An immediate background update with the blocker and next step. |
| Verified UI change | Capture the same view again. Upload the original, any approved design, and the result to one issue in the background. |
| Verified backend change | An immediate summary with the verified result. No screenshots. |

The assistant captures only the relevant, shareable UI. Local pages can be captured directly with Chromium. Signed-in and mobile screens use the client's browser or device tools. The first capture stays private until the change is verified. The worker sends compact JPEGs and removes confirmed copies. [Automatic UI evidence](references/delivery.md#automatic-ui-evidence)

For signed-in views, the capture command returns a private `afterPath` for that change. The assistant saves the verified screenshot there. Completion picks it up automatically and uploads both views to the same issue. The receipt distinguishes local `queuedImages` from `confirmedImages`. Missing captures appear in `missingEvidence` on startup and in local status until resolved. Use `--no-ui` for work with no visible effect.

Routine changes merge into one draft per outcome. New changes keep the hourly deadline. A reopened project dispatches pending work on the first skill use. With nothing to send, the worker exits. [Worker access](references/setup.md#worker-access) and [queue commands](references/delivery.md#scheduling-and-recovery).

Click a confirmed issue identifier to open it. The `AI` label identifies issues and subtasks created by this skill.

## Browse in chat

Open the issue menu and choose **Pending issues**, **In progress**, or **By priority**. Select an issue in the chat list to see its title and scope. Choose **Do this** or type the same instruction to start or resume it. **Back to list** lets you choose another issue. In clients without buttons, type the item number or issue identifier. [Browse issues in chat](references/project-queries.md)

[Client-specific MCP setup and authentication](references/setup.md) · [Skill instructions](SKILL.md) · [Evidence, measurements, and blockers](references/delivery.md)
