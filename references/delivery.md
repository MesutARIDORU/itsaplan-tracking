# Issue tracking, evidence, and delivery

## Starting work

- Match the work the user has started to an existing issue in the verified project. Create an issue if none covers the scope. Move the issue to the in-progress column before maintenance or development. Add an opening comment if it clarifies the scope. Opening an issue from a list to read its scope is a preview.
- When the goal can be measured, such as performance or ease of use, take a baseline before making changes. Record the scenario and environment needed for the later comparison.

## Visual evidence

1. **Existing screen.** Before implementation, open the affected UI in the running version. Attach a real screenshot of the relevant state to the issue. Example filename `NAV-123-before-mobile.jpg`.
2. **Proposed design.** Before implementation, attach a mockup, prototype, or annotated comparison that shows the main change. Say which screen and flow it covers. Give the file a clear name such as `NAV-123-proposal.jpg`. Present the draft for approval if the user requested approval.
3. **Implemented screen.** Run the new build, verify the actual interaction, and attach the result. Use the same viewport width and UI state for comparison where possible. Add a desktop and a mobile image if helpful. Example filename `NAV-123-after-mobile.jpg`.

Remove personal data, secrets, and unrelated areas from every attachment. Prepare a legible JPEG using `evidence.py SOURCE OUTPUT.jpg`. Use 70% quality by default and 65% or 60% for larger images. Pass the actual Base64 file content, `filename`, and `contentType=image/jpeg` to `add_attachment`, then verify the attachment ID. If a screenshot is unavailable, note the missing stage and reason on the issue. Use a relevant test result, measurement, or brief log excerpt for work without a visual change.

## During work

- Comment when a scope change affects the plan, meaningful progress occurs, or a difficult decision is made. In a few sentences, say what happened, what you decided, and what evidence informed the decision. Link to the documents, PR, or issues you actually used. Place the link at the end of the relevant sentence.
- As soon as work is blocked, comment on the issue with the blocker, progress so far, and the next requirement. If another real issue is blocking the work, verify it and use `link_issues`. Use the team's dedicated blocker column if one exists.
- If the user pauses work, record the reason and the condition for resuming immediately. Use the pause column if the board has one. Otherwise, record the pause in a comment. When work resumes or the blocker clears, update the issue and return it to the in-progress column if appropriate.
- If the connection drops, keep the latest unsynced status. When the connection returns, read the issue first and then post the missing update.

## Recording delivery

Summarize the outcome and verification in a few sentences. For measurable improvements, give the **metric, before value, after value, and unit**. State the scenario, environment, and any limitations that affect the measurement. Report measurements taken under different conditions separately. If a baseline is unavailable, report the measured value on its own. Examples include SQL response time for the same data interval, horizontal overflow at the same viewport width, and the number of steps required to complete a flow.

Verify the results and attachments, then add the outcome to the issue. Move the relevant issues to completed once the requested scope is done. Record remaining work and open blockers in the closing comment.

## Turkish issue text

If `insanlik-oldu-mu` is available in the client's skill list or local skill directories, read it and apply its technical writing guidance to Turkish issue titles, descriptions, and comments. Keep the existing dates, figures, terminology, identifiers, states, and source links. Keep that skill's signature and editorial output out of the issue. Follow the existing rules for issue writes and the `AI` label. If the optional skill is unavailable, write clear, natural Turkish with the same factual care.
