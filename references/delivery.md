# Delivering a summary

Use the installed helper from the skill directory. Use `py -3` on Windows if needed.

```sh
python3 -B scripts/sync.py record --workspace "WORKSPACE" --key "report-export" \
  --issue "TEAM-42" --title "Export the monthly report" \
  --state done --no-ui --summary "Verified that the export API rejects invalid date ranges."
```

## What to save

- Use the issue identifier as the stable key when one is known from the start. Otherwise use a short stable outcome name. Keep that key across edits. Reuse the same approved title. Omit `--issue` to match a unique exact title or create a new issue. Use `--parent TEAM-42` on a separate key only for an independently approved subtask.
- Each summary replaces the pending draft. Keep any still-relevant decision and its reason, material problem and resolution, verified result or measured before/after change with units. Include the impact and next step for a blocker or suspension. Do not include chat history, @mentions, secrets, personal data, logs, paths, repeated requests or intermediate work. Use `insanlik-oldu-mu` for Turkish technical writing if installed, without its signature.
- Capture automatically for confirmed UI implementations only. Keep unrelated chat screenshots, experiments and backend-only changes out of the image queue.
- The worker validates the saved site, endpoint and project before writes. It reuses real column IDs and adds the project’s `AI` label only to issues or subtasks it creates. A new issue can go straight to the verified final state. Existing descriptions and labels stay intact. Apply [automatic planning](planning.md) to approved objectives and confirmed schedules.

## Automatic UI evidence

Choose one shareable region that shows the change clearly. Use a stable selector that identifies the fully rendered component. Before the first edit, stage the baseline with the same key that will identify the outcome. The local browser starts with a fresh profile and renders a loopback page using the saved viewport. It permits same-origin GET and HEAD requests. Avoid tokens or private data in paths and selectors. URLs containing credentials, queries or fragments are rejected.

```sh
python3 -B scripts/sync.py capture --workspace "WORKSPACE" --key report-export \
  --url http://localhost:8083/report --selector "#report-grid" --width 1440 --height 900
# After verifying the result, with the local app still running
python3 -B scripts/sync.py record --workspace "WORKSPACE" --key report-export \
  --title "Export the monthly report" --state done --summary "Verified the updated export controls."
```

For a signed-in view, transient menu or mobile device, take the real screenshots with the client's tools. Match the language, camera, selected records and viewport. Crop or mask private details before staging. Keep temporary files outside the checkout. Include the approved design with `--proposal` if one exists.

```sh
python3 -B scripts/sync.py capture --workspace "WORKSPACE" --key report-export \
  --before "ORIGINAL.png" --proposal "APPROVED.png"
# Save the verified screenshot to the private afterPath returned above.
python3 -B scripts/sync.py record --workspace "WORKSPACE" --key report-export \
  --title "Export the monthly report" --state done --summary "Verified the updated export controls."
python3 -B scripts/sync.py status --workspace "WORKSPACE" --key report-export
```

- The first baseline survives restarts, repeated captures and hourly updates. Staging creates no issue. On completion, the helper captures the final view before returning, then queues the set atomically. For a new screen add `--new-screen` to the URL command or pass only `--after` to the completion record.
- A `capture_failed` receipt means the baseline was unavailable. Use the client tools before editing. If the final view is missing or identical to the original (`unchanged_view`), the helper returns a warning, keeps the baseline local and queues the verified text. Retry the same completion with `--after PATH`. Use `capture --workspace WORKSPACE --key KEY --discard` to remove a canceled or unsafe local draft. This leaves queued and delivered work intact.
- Each client capture has its own `afterPath`. Repeating the capture with the same key recovers that path. If the browser or device saved the result elsewhere, add `--after FINAL.png` to the completion command. The helper removes its private destination after queueing or discarding and leaves other files untouched.
- Files can be PNG or JPEG up to 8 MiB each. The worker converts to JPEG at quality 70, trying 65 then 60 for larger images. It sends `before`, optional `proposal`, `after` and any extra views in order, skips identical evidence, and removes confirmed copies from the queue. Repeat `--detail PATH` only for distinct, verified states such as a mobile layout or export preview.
- Inspect the receipt each time. `queuedImages` counts images waiting for this outcome. `confirmedImages` counts images the worker has confirmed on that issue. A warning such as `capture_not_started` or `after_required` needs attention even if the text was delivered. Check `missingEvidence` on startup or with `status`. Use `--no-ui` for completed work with no visible effect.
- To repair a confirmed delivery, reuse its exact key, issue, title and verified summary with `--state done --before ORIGINAL.png --after FINAL.png`. If only the final view exists, attach it alone and disclose the missing baseline. Avoid recreating historical views. When the pair is already attached, use just `--detail PATH` to add a relevant view. The worker skips previously confirmed images.

## Scheduling and recovery

Run `python3 -B scripts/sync.py COMMAND --workspace "WORKSPACE"`. The npm entry point also supports `itsaplan-tracking sync COMMAND`.

| Command | Effect |
| --- | --- |
| `open` | First use of an enabled project session. Dispatch leftovers, surface missing captures and refresh unedited tracking hints in existing instruction files. Use the same `--session ID` for repeated notifications from one startup. |
| `capture` | Stage a UI baseline locally. Use `status --key KEY` to check staged images without exposing the URL or image data. |
| `record` | Save the latest outcome. Ordinary edits keep the original deadline. A real blocker, suspension or verified completion schedules immediate delivery. With `--session ID` it also handles startup once per session. |
| `plan` | Save an approved initiative or cycle without creating an issue. It shares the normal hourly and startup delivery rules. |
| `status` | Read pending keys, issue identifiers, states, image counts, next attempt times in Unix seconds and error codes locally. Add `--key KEY` to check a specific delivery, including its confirmed issue identifier. |
| `flush` | Request an immediate asynchronous attempt. |
| `pause` / `resume` | Stop future sends while retaining local drafts, or re-enable and send them with the user’s approval. |

A single worker runs while there is scheduled work. Empty queues make no requests. One workspace’s queue cannot follow a changed project binding. Queues live under `~/.local/state/itsaplan-tracking/`, outside the checkout. No chat transcript or credential is saved in them. After delivery only compact reconciliation metadata remains.

For several unlinked outcomes, the worker shares one compact project title list within the batch. It checks a full search page against the project columns before creating or linking an issue. If a column also reaches the server limit, `incomplete_search` keeps that draft local. Supply a verified `--issue` on the same key to resolve it. A unique title match is checked again before any update.

Connection failures retry after 1, 5, 15 and then 60 minutes, up to six retries. After that, or on a missing login, the draft stays local until the next session or explicit flush. For `worker_login_required` or `authorization_required` see [worker access](setup.md#worker-access). For `select_issue` verify the destination, then supply its identifier with the same key. For `check_*` verify the last operation on the board before retrying. Avoid blind duplicate writes. Report only what was confirmed.
