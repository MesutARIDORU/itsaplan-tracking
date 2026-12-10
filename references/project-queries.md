# Browse project issues from chat

## Open the list menu

Use the bound project's current `get_project` result whenever the user selects a list. Match each status type below to the project's column IDs using `columns[].stateType`. More than one column can have the same status type. Localize menu labels and prompts to the user's language.

| Option | Included status types | Group by |
| --- | --- | --- |
| Pending issues | `backlog`, `unstarted` | Status (`status`) |
| In progress | `started` | Status (`status`) |
| By priority | `backlog`, `unstarted`, `started` | Priority (`priority`) |

Call `list_issues` for each matching column. Use the verified full project reference as `projectKey` and the column ID as `columnId`. Pass `sort="priority"`, `dir="asc"`, and `limit=500`. Exclude archived issues. If the user picks a priority, pass the matching `priority` filter. Use empty `priority` values in the returned issues for unassigned priority.

Deduplicate by issue ID. Group the priority view in this order: **Urgent** (`urgent`), **High** (`high`), **Medium** (`medium`), **Low** (`low`), and **Unassigned** (empty). Show the total for the selected list and include each visible issue's clickable identifier, title, status, and priority in chat. Say when there are no results. If a column reaches the query limit, report the count as a lower bound. If a query fails, identify the column that could not be read.

## Select an issue

After showing the results, use the client's selection tool to ask **“Which issue would you like to work on?”** Each option shows the real `identifier · title`. Identifiers distinguish similar titles. Associate each choice with the verified site, project ID, and numeric issue ID returned by MCP. In a text-only client, the numbered choice refers to the issue on the current page.

Show at most ten issues per page. Use fewer if the client has a smaller option limit. Reserve a spot for **Next** when another page is available. **Back to lists** returns to the three list options. Continue from the same sorted results on the next page. A new selection or refresh clears the previous issue choice and opens the first page with current MCP results. For an empty list, offer the other two lists and **Close menu**.

## Start the selected issue

1. When the user selects an issue, call `get_issue` with its numeric ID. Verify the returned `projectId` and `identifier` against the selection. Show a brief preview with the number, title, board status, and expected outcome. Include the issue identifier in the action prompt.
2. **Do this** or its localized equivalent authorizes work on the issue in that prompt. **Back to list** reopens the same page. **Close menu** closes the picker. Returning or closing clears the selection. If there is no current issue and the user says “do this,” present the issue choices. If they give the identifier with the instruction, resolve that issue directly.
3. Verify the issue and project identities through MCP again when starting. For an open issue, use `get_project.columns` to map its status. From `backlog` or `unstarted`, send only the selected `issueId` and the appropriate `started` column's `columnId` to `update_issue`. If it is already `started`, read the latest progress and resume. If it was closed, archived, moved, or became inaccessible, report the current state and refresh the list.
4. Show the chosen issue in the opening summary and take the first actionable step in the same chat. Follow the tracking workflow in [SKILL.md](../SKILL.md) through verification and closure. Reuse the current issue and work if the same action response is delivered again.

## Open a board view on request

1. Call `list_views` with the verified project reference. Match the view by name, filters, and grouping. Skip views where an extra filter or hidden group narrows the requested results. Different teams may use the same project key.
2. If a suitable view exists, share its direct link. If it is missing, use `create_view` once in that project. Put the requested status types in a single `statusType` condition's `values` array. Give each subtask one separate table row. This example creates the priority view.

   ```json
   {
     "name": "Open issues by priority",
     "isPrivate": false,
     "filters": {
       "conditions": [
         {"id": "work-state", "field": "statusType", "op": "is", "values": ["backlog", "unstarted", "started"]}
       ]
     },
     "display": {
       "layout": "table", "group": "priority", "sort": {"field": "priority", "dir": "asc"},
       "showEmptyGroups": false, "showSubtasks": false, "separateSubtasks": true
     }
   }
   ```

3. For the other two views, use the matching name, status types, and `group` from the table. Preserve existing views. After an ambiguous creation result, call `list_views` before retrying. Reuse saved views in future chats.
4. Use the saved view's real ID in its link. The URL format is `{site}/{teamRef}/{key}/view/{id}`. Preserve the site's deployment subpath and encode the team and key as separate path segments. The link uses the project's existing access permissions.
5. If opening or creating the view fails, mention the failure and show the issues that can be read in chat.
