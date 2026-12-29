# Database setup and verification

The application uses an existing PostgreSQL `brs_jobs` table. It does not create the database or apply migrations during deployment. These instructions describe the application's expectations and safe checks, not a complete schema or permission-grant script. Coordinate changes with the database administrator (DBA).

## Identify the target first

- Confirm whether the work is for PRD (`/jobs/`) or DEV (`/jobs.dev/`). Check the service's application directory and the page's database name; the PRD/DEV badge is inferred from that name, not independently verified. Do not rely on the badge alone.
- The service reads `config.json` and `secret.key` from the directory containing `WebTableViewer.py`. The configuration selects the database host, port, name, and user; the key must match its encrypted password. These files are not included in the release ZIP. Do not print or share their contents, keys, or passwords.
- Use an approved PostgreSQL client and an authorized account to verify the actual host, database, schema, and application role. Test changes in DEV first. Do not assume the names, service ports, or credentials in historical examples are correct.

## Page fields and database columns

Both pages use one table, `brs_jobs`. Fields are grouped below; select a group to see its page fields and columns.

```mermaid
flowchart LR
    active["Active page"] --> details["Job details"]
    active --> schedule["Priority, dates and status"]
    active --> workflow["Workflow checkboxes"]
    priority["Priority page"] --> details
    priority --> schedule
    details --> jobs[("brs_jobs")]
    schedule --> jobs
    workflow --> jobs
```

- [Job details](#job-details)
- [Priority, dates and status](#priority-dates-and-status)
- Workflow checkboxes: [fieldwork](#fieldwork), [research and CAD](#research-and-cad), [review and client](#review-and-client), [closeout](#closeout)

In the diagrams below, a double arrow means the page can edit the value; a plain line means it is display only.

### Job details

```mermaid
flowchart LR
    a_job["Active: Job No"] --- job_no --- p_job["Priority: job_no"]
    a_folder["Active: Folder Name"] --- folder_name --- p_folder["Priority: folder_name"]
    a_contact["Active: Primary Contact"] --- primary_contact --- p_contact["Priority: primary_contact"]
    a_rev["Active: Rev"] --- rev_no
    a_locus["Active: Locus Addr"] --- locus_addr
    a_town["Active: Town"] --- town
```

### Priority, dates and status

```mermaid
flowchart LR
    a_priority["Active: Priority"] --- priority <--> p_priority["Priority: priority"]
    a_deadline["Active: Deadline"] <--> is_there_a_deadline <--> p_deadline["Priority: Deadline"]
    a_highlight["Active: Cell highlight"] <--> highlighted_col --- p_status["Priority: Status"]
    a_start["Active: Start Date"] <--> start_date
    a_active["Active: Active"] <--> active_col["active"]
    notes <--> p_notes["Priority: Notes"]
```

### Fieldwork

Active page only.

```mermaid
flowchart LR
    a_drone["Drone"] <--> drone
    a_wetlands["Wetlands"] <--> wetlands
    a_sched["FIELDWORK SCHED"] <--> schedule_chris
    a_field["Field Work"] <--> field_work
    a_field2["FIELDWORK 2"] <--> chris_2nd_visit
```

### Research and CAD

Active page only.

```mermaid
flowchart LR
    a_res["Res Dept"] <--> res_dept
    a_cad["CAD"] <--> cad
    a_res2["Res Dept 2"] <--> res_dept_2
    a_changes["CAD Changes"] <--> cad_changes
    a_return["RES/CAD RETURN"] <--> back_to_cad_or_research
```

### Review and client

Active page only.

```mermaid
flowchart LR
    a_nick["Rev Nick"] <--> review_by_nick
    a_nick2["REVIEW BY NICK 2"] <--> nicholas_review_2
    a_prelim["CLIENT PRELIM"] <--> prelim_to_client
    a_response["CLIENT RESPONSE"] <--> response_client
    a_remove["Rem Prelim"] <--> remove_prelim
```

### Closeout

Active page only.

```mermaid
flowchart LR
    a_invoice["Invoicing"] <--> invoicing
    a_finalize["Finalize Plan"] <--> finalize_plan
    a_close["Close GIS"] <--> close_case_gis
    a_copies["3 Copies"] <--> three_copies
    a_registry["File Registry"] <--> file_w_registry
```

### Notes on the data

- Both pages list only jobs where `active` is true.
- `sid` is not displayed. It must uniquely identify each job because saves use it to find the row.
- The Active page also reads `date_file_closed` but does not display it.
- If `last_modified` exists, saves update it. Restart the service after adding it.

The application role needs schema access, `SELECT` on the columns it reads, and `UPDATE` on the columns it changes, including `last_modified` if present. Coordinate least-privilege grants with the DBA.

## Read-only checks

Connect as the intended application role, using the same database and search path as the service. In `psql`, the following does not modify data:

```sql
SELECT current_database(), current_user, current_setting('search_path'),
	   to_regclass('brs_jobs') AS resolved_table;

SELECT column_name, data_type, udt_name, is_nullable
FROM information_schema.columns
WHERE table_schema = (SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE c.oid = to_regclass('brs_jobs'))
  AND table_name = 'brs_jobs'
ORDER BY ordinal_position;
```

Compare the result with the columns in the diagram and notes above. A null resolved table or missing column requires investigation; `information_schema` only shows columns visible to the connected role, so missing results can also indicate insufficient privileges. Ask the DBA to inspect unique constraints/indexes on `sid`, column permissions, row-level policies, and table dependencies. A schema inspection does not prove that writes will succeed.

## Schema changes and verification

1. Record the intended environment, database, schema, and approved change. Obtain a current database backup and confirm a tested restore procedure, owner, and rollback plan before altering anything. Do not restore or change PRD as a troubleshooting shortcut.
2. Compare the existing schema, dependencies, and constraints with the requirements; review a targeted migration with the DBA and test it on a representative DEV database first. The historical workflow-column SQL is incomplete for the current application and is **not** a migration to run as-is.
3. The previously documented `jobs\migrations\add_job_notes.sql` is not present in this repository or release package. If `notes` is missing, arrange a reviewed migration; do not assume one will run automatically or use an unverified script.
4. Apply an approved migration only to the confirmed target during the agreed window. Record its result, rerun the read-only checks, and restart the appropriate application service when needed, particularly after adding `last_modified`.
5. In DEV, verify both pages and an agreed test job's edits, highlight, priority, notes, and deadline. Verify persisted values after refresh and restore the test job's original values. For PRD, follow the approved verification plan. Application-file rollback does not undo a schema migration; follow the DBA's separate rollback or restore plan.

See [deployment and rollback](DEPLOYMENT.md) and [troubleshooting](TROUBLESHOOTING.md) for operational checks.
