# Updates and changelog

## Version 2.6.3 - December 29, 2026

### Documentation

- Replaced the database diagrams with the supplied SVG and included it in release packages.

## Version 2.6.2 - December 29, 2026

### Documentation

- Replaced the architecture diagram with the supplied SVG and included it in release packages.

## Version 2.6.1 - December 29, 2026

### Repository

- Tracked `jobs\VERSION` so the version badge works when running from the `jobs` folder. The release check requires it to match `VERSION`.

## Version 2.6 - December 29, 2026

### Both pages

- Added a version badge beside the PRD/DEV badge. Deployments must copy `VERSION` with the application files and restart the service.

## Version 2.5.2 - December 29, 2026

### Repository

- Stopped tracking `secret.key`, `config_DEV.json`, and `config_sGIS.json` and added them to `.gitignore`. They remain in earlier Git history. Updating another checkout removes its copies of these files, so back them up first.

## Version 2.5.1 - December 29, 2026

### Documentation

- Replaced the database field table with grouped, linked diagrams mapping Active and Priority page fields to their `brs_jobs` columns.
- Added repository instructions to increment the version and update this changelog with each committed change.

## Version 2.5 - December 29, 2026

### Reliability

- Active-page date inputs restore the previous displayed value if a save fails, and automatic or manual refresh failures are shown in the sync indicator.

### Documentation and packaging

- Reorganized the README into focused architecture, user, database, troubleshooting, testing, release, deployment, and historical setup guides.
- Added PRD and DEV links and screenshots using fictional data; the user guide illustrates navigation, workflow, invoicing filters, notes, priorities, and deadlines.
- Updated the architecture diagram to distinguish PRD and DEV, and documented database requirements, safe schema verification, and troubleshooting steps.
- Simplified release ZIP names to `ActiveJobsTracker-<version>.zip` while retaining the commit and build details in the manifest. Packages include the linked documentation and screenshots.
- Added automated documentation, version, and deployment ZIP integrity checks to CI.

## Updates - December 28, 2026

### Active tracker

- Only checkbox-column headers are vertical. Labels start at the bottom of the header, nearest the checkbox cells, and extend upward.
- **Active** is now the last column, after **File Registry**. **Date Closed** was removed from the displayed table, including rows added during refresh; its database field remains unchanged.
- Updated header labels without renaming database fields:

  | Database field | Display label |
  |---|---|
  | `schedule_chris` | FIELDWORK SCHED |
  | `chris_2nd_visit` | FIELDWORK 2 |
  | `back_to_cad_or_research` | RES/CAD RETURN |
  | `nicholas_review_2` | REVIEW BY NICK 2 |
  | `prelim_to_client` | CLIENT PRELIM |
  | `response_client` | CLIENT RESPONSE |

### Priority page and sorting

- Workflow status badges use the matching Active-page header names, all uppercase, rather than raw database keys. Existing status colors are preserved.
- The invoicing filter was moved from Active to Priority. It starts with all jobs visible and cycles through hiding invoicing-highlighted jobs, showing only invoicing-highlighted jobs, and showing all jobs. The button names the next action: **Hide Invoicing**, **Invoicing ONLY**, then **Show All**. The page heading describes the current filter.
- Invoicing filtering is based on the saved highlighted workflow cell (`highlighted_col = 'invoicing'`), not whether the Invoicing checkbox is checked.
- The Priority counter now shows **Showing X of Y active jobs**, updating the visible count when filtering changes.
- Empty priorities display **N/A** (still stored as NULL). The final Priority-page **Deadline** column is editable and saves immediately, including clearing a date. Both pages share the same date-picker styling and deadline colors: overdue red, today through 14 days amber, and later green. Deadline sorting is chronological with empty dates last. Failed saves restore the previous date and show an error.
- Priority Status sorting uses the displayed label instead of the database key; priority sorting reads the current dropdown value. Active-page sorting was verified to use cell text, numeric priorities, dates, and checkbox values. Notes retain their timestamp-based sorting, and empty values remain last.

### Live-site performance

- Investigated `http://192.168.1.102/jobs.dev/`: the first byte arrived in about **0.31 seconds**, but downloading the **1,244,953-byte** uncompressed HTML response took **17-25 seconds**. The jobs API returned about **55 KB** in **1.30 seconds**, pointing to response transfer as the main bottleneck.
- IIS compression was enabled on the deployed server. A subsequent response included `Content-Encoding: gzip`, downloaded **118,151 bytes** (about **90% smaller**), and completed in **2.13 seconds**. These are observed timings, not guaranteed performance targets.
- Deployment guidance: install IIS Static and Dynamic Content Compression, enable both in the site's **Compression** settings, and ensure dynamic MIME types include `text/*`, `application/json`, and JavaScript. Responses forwarded through ARR may require dynamic compression even for CSS/JavaScript. Verify the live response includes `Content-Encoding: gzip`.
- Browser caching, pagination, and refresh optimizations were discussed as possible follow-ups; they have not been implemented.

### Validation

- All **20 Priority-page regression tests** passed after the changes.
- Browser checks in Edge verified displayed-label sorting, numeric/date/checkbox sorting, and preservation of invoicing filtering. `git diff --check` passed.
- Use **Ctrl+F5** after deployment to reload changed styles and scripts.
