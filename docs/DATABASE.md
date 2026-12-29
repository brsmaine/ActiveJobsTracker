# Database setup and verification

The application uses an existing PostgreSQL `brs_jobs` table. It does not create the database or apply migrations during deployment. These instructions describe the application's expectations and safe checks, not a complete schema or permission-grant script. Coordinate changes with the database administrator (DBA).

## Identify the target first

- Confirm whether the work is for PRD (`/jobs/`) or DEV (`/jobs.dev/`). Check the service's application directory and the page's database name; the PRD/DEV badge is inferred from that name, not independently verified. Do not rely on the badge alone.
- The service reads `config.json` and `secret.key` from the directory containing `WebTableViewer.py`. The configuration selects the database host, port, name, and user; the key must match its encrypted password. These files are not included in the release ZIP. Do not print or share their contents, keys, or passwords.
- Use an approved PostgreSQL client and an authorized account to verify the actual host, database, schema, and application role. Test changes in DEV first. Do not assume the names, service ports, or credentials in historical examples are correct.

## Database diagram: Active and Priority pages

This reflects DEV metadata read in December 2026; PRD was not inspected. Both pages use one table, `public.brs_jobs`, which has no foreign keys to or from other tables. Only columns used by the pages or their update trigger are shown.

```mermaid
erDiagram
    brs_jobs {
        integer sid PK "NOT NULL, row key for saves"
        varchar job_no "both pages"
        integer priority "both, saved on Priority"
        varchar primary_contact "both"
        varchar folder_name "both"
        text highlighted_col "workflow status"
        date is_there_a_deadline "both, editable"
        boolean active "row filter"
        text notes "Priority"
        varchar rev_no "Active"
        text locus_addr "Active"
        varchar town "Active"
        date start_date "Active"
        date date_file_closed "read by Active, not shown"
        boolean drone "Active workflow"
        boolean wetlands "Active workflow, NOT NULL"
        boolean schedule_chris "Active workflow"
        boolean res_dept "Active workflow"
        boolean field_work "Active workflow"
        boolean cad "Active workflow"
        boolean res_dept_2 "Active workflow"
        boolean chris_2nd_visit "Active workflow"
        boolean cad_changes "Active workflow"
        boolean review_by_nick "Active workflow"
        boolean back_to_cad_or_research "Active workflow"
        boolean nicholas_review_2 "Active workflow"
        boolean prelim_to_client "Active workflow"
        boolean response_client "Active workflow"
        boolean remove_prelim "Active workflow"
        boolean invoicing "Active workflow"
        boolean finalize_plan "Active workflow"
        boolean close_case_gis "Active workflow"
        boolean three_copies "Active workflow"
        boolean file_w_registry "Active workflow"
        timestamptz last_modified "set on saves"
        integer id "trigger"
        varchar supp_type "trigger"
        varchar job_type "trigger"
        varchar plan_no "trigger"
        varchar old_plan "trigger"
        varchar objectType "trigger"
        varchar date_requested "trigger"
    }
```

The primary key index is `brs_jobs_pkey` on `sid`. The table's geometry column and spatial index are not used by these pages.

### Reads, writes, and triggers

Solid lines are page activity. Dotted lines run only under the stated condition. The pages never insert rows.

```mermaid
flowchart LR
    active["Active page"] <-->|"read; save dates, workflow, highlight"| jobs[("public.brs_jobs")]
    priority["Priority page"] <-->|"read; save priority, notes, deadline"| jobs
    other["Other systems"] -.->|"INSERT"| jobs

    jobs -.->|"jobno: AFTER UPDATE, old job_no is NULL"| number["job_number()"]
    jobs -.->|"job_no: AFTER INSERT"| gen["gen_id()"]
    jobs -.->|"k_old_plan: AFTER INSERT"| plan["k_old_plan()"]

    number -.->|"UPDATE"| jobs
    gen -.->|"UPDATE"| jobs
    plan -.->|"UPDATE"| jobs
    gen -.->|"nextval"| sequences[("brs_jobs_id_seq and<br/>brs_[pmrkdqthofb]id_seq")]
```

The three trigger functions update only `brs_jobs`; `gen_id()` also draws from the sequences.

**Trigger caution:** `job_number()` does not limit its update to the row that was saved (`brs_jobs.id = brs_jobs.id` matches every row with an `id`). If any row has a NULL `job_no`, saving such a row can also change other rows with a NULL `job_no`. If `id` or `supp_type` is also NULL, the number cannot be generated and the trigger may recurse until the save fails. DEV had no rows with a NULL `job_no` when checked. Have the DBA review this before changing the triggers.

## Required application fields

The application queries `brs_jobs` through the service connection's PostgreSQL search path. Confirm that it resolves to the intended table and that `sid` uniquely identifies a job; updates use `sid` in their `WHERE` clause. The application reads these fields:

| Purpose | Fields | Expected behavior/type |
|---|---|---|
| Identification and display | `sid`, `job_no`, `rev_no`, `primary_contact`, `folder_name`, `locus_addr`, `town` | `sid` is a unique, non-null job key; other fields supply displayed/searchable values. |
| Priority and notes | `priority`, `notes` | Nullable integer priority; text notes. Levels 1–20 and NULL are selectable; other existing integer values can be displayed. |
| Dates | `start_date`, `is_there_a_deadline`, `date_file_closed` | Nullable dates. `date_file_closed` is still read although it is not shown in the Active table. |
| Workflow | `active`, `drone`, `wetlands`, `schedule_chris`, `res_dept`, `field_work`, `cad`, `res_dept_2`, `chris_2nd_visit`, `cad_changes`, `review_by_nick`, `back_to_cad_or_research`, `nicholas_review_2`, `prelim_to_client`, `response_client`, `remove_prelim`, `invoicing`, `finalize_plan`, `close_case_gis`, `three_copies`, `file_w_registry` | Boolean values; only rows where `active IS TRUE` appear on the two pages. |
| Saved workflow status | `highlighted_col` | Nullable text holding a workflow column name; the Priority status and invoicing filter use this highlight. |

`last_modified` is optional: the application checks for it at startup and, when detected, sets it to `NOW()` on updates. Ensure any existing column supports that assignment, and restart the appropriate service after a schema change so it rechecks. The generic update endpoint also accepts `owner`; that column is needed if that endpoint is used to update it, although the current pages do not display an owner editor. Additional existing table columns and constraints may be required by other systems.

The application role needs the appropriate schema access and `SELECT` on the columns it reads and `UPDATE` on fields it changes, including `last_modified` if present. Coordinate least-privilege grants with the DBA; avoid granting broad administrative rights for application operation. Check any row-level security, triggers, and constraints separately.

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

Compare the result with the fields above. A null resolved table or missing column requires investigation; `information_schema` only shows columns visible to the connected role, so missing results can also indicate insufficient privileges. Ask the DBA to inspect unique constraints/indexes on `sid`, column permissions, row-level policies, and table dependencies. A schema inspection does not prove that writes will succeed.

## Schema changes and verification

1. Record the intended environment, database, schema, and approved change. Obtain a current database backup and confirm a tested restore procedure, owner, and rollback plan before altering anything. Do not restore or change PRD as a troubleshooting shortcut.
2. Compare the existing schema, dependencies, and constraints with the requirements; review a targeted migration with the DBA and test it on a representative DEV database first. The historical workflow-column SQL is incomplete for the current application and is **not** a migration to run as-is.
3. The previously documented `jobs\migrations\add_job_notes.sql` is not present in this repository or release package. If `notes` is missing, arrange a reviewed migration; do not assume one will run automatically or use an unverified script.
4. Apply an approved migration only to the confirmed target during the agreed window. Record its result, rerun the read-only checks, and restart the appropriate application service when needed, particularly after adding `last_modified`.
5. In DEV, verify both pages and an agreed test job's edits, highlight, priority, notes, and deadline. Verify persisted values after refresh and restore the test job's original values. For PRD, follow the approved verification plan. Application-file rollback does not undo a schema migration; follow the DBA's separate rollback or restore plan.

See [deployment and rollback](DEPLOYMENT.md) and [troubleshooting](TROUBLESHOOTING.md) for operational checks.
