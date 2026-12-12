---
name: itsaplan-tracking
description: Connect a workspace to It’s a Plan, browse issues in chat, and track confirmed deliverables through a background agent. Skip experiments, mockups, and routine edits. Supports Codex, Gemini CLI, Google Antigravity, and Claude Code in the user's language.
---

# Project tracking with It’s a Plan

Find the helpers in the `scripts/` directory next to this file. Pass the user's workspace path when a helper takes one. See the [setup guide](references/setup.md) for installation, client-specific MCP configuration, and sign-in. Use the user's language for chat messages, menus, and newly written issues and comments.

## Decide locally before any work for the tracker

Respect a tracking pause until the user explicitly resumes it. A request to edit this skill does not resume a paused project. If tracking is paused mid-task, cancel outstanding tracking work and suppress all further handoffs. Read any older generated “for every development task” reminder as a request to apply this decision first.

- **Exploring** — Questions, diagnosis, experiments, draft UI, prototypes, option comparisons, screenshots for chat and design iterations stay in chat. A preference such as “option 2 looks good” alone is not a delivery decision. Stop here. No tracker agent, signature, GitHub check, MCP/HTTP calls, files, uploads or issue changes. Apply this even inside an open issue.
- **Confirmed work** — A direct request to implement or fix a concrete outcome, explicit approval to ship a chosen design, or **Do this** on a selected issue qualifies. No extra confirmation is needed. Use the background workflow below only for an already bound, enabled project. Fold minor edits, implementation steps and repeated instructions into the same outcome. Skip incidental work that has no independent acceptance result. When uncertain, keep working locally and wait for a concrete decision before tracking.
- **Direct tracker request** — When the user asks to connect, browse, inspect, update the skill or explicitly record something, perform just that operation. Route issue creation and writes through the same background worker, including explicit requests to log a prototype. Never make unrelated work depend on the response. A requested tracker result may require a response from the service. Keep unrelated development independent. Reading or selecting an issue never starts work on its own.

## Background tracking during development

1. Start the main work immediately. Delegate all automatic tracking, including project checks, search, creation, updates, uploads and daily checks, to **one asynchronous sub-agent** per bound project and chat. The main agent never makes those network calls or waits for tracking before starting, showing a preview, testing, delivering or replying. Never poll, join, sleep or wait for an issue ID. Keep the chat opening and menu below for explicit skill invocations only.
2. In Codex use `spawn_agent` with `fork_turns="none"` and a dedicated task name. On later milestones use `followup_task` for the same agent, including after it goes idle. Elsewhere use the client's native background sub-agent. Send only the workspace path, absolute skill directory, language, approved outcome, optional issue ID and the latest material change or verified result. No transcript, credentials, screenshots or raw logs. For an explicitly authorized attachment, pass only the approved local file path. Use this instruction:

   > You are the sole tracking worker. Read references/delivery.md in the supplied skill directory. Follow the workspace pause and permission rules. Use only the verified project MCP. Never spawn another agent, edit product files, implement the task or message the user. Merge duplicate events. Return one short result with confirmed issue link and state, or the unsynced reason. Stop after handling available work.

3. Dispatch once on commitment and once on verified delivery. Include a real blocker, pause, resumption or accepted scope change only when it alters what the team needs to do. Batch related decisions into the next handoff. For a small finished fix send only the delivery handoff. If the host cannot continue after the turn, report only what actually completed.
4. If background delegation is restricted, unavailable, or lacks MCP access, skip automatic sync. Never fall back to synchronous tracking, start a polling loop or create a queue file. Keep only the latest unsynced outcome in chat context. Mention a missed or unconfirmed sync once, briefly, when relevant. Reconcile on the next eligible handoff. Never claim a task was created, uploaded or closed without confirmation.

## Chat opening

On an explicit invocation, show the **Bakelor It’s a Plan** signature once, on its own line at the start of each invocation. Leave a blank line before the message or show it immediately before the first selection buttons.

In Codex Desktop, run this helper from the skill directory with the current chat’s visualization directory:

```sh
python3 scripts/chat_header.py "CHAT_VISUALIZATION_DIRECTORY"
```

Use the returned `visualize…` line verbatim, outside a code fence. Reuse it in that chat and regenerate it after a skill update.

In other clients, use the inline signature when supported or the plain name **Bakelor It’s a Plan**. Share the logo file from `assets/` if requested.

## Daily update check

On explicit invocation or a scheduled check, run `python3 scripts/update.py check` from the installed copy. During automatic tracking only the worker may run this once after handling a confirmed issue. Skip it if the worker has no time left. The helper checks GitHub at most once per local calendar day. Codex, Gemini, Antigravity, Claude, and scheduled checks under the same user account share the same state file.

- When the result is `status: update_available`, show the returned GitHub link and offer **Update now** and **Ask again tomorrow**, localized to the user's language. Use the client's native selection buttons when available. Keep the update offer separate from the issue menu. If another question is already open, deliver the offer as a short text message. Continue the current work while waiting for the update decision.
- After the user explicitly approves that offer, run `python3 scripts/update.py apply FULL_REVISION` with its exact `revision`. For **Ask again tomorrow**, run `defer FULL_REVISION`. If the user leaves the offer unanswered, the next local day's check can show a new offer. Ask at most once on any given day. A scheduled check can present the offer and then wait for approval.
- An `updated` result confirms installation. Read the installed skill again on the next invocation. Tell the user about any separate copies listed in `skipped`. Continue normal work when the installation is current, the daily check has already run, or the check encounters a temporary connection issue.

## Connect a workspace

1. Read the saved binding with `project.py status --workspace WORKSPACE`. If `confirmed: true`, use that binding. When a binding originated on another machine or its destination changed externally, show the saved site and project and confirm them once. Use a destination already supplied by the user. In an unbound workspace, leave ordinary development requests unbound unless the user asks to connect the project.
2. For a new connection, ask **“Which It’s a Plan website do you use? You can also send the project URL directly.”** If the user provides only the site, ask **“Which project should this workspace use? You can send its name, key, or URL.”** Ask in the user's language and reuse information already provided.
3. **A direct project URL is enough.** It can arrive with either answer. Use `project.py link --project-url PROJECT_URL` to extract the site, team, and project key. Pass `--site SITE_URL` if the site was already selected. Resolve any conflict between the two addresses. For custom URL formats, use the canonical project URL returned by the server. A folder name or a site used by a different project provides insufficient evidence for choosing a destination.
4. Find the MCP connection for the selected site in the active client. Set it up with `connect.py` if needed. Call the selected server's tools using the alias returned by the client. Use `list_projects` to find the accessible project. If a name or key matches multiple projects, let the user choose using the team and project names. Given a direct URL, match both `teamRef` and `key`. Call `get_project` with the full `ref` from the list and verify the returned project ID and access. Investigate access or the connection if no project appears.
5. Save the verified site, endpoint, and project fields with `project.py bind`. Include the direct project URL when it was provided. The helper creates `.itsaplan/project.json` and project instructions usable by all four clients. When the user explicitly changes projects, verify the new destination and pass `--replace`. Keep any open issue attached to its original project.

## Active issue in chat

For an explicit issue request, show the verified summary once per issue. During automatic tracking, include the confirmed issue link in a normal progress update or final reply only if it is already available. Never delay work or send a separate opening message to wait for the tracker.

Show the clickable issue `identifier` with its `title`. If this is the opening message, place the summary directly below the signature. Localize the labels and use standard Markdown. Include only fields with values.

```markdown
**[{issue identifier}]({issue URL}) · {issue title}**

- Status · {board column}
- Due · {calendar date}
- {relationship} · [{related issue identifier}]({related issue URL}) · {title}
```

- Link every issue identifier shown in chat directly to the issue. The usual format is `{site}/{teamRef}/issue/{identifier}`. Trim the site's trailing slash and preserve any deployment subpath. Use the current `teamRef` returned by MCP for the issue's project. Encode the team and issue identifier as separate path segments. Build this URL if the MCP result omits it. It uses the user's existing session and project permissions.
- Match `columnId` against `get_project.columns` for the column name. Preserve the calendar date of `dueDate` when formatting it. Show high or urgent priority when present.
- Use `parent` and `subtasks` for the issue hierarchy and `links` for other relationships. For `blocks` links, `inward` means the other issue is blocking this one. `outward` means this issue is blocking the other one. Show open blockers and the parent first. When there are several links, include the number of remaining links. Exclude closed or archived dependencies from the active blocker summary.
- If MCP is unavailable, state under the heading which issue details could not be verified. Once access returns, read the current issue and show the verified summary.

## Browse and select issues in chat

- On an explicit menu request or a standalone skill invocation, offer **Pending issues**, **In progress**, and **By priority**, localized to the user's language. Use native selection buttons, including `request_user_input_async` in Codex when available. Selection is optional. Keep one prompt open at a time. After the menu closes, wait for the user to reopen it.
- When the user chooses or names a list, fetch its current issues through the official MCP connection. Offer the real issues on that page as **issue identifier · title** buttons. For an empty list, offer the other two lists and **Close menu**. In text-only clients, present numbered choices.
- When the user chooses an issue, read it with `get_issue`, summarize the scope in chat, and offer **Do this**, **Back to list**, and **Close menu**. Listing and previewing are read-only. **Do this** starts the issue shown in the prompt. Follow a direct instruction when the user gives the issue identifier and tells you to work on it.
- On **Do this**, start the selected work and dispatch the verified selection to the background worker. Open a board view when the user asks. [Issue selection, pagination, and start actions](references/project-queries.md)
