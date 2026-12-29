# BRS Jobs Workflow Web Application

Version **2.1**

End-to-End Architecture, PostgreSQL Schema, Python/Waitress Service & Windows Server 2019 IIS Deployment Guide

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

---

## Automated tests

The GitHub Actions workflow in `.github\workflows\tests.yml` runs on pushes to all branches and on pull requests. It can also be started manually from the Actions tab. Separate jobs run the Python tests on Python 3.12 and the JavaScript UI tests on Node.js 24. Tests use mocks and do not require a live database, deployment credentials, or access to the LAN server.

Run the same checks locally after installing `requirements.txt`:

```powershell
python -B -m unittest discover -s tests -p 'test_*.py'
node tests\test_priority_ui.js
node tests\test_tracker_selection.js
```

Commit the workflow, test sources, and updated `.gitignore`, then push to enable CI. To require passing tests before merging, configure a GitHub branch ruleset for the protected branch and require the **Python tests** and **JavaScript tests** checks after their first run.

## Packaging and deployment

Use this section for current releases. The historical setup examples below describe the original installation; deploy the packaged `WebTableViewer.py` rather than recreating the older backend example. Use a standalone Python 3.12 environment for the current pinned dependencies, not the historical QGIS Python 3.7 environment.

### Build a complete release

From the repository root, run the tests above, then:

```powershell
.\scripts\package.ps1
```

If local script execution is disabled, and your organization's policy permits trusted local scripts, run `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\package.ps1`. This sets the policy only for that process, not permanently; do not override a managed policy.

The script reads the release version from `VERSION` and creates `dist\ActiveJobsTracker-<version>-<commit>-<timestamp>.zip`. The manifest records that version, and `VERSION` is included in the package. It uses an explicit file list and includes:

- `WebTableViewer.py`, all three templates, and all four static files, including `static\deadline.js`.
- `requirements.txt`, this README, and `deployment-manifest.json` containing the Git commit, UTC build time, working-tree status, and SHA-256 hash of each included file.
- `iis-example\web.config` for reference only, separate from the application files so it does not overwrite the deployed IIS configuration.

It excludes `config*.json`, `secret.key`, test files, bytecode, and editor/session files. Existing server credentials must be supplied separately. Packages built with local changes are marked `-dirty`; commit the release changes before building a production package. The GitHub Actions **Deployment package** job creates the same ZIP only after both test jobs pass; download it from the successful run's Artifacts section. For pull requests, the recorded commit can be GitHub's test merge commit, so prefer a successful push run on the deployment branch for a release.

### Deploy to the existing server

1. Identify the correct NSSM service, its application/startup directory, Python executable, and the IIS application's physical path. DEV and production may use different services, ports, paths, and databases. Do not assume the example service name below is correct for `jobs.dev`.
2. Download/copy the ZIP to the server and extract it to a new staging folder, not over the running application:

   ```powershell
   Expand-Archive -LiteralPath 'C:\Releases\ActiveJobsTracker-<commit>-<timestamp>.zip' -DestinationPath 'C:\Releases\staging-<commit>'
   ```

3. Verify every staged file against the manifest before deploying:

   ```powershell
   $staging = 'C:\Releases\staging-<commit>'
   $manifest = Get-Content -Raw (Join-Path $staging 'deployment-manifest.json') | ConvertFrom-Json
   foreach ($file in $manifest.files.PSObject.Properties) {
       $path = Join-Path $staging ($file.Name.Replace('/', '\'))
       if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $file.Value) {
           throw "Package verification failed: $($file.Name)"
       }
   }
   ```

4. In Administrator PowerShell, stop only the target application service (for example `Stop-Service -Name 'BRSJobsWeb'`). Back up its application directory and dependency environment to a separate, access-controlled location. Backups can contain credentials; never commit or upload them as CI artifacts. Preserve the existing IIS configuration and the matching `config.json` / `secret.key` pair.
5. Install the package's dependencies with the service's actual Python interpreter, preferably in a dedicated virtual environment: `& 'C:\Apps\BRSJobs\.venv\Scripts\python.exe' -m pip install -r 'C:\Releases\staging-<commit>\requirements.txt'`. If migrating to Python 3.12, update the NSSM interpreter/environment configuration deliberately and retain the old environment for rollback.
6. Copy `WebTableViewer.py`, `static`, `templates`, `requirements.txt`, and `deployment-manifest.json` from staging into the service's application directory. Copy the whole static/template set while the service is stopped, not individual changed files. Do **not** copy the IIS example over the server's existing `web.config`, and do not overwrite credentials. The current package does not run database migrations.
7. Start the target service (for example `Start-Service -Name 'BRSJobsWeb'`). Check its configured output/error logs for startup failures. An IIS restart is not normally required when only Python/templates/static files change.

### Verify the release and roll back

- Check both the configured loopback Waitress URL and `http://192.168.1.102/jobs.dev/`, then open `/jobs.dev/priority`. Verify the expected database/environment badge before making any changes.
- Compare deployed file hashes with the manifest. Check that `static/deadline.js` and `static/priority.js` load successfully; refresh with **Ctrl+F5**. A new template with an old script can leave headings, filters, or editable dates broken.
- In DEV, verify column sorting, all three invoicing views, heading/count updates, notes, and saving/clearing a deadline on an agreed test job. Restore the test job's original values afterward.
- Confirm compression is still enabled: a compressed request should return `Content-Encoding: gzip`. Preserve IIS IP restrictions and existing DEV/production proxy ports.
- If verification fails, stop the target service, restore the previous complete application files and dependency environment from the backup, then restart and verify. Keep the matching credential/key pair and original service/IIS settings intact. Do not partially mix releases or reset the database to roll back an application-file deployment.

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

---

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
---

## 3. Python Backend Setup (`WebTableViewer.py`)

1. Create a local application directory on the IIS server (avoid mapped network drives such as `S:\` for Windows Services), for example: `C:\Apps\BRSJobs\` and subfolder `C:\Apps\BRSJobs\templates\`.
2. Install required Python packages into your QGIS Python environment (or standalone Python 3.11+):
   ```cmd
   "C:\Program Files\QGIS 3.18\apps\Python37\python.exe" -m pip install flask psycopg2-binary waitress
   ```
3. Place your dark-mode HTML template at `C:\Apps\BRSJobs\templates\index.html` (ensuring relative `fetch("update", ...)` routing is used for sub-application compatibility).
4. Save the backend code as `C:\Apps\BRSJobs\WebTableViewer.py` (update `database` and `password` as needed):

```python
import os
from flask import Flask, render_template, request, jsonify
import psycopg2
from psycopg2.extras import RealDictCursor
from waitress import serve

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
app = Flask(__name__, template_folder=TEMPLATE_DIR)

DB_CONFIG = {
    "host": "192.168.1.101",
    "port": "5432",
    "database": "BRS_GIS_DEV",  # Change to BRS_GIS_PRD for production
    "user": "postgres",
    "password": "YOUR_POSTGRES_PASSWORD"
}

SQL_QUERY = """
    SELECT
        sid, start_date, job_no, priority, rev_no, primary_contact,
        folder_name, locus_addr, town,
        is_there_a_deadline, active, drone, schedule_chris,
        res_dept, field_work, cad, res_dept_2, chris_2nd_visit,
        cad_changes, review_by_nick, back_to_cad_or_research,
        nicholas_review_2, prelim_to_client, response_client,
        remove_prelim, invoicing, finalize_plan, close_case_gis,
        three_copies, file_w_registry, date_file_closed
    FROM brs_jobs
    WHERE active IS TRUE
    ORDER BY
        CASE WHEN priority BETWEEN 1 AND 20 THEN 0 WHEN priority IS NULL THEN 2 ELSE 1 END,
        CASE WHEN priority BETWEEN 1 AND 20 THEN priority END ASC,
        CASE WHEN priority IS NOT NULL AND priority NOT BETWEEN 1 AND 20 THEN priority END ASC,
        job_no DESC;
"""

BOOLEAN_FIELDS = {
    "active", "drone", "schedule_chris", "res_dept", "field_work",
    "cad", "res_dept_2", "chris_2nd_visit", "cad_changes",
    "review_by_nick", "back_to_cad_or_research", "nicholas_review_2",
    "prelim_to_client", "response_client", "remove_prelim",
    "invoicing", "finalize_plan", "close_case_gis",
    "three_copies", "file_w_registry"
}
DATE_FIELDS = {"start_date", "is_there_a_deadline", "date_file_closed"}
ALLOWED_UPDATE_FIELDS = BOOLEAN_FIELDS | DATE_FIELDS

@app.route("/")
def index():
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(SQL_QUERY)
            rows = cur.fetchall()
            return render_template("index.html", rows=rows, error=None)
    except Exception as e:
        return render_template("index.html", rows=[], error=str(e))
    finally:
        if conn:
            conn.close()

@app.route("/update", methods=["POST"])
def update_job():
    data = request.get_json()
    row_sid = data.get("sid")
    field = data.get("field")
    value = data.get("value")

    if field not in ALLOWED_UPDATE_FIELDS:
        return jsonify({"success": False, "error": "Invalid field"}), 400

    db_value = bool(value) if field in BOOLEAN_FIELDS else (value if value else None)
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        with conn.cursor() as cur:
            cur.execute(f"UPDATE brs_jobs SET {field} = %s WHERE sid = %s;", (db_value, row_sid))
            conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        if conn:
            conn.rollback()
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        if conn:
            conn.close()

if __name__ == "__main__":
    loopback = ".".join(["127", "0", "0", "1"])
    serve(app, host=loopback, port=5000)
```
---

## 4. Windows Service Setup via NSSM

Wrap `WebTableViewer.py` as a background Windows Service so it starts automatically on server reboot without requiring a logged-in user session.

1. Download **NSSM** (Non-Sucking Service Manager) and extract `nssm.exe` to `C:\Tools\nssm\`.
2. Open an **Administrator Command Prompt** and run:
   ```cmd
   C:\Tools\nssm\nssm.exe install BRSJobsWeb
   ```
3. Configure the NSSM tabs as shown below:

| NSSM Tab | Field | Value to Enter |
| :--- | :--- | :--- |
| **Application** | Path | `C:\Program Files\QGIS 3.18\apps\Python37\python.exe` |
| **Application** | Startup directory | `C:\Apps\BRSJobs` *(must be a local/UNC path, never a mapped drive)* |
| **Application** | Arguments | `WebTableViewer.py` |
| **I/O** | Output / Error | `C:\Logs\brsjobs_out.log` and `C:\Logs\brsjobs_err.log` |
| **Environment** | Environment variables | `PYTHONHOME=C:\Program Files\QGIS 3.18\apps\Python37`<br>`PYTHONPATH=C:\Program Files\QGIS 3.18\apps\Python37\Lib;C:\Program Files\QGIS 3.18\apps\Python37\Lib\site-packages`<br>`PATH=C:\Program Files\QGIS 3.18\apps\Python37;C:\Program Files\QGIS 3.18\apps\Python37\Scripts;C:\Program Files\QGIS 3.18\bin;%PATH%` |

4. Click **Install service**, then start it:
   ```cmd
   net start BRSJobsWeb
   ```

---

## 5. Windows Server 2019 IIS Reverse Proxy & Intranet Lockdown

### Step A: Install Required IIS Modules & Features

1. Download and install the standalone x64 MSI for **URL Rewrite Module 2.1** from IIS.net.
2. Download and install the standalone x64 MSI for **Application Request Routing (ARR) 3.0** from IIS.net.
3. In **Administrator PowerShell**, install IIS IP Security and unlock its configuration delegation:
   ```powershell
   Install-WindowsFeature -Name Web-IP-Security
   & "$env:windir\system32\inetsrv\appcmd.exe" unlock config -section:system.webServer/security/ipSecurity
   ```

### Step B: Enable ARR Server Proxy

1. Open **IIS Manager** (`inetmgr`) and click the top-level **Server Name** node.
2. Double-click **Application Request Routing Cache** -> click **Server Proxy Settings...** in the right **Actions** pane.
3. Check **Enable proxy** *(leave "Use URL Rewrite to inspect incoming requests" unchecked)* and click **Apply**.

### Step C: Create the `/jobs` Sub-Application & `web.config`

1. In **IIS Manager**, right-click **Default Web Site** (or your existing parent site) -> **Add Application...**:
   * **Alias:** `jobs`
   * **Physical path:** `S:\inetpub\wwwroot\jobs` (or `C:\inetpub\wwwroot\jobs`)
2. Run this **Administrator PowerShell** command to generate `web.config` inside that physical folder (blocks public IPs with `403.6`, enforces trailing slash `/jobs/`, and proxies requests to Waitress on port `5000` without copy-paste IP truncation):

```powershell
$jobsConfig = "S:\inetpub\wwwroot\jobs\web.config" # Update if using C:\inetpub\wwwroot\jobs\web.config
$loopback = @("127","0","0","1") -join "."
$targetUrl = "http://${loopback}:5000/{R:1}"

@"
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <system.webServer>
        <security>
            <ipSecurity allowUnlisted="false">
                <clear />
                <add ipAddress="$loopback" allowed="true" />
                <add ipAddress="::1" allowed="true" />
                <add ipAddress="192.168.1.0" subnetMask="255.255.255.0" allowed="true" />
            </ipSecurity>
        </security>
        <rewrite>
            <rules>
                <clear />
                <rule name="AddTrailingSlashToJobs" stopProcessing="true">
                    <match url="^$" />
                    <conditions>
                        <add input="{REQUEST_URI}" pattern="^/jobs$" ignoreCase="true" />
                    </conditions>
                    <action type="Redirect" url="/jobs/" redirectType="Permanent" />
                </rule>
                <rule name="ReverseProxyBRSJobs" stopProcessing="true">
                    <match url="(.*)" />
                    <action type="Rewrite" url="$targetUrl" />
                </rule>
            </rules>
        </rewrite>
    </system.webServer>
</configuration>
"@ | Set-Content -Path $jobsConfig -Encoding UTF8
```

### Post-Deployment Verification Checklist

1. **Verify Local Listener:** Confirm `netstat -ano | findstr :5000` shows Waitress listening locally on port `5000`.
2. **Test Intranet Access & Saves:** Open `http://192.168.1` from an intranet PC and verify the page loads (`/jobs` redirects to `/jobs/`) and saves checkbox/date toggles.
3. **Verify Public Blocking:** Test your public domain + `/jobs` from an external cellular connection to confirm IIS returns **403 - Forbidden** while your main public site remains accessible.
