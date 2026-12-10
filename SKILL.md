---
name: itsaplan-tracking
description: Connect a workspace to It’s a Plan through MCP in Codex, Gemini CLI, Google Antigravity, or Claude Code. Set up a project by name, key, or URL. Track development work, including issues, subtasks, blockers, evidence, and verification. Browse pending and in-progress work or view issues by priority, then select an issue in chat to start or resume it. Supports requests and replies in the user's language, including Turkish.
---

# Project tracking with It’s a Plan

Find the helpers in the `scripts/` directory next to this file. Pass the user's workspace path when a helper takes one. See the [setup guide](references/setup.md) for installation, client-specific MCP configuration, and sign-in. Use the user's language for chat messages, menus, and newly written issues and comments.

## Chat opening

Start the first user-visible message of each invocation with the **Bakelor It’s a Plan** signature on its own line. Leave a blank line before the issue summary, list, or setup question. If the first interaction uses native selection buttons, show the signature immediately before the buttons. One signature per invocation is enough.

In **Codex Desktop**, use Visualize for the signature. It occupies 140 × 24 pixels, follows the chat theme, and lets the user select the name as text. On first use, run the helper below from the directory containing this file. Pass the actual visualization directory allocated to **this chat**.

```sh
python3 scripts/chat_header.py "CHAT_VISUALIZATION_DIRECTORY"
```

Copy the returned `visualize…` line verbatim, on its own line outside a code fence. Leave the next line blank. Reuse the reference if the user asks for the signature again in the same chat. Run the helper again after updating the skill. This applies whether the first message is a progress update or a final answer.

In other clients, show the same borderless vector signature when the interface supports inline media without click or zoom controls. Use plain, unlinked **Bakelor It’s a Plan** text when that rendering is unavailable. If the user requests the logo file, share the SVG or the theme-appropriate transparent 1× or 2× PNG from `assets/`.

## Daily update check

Whenever the skill is invoked, run `python3 scripts/update.py check` from the installed copy. The helper checks GitHub at most once per local calendar day. Codex, Gemini, Antigravity, Claude, and scheduled checks under the same user account share the same state file.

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

When starting tracked work, resuming it in a new chat, or switching to another issue, find or create the issue first. Record the starting status on the board and read its details with `get_issue` or `get_issue_by_number`. Send a separate summary before implementation. If working on a subtask, use that subtask in the heading. Show the summary once per issue in a given chat.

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

- In the opening summary or when the user asks to choose an issue, offer **Pending issues**, **In progress**, and **By priority**, localized to the user's language. Use native selection buttons, including `request_user_input_async` in Codex when available. Selection is optional. Keep one prompt open at a time. After the menu closes, wait for the user to reopen it.
- When the user chooses or names a list, fetch its current issues through the official MCP connection. Offer the real issues on that page as **issue identifier · title** buttons. For an empty list, offer the other two lists and **Close menu**. In text-only clients, present numbered choices.
- When the user chooses an issue, read it with `get_issue`, summarize the scope in chat, and offer **Do this**, **Back to list**, and **Close menu**. Listing and previewing are read-only. **Do this** starts the issue shown in the prompt. Follow a direct instruction when the user gives the issue identifier and tells you to work on it.
- Verify the issue and project identities before starting. Move pending work to the in-progress column or resume work that is already in progress. Complete and verify the requested work, then update the issue. Open a board view when the user asks. [Issue selection, pagination, and start actions](references/project-queries.md)

## For every development task

- Read the [delivery and tracking workflow](references/delivery.md) when you take on the task. Put the issue in progress before implementation. For visual work, attach the existing screen and proposed design before implementation, then attach the verified screen at delivery. Capture a baseline early for measurable improvements. Record blockers, pauses, and resumption when they occur.
- In a new chat, read the workspace binding. Compare the active connection's `get_project` result with its saved `projectId`. If the old reference fails, use `list_projects` on the same installation to find the same ID and save its current reference. Wait for the site and project IDs to match before writing.
- Use `search_issues` at the start with the title and distinctive terms. When the user provides an identifier, call `get_issue_by_number` directly and check the project ID. Reuse the issue that covers the same work. A similar title on a completed issue is insufficient if it covered a different deliverable.
- If a new issue is needed, title it for the intended outcome. Describe the scope and how to verify completion. For a bug, describe observed and expected behavior. Use actual board column and issue type IDs. Move the issue to the in-progress column when work starts. Put independent deliverables in subtasks. Use the project's checklist or description if subtasks are disabled.
  - When creating an issue or subtask, find the `AI` label in `get_project.labels`. Match the exact name first and then check case-insensitively. If absent, create it in the same project with `create_label`. After a conflict or a lost response, reread the project and use the confirmed label. If its ID remains unverified, wait before creating an issue and report the reason.
  - Add the label ID to `create_issue.labelIds` alongside any other selected labels, without duplicates. Pass `parentId` for subtasks. A subtask created by the skill gets its own `AI` label even if a person created the parent.
- Update existing issues and subtasks without adding the `AI` label. Omit `labelIds` from `update_issue` when changing status, description, or progress. Supplying that field replaces the entire label list.
- For Turkish titles, descriptions, and comments, apply the technical writing guidance from **İnsanlık öldü mü?** when installed. Preserve the delivery guide's brief note format and measured facts.
- Preserve other people's notes, labels, and assignments. Assign a cycle only when the user explicitly schedules the work for that period. After a lost connection or ambiguous response to a write, reread the issue, subtasks, comments, or attachments before retrying.
- Record the outcome, verification, and any remaining work. Include the actual PR link when available. Move the relevant issues to the completed column after verifying the outcome and subtasks. Include the clickable issue identifier in the final reply.
- If MCP is unavailable, say which step failed. Continue independent local work and note unsynced updates in the handoff summary. When access returns, check the existing records first, then sync missing updates. Report successful creation, upload, or closure only after MCP confirms it.
