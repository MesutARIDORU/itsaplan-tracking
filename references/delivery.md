# Delivering a summary

Use the installed helper from the skill directory. Use `py -3` on Windows if needed.

```sh
python3 -B scripts/sync.py record --workspace "WORKSPACE" --key "report-export" \
  --issue "TEAM-42" --title "Export the monthly report" \
  --state done --summary "The PDF now includes the selected date range. Verified with a two-page report."
```

## What to save

- Use the issue identifier as the stable key when one is known from the start. Otherwise use a short stable outcome name. Keep that key across edits. Reuse the same approved title. Omit `--issue` to match a unique exact title or create a new issue. Use `--parent TEAM-42` on a separate key only for an independently approved subtask.
- Each summary replaces the pending draft. Keep any still-relevant decision and its reason, material problem and resolution, verified result or measured before/after change with units. Include the impact and next step for a blocker or suspension. Do not include chat history, @mentions, secrets, personal data, logs, paths, repeated requests or intermediate work. Use `insanlik-oldu-mu` for Turkish technical writing if installed, without its signature.
- A screenshot for chat stays in chat. Include only shareable, relevant evidence approved for this issue. Use `--before PATH` for the original view and `--after PATH` for the final view. Check privacy and legibility first. PNG and JPEG files up to 8 MiB each are copied into the private queue. The worker compresses them to JPEG at 70% quality, reducing to 65% or 60% for large images. It checks existing evidence before upload and removes queued copies after confirmation. Originals stay untouched.
- The worker validates the saved site, endpoint and project before writes. It reuses real column IDs and adds the project’s `AI` label only to issues or subtasks it creates. A new issue can go straight to the verified final state. Existing descriptions and labels stay intact. Use the normal explicit board workflow for requested scheduling. Never choose a cycle automatically.

## Scheduling and recovery

Run `python3 -B scripts/sync.py COMMAND --workspace "WORKSPACE"`. The npm entry point also supports `itsaplan-tracking sync COMMAND`.

| Command | Effect |
| --- | --- |
| `open` | First use of an enabled project session. Dispatch leftovers, then start a fresh hourly window. Use the same `--session ID` for repeated notifications from one startup. |
| `record` | Save the latest outcome. Ordinary edits keep the original deadline. A real blocker, suspension or verified completion schedules immediate delivery. With `--session ID` it also handles startup once per session. |
| `status` | Read pending keys, issue identifiers, states, image counts, next attempt times in Unix seconds and error codes locally. Add `--key KEY` to check a specific delivery, including its confirmed issue identifier. |
| `flush` | Request an immediate asynchronous attempt. |
| `pause` / `resume` | Stop future sends while retaining local drafts, or re-enable and send them with the user’s approval. |

A single worker runs while there is scheduled work. Empty queues make no requests. One workspace’s queue cannot follow a changed project binding. Queues live under `~/.local/state/itsaplan-tracking/`, outside the checkout. No chat transcript or credential is saved in them. After delivery only compact reconciliation metadata remains.

Connection failures retry after 1, 5, 15 and then 60 minutes, up to six retries. After that, or on a missing login, the draft stays local until the next session or explicit flush. For `worker_login_required` or `authorization_required` see [worker access](setup.md#worker-access). For `select_issue` verify the destination, then supply its identifier with the same key. For `check_*` verify the last operation on the board before retrying. Avoid blind duplicate writes. Report only what was confirmed.
