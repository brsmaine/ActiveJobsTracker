# Database setup and verification

The application uses an existing PostgreSQL `brs_jobs` table. It does not create the database or apply migrations during deployment. These instructions describe the application's expectations and safe checks, not a complete schema or permission-grant script. Coordinate changes with the database administrator (DBA).

## Identify the target first

- Confirm whether the work is for PRD (`/jobs/`) or DEV (`/jobs.dev/`). Check the service's application directory and the page's database name; the PRD/DEV badge is inferred from that name, not independently verified. Do not rely on the badge alone.
- The service reads `config.json` and `secret.key` from the directory containing `WebTableViewer.py`. The configuration selects the database host, port, name, and user; the key must match its encrypted password. These files are not included in the release ZIP. Do not print or share their contents, keys, or passwords.
- Use an approved PostgreSQL client and an authorized account to verify the actual host, database, schema, and application role. Test changes in DEV first. Do not assume the names, service ports, or credentials in historical examples are correct.

## Page fields and database columns

Both pages use one table, `brs_jobs`. The diagram groups the database columns by their role on the Active and Priority pages.

![Database diagram showing Active and Priority page relationships to grouped brs_jobs columns](images/database_diagram.svg)

### Notes on the data

- Both pages can edit the deadline. The Active page edits the start date, active status, workflow checkboxes and highlight; the Priority page edits priority and notes.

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
