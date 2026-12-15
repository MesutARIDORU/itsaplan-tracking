# Planning confirmed work

Use the same rules for every confirmed workspace. Work in the user's language. Determine what the user committed to and what would be useful to review later. Infer the structure from the request and its context. The assistant chooses the flags. The worker resolves IDs, checks the project and performs the actual writes in the background.

## Choose the right level

- **Initiative** groups independently deliverable outcomes behind one objective. Use it for an approved phase, milestone, release or rollout. Give it a stable, specific name and a short success condition. A milestone with multiple outcomes uses the initiative's target date. One dated deliverable only needs an issue deadline. Avoid an initiative per task or a new initiative per language.
- **Cycle** represents a confirmed delivery window. Reuse the project's named sprint when the user schedules work into it. To create one, use its agreed name and inclusive start and end dates. A release target or today's date cannot establish a sprint. Respect constraints in the current project's instructions. If timing is undecided, keep the goal and omit the cycle.
- **Issue** represents an independently verifiable result. Use a parent issue for a deliverable with independently owned subtasks. Use a checklist for multiple acceptance conditions that can be verified on one issue. Small adjustments stay in its cumulative summary.
- **Both** apply when a goal spans one or more delivery windows. Keep the initiative stable across sprints. Attach each issue only to its agreed cycle. When a higher-level initiative already exists, a smaller milestone inside it can be a dated parent issue with subtasks.

Read the context before classifying. “Fix the phase selector” calls for a single bug. “Faz 2 kapsamında içe ve dışa aktarmayı tamamlayalım” describes a shared objective. “Release on Friday” can imply a target, while “schedule those exports in the April sprint” selects a cycle. Resolve relative dates against a known local calendar and timezone. Avoid uncertain dates. Keep hypothetical suggestions and prototypes in chat.

## Queue decisions

Use the same stable key for updates to one outcome. Keep the original approved initiative and cycle names across related keys. Examples below use fictional data. Replace all sample values with the current workspace's decisions.

```sh
# A multi-issue milestone, approved before concrete tasks exist
python3 -B scripts/sync.py plan --workspace "WORKSPACE" --key rollout-goal \
  --milestone "Public pilot" --target-date 2027-04-30 \
  --goal "Pilot teams can complete the import and export workflow."

# A concrete outcome in an approved phase and a scheduled sprint
python3 -B scripts/sync.py record --workspace "WORKSPACE" --key export \
  --title "Export selected records" --summary "The pilot will support filtered exports." \
  --phase "Public pilot" --cycle "April delivery" \
  --cycle-start 2027-04-01 --cycle-end 2027-04-14 \
  --due-date 2027-04-12 --priority high \
  --checklist "Acceptance" --criterion "Export matches filters" --criterion "Dates use the selected zone"

# Verified completion of the same issue. Each passed item has been tested.
python3 -B scripts/sync.py record --workspace "WORKSPACE" --key export \
  --title "Export selected records" --state done --summary "Verified filters and time zones in exported files." \
  --checklist "Acceptance" --passed "Export matches filters" --passed "Dates use the selected zone"

# A confirmed dependency. The referenced issue blocks this deliverable.
python3 -B scripts/sync.py record --workspace "WORKSPACE" --key import \
  --title "Import selected records" --state blocked --summary "Waiting for the new mapping contract." \
  --initiative "Public pilot" --blocked-by TEAM-42
```

- Use `plan` only when the decision itself is the deliverable. Otherwise put the planning options on `record` once. No preliminary board lookup or plan-only task is necessary. `--initiative`, `--phase` and `--milestone` refer to one initiative. `--initiative-start` and `--target-date` apply to that objective. `--goal` supplies the creation description or cycle goal. Use a separate plan key for independently approved schedules with different goals.
- Use `--issue` for an existing verified issue or `--parent` for a subtask. `--issue-type` selects a known project type on creation. Use the exact project type name when known, otherwise let the worker choose the default. Set `--priority` to `low`, `medium`, `high` or `urgent` only when supported by the decision. Respect the project's human choices.
- `--blocked-by` points to a prerequisite. `--blocks` points to a dependent issue. `--relates` connects relevant peers. Use only known identifiers from this project. Skip speculative relationships. Use `--state blocked` for an actual blocker, including the impact and next step in the summary.
- Keep checklist titles and criterion text stable. Repeat `--criterion` for agreed items and `--passed` for verified ones. Include only meaningful acceptance conditions. The worker checks items individually, preserves human entries, and holds completion when items remain open in that checklist. Avoid turning every implementation step into an item.
- An issue can also use the normal [UI capture flow](delivery.md#automatic-ui-evidence). A follow-up without planning flags preserves queued decisions. Verified completion dispatches immediately. The detached worker handles matching and writes. Avoid waiting or creating a separate tracking agent.

## Matching and recovery

Use the bound project exclusively. The worker checks the project's own features and permissions, scans initiative pages and includes finished cycles in overlap checks. Exact names ignore case and repeated spaces. It checks for existing links before creating records. Later scheduling decisions can fill missing initiative dates. Human dates, owners, labels and placements stay intact. No plan operation enables features, moves a human assignment, starts a new sprint automatically, or closes a shared initiative or cycle.

`sync.py status --workspace "WORKSPACE" --key KEY` reports the last confirmed `initiativeId`, `cycleId` and issue when available. A queued receipt confirms only local storage. Treat a pending error as undelivered. Investigate the specific conflict once and continue the main work.

| Signal | Action |
| --- | --- |
| `select_initiative` or `select_cycle` | Verify candidates in this project. Supply the right `--initiative-id` or `--cycle-id` on the same key when known. |
| `cycle_dates_required`, `cycle_overlap` or a date conflict | Check existing periods and the approved dates. Reuse a confirmed match. Avoid moving dates to make a window fit. |
| Closed, disabled, denied or conflicting assignment | Preserve existing work. Use an available scope only when its meaning is confirmed. Report a material blocker once. |
| `open_subtasks` or `open_checklist` | Verify the remaining work. Send verified results under the same key, or retry after the project owner resolves the outstanding items. |
| `check_*` | Verify the previous write on the board before retrying. Do not recreate it blindly. |

## Answer planning questions

For a requested review, use the bound site's native tools. Verify the project and record IDs before reading reports. Select the smallest set that answers the question. Keep reporting reads out of routine sync.

| User need | Useful tools and interpretation |
| --- | --- |
| Phase or milestone progress | `get_initiative_report` for completed versus scope, waiting items and workload. Use `get_project_burnup` scoped by initiative for a forecast. Label forecasts as estimates and include the target date only when present. |
| Sprint review | `get_cycle_report` for planned, added, started, completed and moved work. Use `get_cycle_velocity` for comparable finished cycles. |
| Project health | `get_project_stats` for open, overdue and unassigned work. Use `get_project_breakdown` for priority, type or owner and `get_project_throughput` for trends. |
| Where work is blocked | Filter `list_issues` by scope and `blocked`. Verify each dependency's direction and current state in `get_issue`. Show the next actionable dependency first. |
| Shared specifications | Reuse a relevant project document when the user asks for a maintained spec. Use native document links to its initiative or issue. Keep routine summaries out of separate documents and dashboards. |

Show a concise result with the scope, time range, denominator, key risk and next decision. Use actual project links when returned. Respect disabled features, missing estimates and the limits of available history.
