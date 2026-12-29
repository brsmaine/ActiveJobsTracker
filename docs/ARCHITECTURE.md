# Architecture and database

The diagram and addresses below describe the original installation and are examples, not authoritative current settings. The historical QGIS Python 3.7 setup is not compatible with the current pinned dependencies; use standalone Python 3.12 for current deployments.

## 1. System Architecture & Request Hierarchy

This solution provides an internal, dark-mode workflow tracking grid for active BRS jobs backed by PostgreSQL and hosted behind Windows Server IIS without impacting existing public or internal websites.

```mermaid
flowchart TD
    Client["Intranet Browser Client<br/>LAN Subnet 192.168.1.x<br/>localStorage Highlights"] -->|HTTP :80| IIS["Windows Server 2019 — IIS Reverse Proxy (192.168.1.102:80)"]
    IIS --> IPCheck{"Web-IP-Security<br/>Allow 192.168.1.0/24 & Loopback Only"}
    IPCheck -->|External - Public Internet Blocked| Forbidden["HTTP 403.6 Forbidden"]
    IPCheck -->|Intranet| SubApp["IIS Sub-App /jobs/<br/>URL Rewrite + ARR Proxy"]
    SubApp -->|Proxy to Loopback :5000| Waitress["Waitress WSGI Server<br/>Loopback Port 5000"]
    subgraph Service["Background Windows Service: BRSJobsWeb (NSSM + QGIS Python 3.7)"]
        Waitress --> Flask["WebTableViewer.py (Flask)<br/>GET / -> templates/index.html<br/>POST /update -> JSON SQL"]
    end
    Flask -->|TCP :5432<br/>psycopg2 SELECT active jobs & parameterized UPDATE by sid| PG[("PostgreSQL Database Server (192.168.1.101:5432)<br/>Databases: BRS_GIS_PRD / BRS_GIS_DEV<br/>Table: brs_jobs (Unique Key: sid)")]
```

### How the Layers Fit Together

* **Network Perimeter & IIS Front End (`192.168.1.102:80`):** Hosted as an isolated IIS sub-application (`/jobs/`) so existing websites run undisturbed. IIS `Web-IP-Security` restricts access to loopback and your `192.168.1.0/24` subnet (returning `403.6 Forbidden` to public internet traffic), while URL Rewrite + ARR redirect `/jobs` to `/jobs/` and proxy requests internally to port `5000`.
* **Application Service Layer (`BRSJobsWeb` on Loopback Port `5000`):** Managed as an auto-starting Windows Service via NSSM using QGIS's Python 3.7 runtime with explicit `PYTHONHOME` and `PYTHONPATH` variables. Waitress serves concurrent intranet requests to `WebTableViewer.py` (Flask), which renders the dark-mode Jinja2 template (`templates/index.html`) and processes inline JSON updates via relative `fetch("update")` calls.
* **Data Layer (`192.168.1.101:5432`):** Connects via `psycopg2` to `BRS_GIS_PRD` or `BRS_GIS_DEV` as `postgres`, querying active rows in priority order and updating individual checkboxes or dates via parameterized `UPDATE brs_jobs SET <col> = %s WHERE sid = %s` queries.

## 2. PostgreSQL Database Setup (`brs_jobs`)

Ensure the target database (`BRS_GIS_PRD` or `BRS_GIS_DEV`) contains the `brs_jobs` table with a unique `sid` key and the 29 workflow columns queried by the application.

### Priority Page Notes

On both the active tracker and priority page, clicking a row or focusing a control highlights that row. Click a job number to open the corresponding job on the other page, selected and in view. The tracker displays priority with the same color ramp immediately after job number; change it on the Priority page. The active tracker's saved workflow cell highlights remain visible independently of the selected row.

The priority page requires a `priority` integer column and a `notes` text column on `brs_jobs`. If the notes column does not already exist, run `jobs\migrations\add_job_notes.sql` against the target database. The application database user needs permission to read and update both columns. Restart or redeploy the application after updating its files. The page opens sorted by priority ascending, with level 1 first, other legacy priority values after levels 1–20, and unassigned jobs last. Click a row to highlight it, or click a column heading to sort; click the same heading again to reverse the order. The Notes heading sorts by the newest recognizable timestamp, newest first on the first click; jobs without a recognizable timestamp appear last in either direction. Select **N/A** or a priority level from 1 to 20 in the priority dropdown; changes save immediately. The color ramp runs from red (1) through orange and yellow to green (20); unassigned and other existing values are neutral. Existing priority numbers are not renumbered. On the priority page, click **Notes** for a job. Add text in **New note** and select **Save** to place it above previous notes with a short date and time in the application server's local time zone. The saved notes appear immediately; select **Close** when finished. Previous notes are read-only and retain their order. Notes are shared by users of that database.

Notes buttons indicate the age of the newest recognizable timestamp: glowing yellow with a dot for less than 24 hours, yellow for 24 hours to less than 7 days, and orange for 7 days or more. Empty notes use the default style; notes without a valid timestamp (or with a future timestamp) use a dashed border for unknown age. Hover over the button or use a screen reader for its recency description. Indicators update after saving and while the page remains open.

### Option A: Add Workflow Columns to an Existing `brs_jobs` Table

```sql
ALTER TABLE brs_jobs
    ADD COLUMN IF NOT EXISTS sid                     SERIAL PRIMARY KEY,
    ADD COLUMN IF NOT EXISTS start_date              DATE,
    ADD COLUMN IF NOT EXISTS is_there_a_deadline     DATE,
    ADD COLUMN IF NOT EXISTS active                  BOOLEAN DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS drone                   BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS schedule_chris          BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS res_dept                BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS field_work              BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS cad                     BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS res_dept_2              BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS chris_2nd_visit         BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS cad_changes             BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS review_by_nick          BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS back_to_cad_or_research BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS nicholas_review_2       BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS prelim_to_client        BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS response_client         BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS remove_prelim           BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS invoicing               BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS finalize_plan           BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS close_case_gis          BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS three_copies            BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS file_w_registry         BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS date_file_closed        DATE;
```
