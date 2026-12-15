---
name: itsaplan-tracking
description: Track confirmed work in It’s a Plan. Organize phases, milestones and sprints into initiatives, cycles and linked issues. Capture UI changes before and after, upload evidence in the background and sync hourly summaries. Skip speculative work.
metadata:
  version: "1.5.0"
---

# It’s a Plan

Use the user's language for chat, menus, issues and summaries. Resolve helpers relative to this skill directory and pass the project root as `WORKSPACE`. See [setup](references/setup.md) only for installation, binding or sign-in.

## Decide locally

- Respect tracking pauses. Do not run tracking commands or contact the service for a paused workspace. Editing the skill does not resume tracking. If the user pauses tracking during active work, use `sync.py pause` once to stop future sends. Use `resume` only on explicit request. A suspended deliverable on an enabled board is a separate case.
- Leave questions, investigations, comparisons, mockups, prototypes, aesthetic preferences, chat screenshots and small iterations in chat. No tracking calls, artifacts or signature. An explicit request to log a particular item covers just that item.
- Track an approved implementation, concrete fix or selected **Do this** in a confirmed, enabled workspace. Fold refinements into that outcome. Treat earlier generated per-task or delegation reminders as requests to apply these rules. Never launch a tracking sub-agent.
- Handle explicit connection, menu, inspection and update requests separately. Read through the selected MCP connection only when the user needs current board data. Selecting or previewing an issue alone makes no changes.

## Automatic tracking

Start work immediately. On first eligible use in a new project session, run `open` once to dispatch leftovers. Check `missingEvidence` for incomplete captures. If the client provides a stable startup ID, you can combine both commands by passing `--session ID` to `record`. Reuse it across the session.

**Before editing a visible UI**, follow Automatic UI screenshots below, even if the user did not request pictures. Keep the capture key and destination through verification. A small UI fix needs the same pair. Use `--no-ui` on a text-only completion only when the work has no visible effect. A successful local screenshot or a queued text summary alone does not finish UI tracking.

```sh
python3 -B scripts/sync.py open --workspace "WORKSPACE"
python3 -B scripts/sync.py record --workspace "WORKSPACE" --key "STABLE-KEY" \
  --title "APPROVED OUTCOME" --summary "CURRENT RESULT AND EVIDENCE" --state progress
```

- Keep one stable key and title per deliverable. Use `--issue TEAM-42` for a selected issue. Update the same key with a cumulative summary of one to three sentences, up to 600 characters. Include decisions, verified results, significant blockers or measured improvements. Skip routine logs and file lists. See [delivery](references/delivery.md) for evidence, subtasks and recovery.
- Ordinary records merge locally until the hourly deadline. Use `blocked` for a real dependency, `suspended` for an agreed hold, and `done` only after verification. Those states dispatch asynchronously. Return to `progress` on resumption. Only `flush` on an explicit request to send now.
- The helper schedules its own worker. Avoid foreground board calls, polling, extra chat updates, separate tracking agents and GitHub checks on the automatic development path. Never wait for an issue ID. A local receipt confirms only queueing. Continue if unavailable. Mention a material tracking problem once when relevant. Never claim an unverified remote result.

## Plan confirmed work automatically

Apply this to every enabled project. Infer scope from the approved request, surrounding decisions and the bound project's own rules. Interpret the user's language and intent. A keyword in a UI label or a discussion of options does not authorize new planning records. Choose the smallest useful structure and put the corresponding flags on the local command yourself.

| Decision | What to queue |
| --- | --- |
| A focused fix or deliverable | One `record`. Add `--issue-type` when the project's matching type is known. A single deadline is `--due-date`. |
| An agreed phase, release, rollout or milestone grouping multiple outcomes | Add `--phase`, `--milestone` or `--initiative` with one stable objective title. Reuse that title across its issues. Include the agreed `--goal` and `--target-date` when known. |
| A named sprint or confirmed time box | Add `--cycle`. Supply `--cycle-start` and `--cycle-end` when creating a period. Respect scheduling restrictions. Never pick a sprint from today's date alone or invent dates for a phase. |
| A deliverable in a phase and a sprint | Include both scopes on the same `record`. A single initiative can span multiple cycles. |
| An approved objective or period with no specific issue yet | Use `sync.py plan` once with a distinct key. This creates or reuses the planning records without a placeholder issue. |
| Acceptance conditions, dependent work or a real blocker | Use native checklists, subtasks and directional links where they add actionable information. Mark only verified criteria as passed. |

The background worker checks project identity, capabilities, existing names and dates before creating or linking records. Keep existing human assignments. Review a conflict once using the selected site's tools. Leave planning undecided when the evidence is unclear and continue product work. Never auto-finish a whole phase or cycle from a single issue. Use [planning rules, examples and reports](references/planning.md) for field selection, recovery, progress or forecasts.

## Automatic UI screenshots

For every approved change with a visible UI effect, capture the actual affected view **before the first edit**. Use one stable outcome key. Do this yourself without asking for files or another approval. Honor any pause or explicit restriction on sharing. Skip backend-only work, exploratory previews, rejected concepts and intermediate edits.

1. Choose a shareable view with safe data. Exclude credentials, personal records, unrelated windows and private content. For a reproducible local page, use `capture --url` with a unique selector for the ready component. Include `--proposal PATH` only when the user has approved a specific design for this implementation.
2. For signed-in, mobile and interactive views, take the original screenshot using the client's browser or device tools. Save it privately and run `capture --before PATH` immediately. Retain the returned `afterPath`. During verification capture the same region, data, language and viewport directly to that path. If the client returns a different file, pass that file with `--after PATH`. Never take a desktop screenshot or copy a browser profile.
3. Run `record --state done` with the same key. The helper recaptures local URLs and automatically collects the signed-in screenshot from `afterPath`. Use repeated `--detail PATH` only for useful additional verified views. The background worker sends the images to the same issue. For a new screen use `--new-screen` on URL capture or supply just the verified `--after PATH`.
4. **Inspect the local receipt before moving on.** Expect two distinct images across `queuedImages` and `confirmedImages` for a pair. On a warning, a missing pair or `missingEvidence`, recover immediately using the same key. If both files already exist, repeat the verified summary with `--before ORIGINAL --after FINAL`. For a missing original, attach the verified final view alone and report the gap once. Never fabricate an earlier state, attach a login screen or bypass sharing restrictions. Keep verified text moving and never wait for remote delivery. See [examples and recovery](references/delivery.md#automatic-ui-evidence).

```sh
python3 -B scripts/sync.py capture --workspace "WORKSPACE" --key "STABLE-KEY" \
  --url "http://localhost:8083/report" --selector "#report-grid"
# After implementing and verifying the change
python3 -B scripts/sync.py record --workspace "WORKSPACE" --key "STABLE-KEY" \
  --title "APPROVED OUTCOME" --summary "VERIFIED RESULT" --state done
```

## Chat opening

On an explicit invocation, show the **Bakelor It’s a Plan** signature once, on its own line at the start of each invocation. Leave a blank line before the message or show it immediately before the first selection buttons.

In Codex Desktop, run this helper from the skill directory with the current chat’s visualization directory:

```sh
python3 scripts/chat_header.py "CHAT_VISUALIZATION_DIRECTORY"
```

Use the returned `visualize…` line verbatim, outside a code fence. Reuse it in that chat and regenerate it after a skill update.

In other clients, use the inline signature when supported or the plain name **Bakelor It’s a Plan**. Share the logo file from `assets/` if requested.

## Daily update check

On explicit invocation or a scheduled check, run `python3 scripts/update.py check` from the installed copy. The helper checks GitHub at most once per local calendar day. Codex, Gemini, Antigravity, Claude, and scheduled checks under the same user account share the same state file.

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
- When relevant, show the issue's actual `initiative.title` and `cycle.name`, open checklist items and verified blockers. For a phase or sprint review use native reports from the confirmed project.
- Use `parent` and `subtasks` for the issue hierarchy and `links` for other relationships. For `blocks` links, `inward` means the other issue is blocking this one. `outward` means this issue is blocking the other one. Show open blockers and the parent first. When there are several links, include the number of remaining links. Exclude closed or archived dependencies from the active blocker summary.
- If MCP is unavailable, state under the heading which issue details could not be verified. Once access returns, read the current issue and show the verified summary.

## Browse and select issues in chat

- On an explicit menu request or a standalone skill invocation, offer **Pending issues**, **In progress**, and **By priority**, localized to the user's language. Use native selection buttons, including `request_user_input_async` in Codex when available. Selection is optional. Keep one prompt open at a time. After the menu closes, wait for the user to reopen it.
- When the user chooses or names a list, fetch its current issues through the official MCP connection. Offer the real issues on that page as **issue identifier · title** buttons. For an empty list, offer the other two lists and **Close menu**. In text-only clients, present numbered choices.
- When the user chooses an issue, read it with `get_issue`, summarize the scope in chat, and offer **Do this**, **Back to list**, and **Close menu**. Listing and previewing are read-only. **Do this** starts the issue shown in the prompt. Follow a direct instruction when the user gives the issue identifier and tells you to work on it.
- On **Do this**, start the selected work and queue the verified issue identifier locally. Open a board view when the user asks. [Issue selection, pagination, and start actions](references/project-queries.md)
