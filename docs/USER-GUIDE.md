# User guide

The tracker shows active jobs and their workflow, priorities, notes, and deadlines. Check the **PRD** or **DEV** badge and database name before making changes; DEV is intended for testing, while PRD contains production data.

The screenshots below use fictional demonstration data, not live job records.

## Open and navigate

- **PRD:** [Active Jobs](http://192.168.1.102/jobs) | [Priority Jobs](http://192.168.1.102/jobs/priority)
- **DEV:** [Active Jobs](http://192.168.1.102/jobs.dev) | [Priority Jobs](http://192.168.1.102/jobs.dev/priority)
- Use **Priority** or **Back to Active Jobs** to switch pages. Click a job number to open the corresponding job on the other page, selected and in view. Click a row or focus a control to highlight that row; this selection is separate from the saved workflow highlight.
- Both pages initially sort by priority, with levels 1–20 first, other existing values next, and unassigned jobs last. Click a column heading to sort, and click it again to reverse the order. Hover over Active column headings for descriptions.

## Active Jobs

![Active Jobs tracker showing sample jobs, deadline filters and workflow cells](images/active.png)

The table scrolls horizontally to reveal the remaining workflow columns.

### Find and view jobs

- Type in the search box to match job number, contact, revision, folder, address, or town. Use the clear button to remove the search.
- **Deadlines Only** shows jobs with a deadline; **Overdue Only** shows jobs with a deadline before today. Click either button again to turn it off. Search and deadline filters can be combined. The counter shows visible and total active jobs.
- **Refresh** loads the latest database changes; the page also checks for updates automatically. If a refresh fails, the sync indicator reports the failure and last successful update; retry with **Refresh**. **Export CSV** downloads the currently visible active rows.

### Update workflow and dates

- Click a workflow checkbox to change its checked state. Click the surrounding cell, not the checkbox, to save a workflow highlight. Click the highlighted cell again to clear it; highlighting another cell moves the highlight. The saved highlight is the job's Status on the Priority page and is separate from whether a checkbox is checked.
- Edit **Start Date** or **Deadline** directly. Changes save when the value changes. A deadline is red when overdue, amber from today through 14 days away, and green when more than 14 days away.
- To remove a job from the active list, uncheck **Active** and confirm. Use **Undo** on the dimmed row to restore it before refreshing or leaving the page.
- Watch for the saving, saved, or error message. If a date save fails, the previous displayed date is restored. A network error can occur after the server saved the change, so refresh and verify the stored value before retrying.

## Priority Jobs

![Priority Jobs table with sample priorities, statuses, notes and deadlines](images/priority.png)

### Invoicing views

The filter button names the **next** action; the heading describes the current view:

| Current view | Button | Next view |
|---|---|---|
| All active jobs | Hide Invoicing | Excludes invoicing-highlighted jobs |
| No invoicing | Invoicing ONLY | Shows only invoicing-highlighted jobs |
| Invoicing only | Show All | Shows all active jobs |

The filter uses the saved **Invoicing cell highlight**, not the Invoicing checkbox. The counter updates to show the number of visible jobs.

![Priority Jobs filtered to invoicing-highlighted sample jobs](images/invoicing.png)

### Priority, deadlines, and notes

- Choose **N/A** or a priority from **1** to **20** in the dropdown. Changes save immediately; 1 is the highest priority. Colors range from red at 1 through orange and yellow to green at 20. Unassigned and other existing values are neutral. Existing priorities are not renumbered.
- Edit or clear the last-column **Deadline**. It uses the same colors as Active Jobs and saves immediately. If saving fails, the previous date is restored and an error is shown.
- Select **Notes** for a job, enter text under **New note**, and select **Save**. The new note appears above previous read-only notes with a timestamp in the application server's local time zone. Select **Close** when finished. Notes are shared by users of that database.
- The Notes button indicates the age of the newest recognizable timestamp: glowing yellow with a dot for less than 24 hours, yellow for 24 hours to less than 7 days, and orange for 7 days or more. An empty note uses the default style; an unrecognized or future timestamp has a dashed border for unknown age. Hover over the button for its description.
- Click **Notes** in the table heading to sort by newest recognizable timestamp first; click again to reverse. Jobs without a recognizable timestamp remain last. Deadline sorting is chronological with empty dates last; Status sorting uses the visible label.

![Notes dialog with a fictional previous note and a new note ready to save](images/notes.png)

### Save errors and conflicts

Wait for **Saved** before moving on. If an error appears, check the message and connection, then verify the value before retrying. Priority and notes changes can conflict with another user's update; follow the message to reload the page and review the latest value before saving again. Copy any unsaved note text before reloading.
