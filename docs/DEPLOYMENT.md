# Deployment and rollback

Use the [release package](RELEASE.md), not the historical backend example. Use a standalone Python 3.12 environment for the current pinned dependencies.

### Deploy to the existing server

1. Identify the correct NSSM service, its application/startup directory, Python executable, and the IIS application's physical path. DEV and production may use different services, ports, paths, and databases. Do not assume the example service name below is correct for `jobs.dev`.
2. Download/copy the ZIP to the server and extract it to a new staging folder, not over the running application:

   ```powershell
   Expand-Archive -LiteralPath 'C:\Releases\ActiveJobsTracker-<version>.zip' -DestinationPath 'C:\Releases\staging-<commit>'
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
6. Copy `WebTableViewer.py`, `static`, `templates`, `requirements.txt`, `VERSION`, and `deployment-manifest.json` from staging into the service's application directory. Copy the whole static/template set while the service is stopped, not individual changed files. Do **not** copy the IIS example over the server's existing `web.config`, and do not overwrite credentials. The current package does not run database migrations.
7. Start the target service (for example `Start-Service -Name 'BRSJobsWeb'`). Check its configured output/error logs for startup failures. An IIS restart is not normally required when only Python/templates/static files change.

### Verify the release and roll back

- Check both the configured loopback Waitress URL and `http://192.168.1.102/jobs.dev/`, then open `/jobs.dev/priority`. Verify the expected database/environment badge before making any changes.
- Compare deployed file hashes with the manifest. Check that `static/deadline.js` and `static/priority.js` load successfully; refresh with **Ctrl+F5**. A new template with an old script can leave headings, filters, or editable dates broken.
- In DEV, verify column sorting, all three invoicing views, heading/count updates, notes, and saving/clearing a deadline on an agreed test job. Restore the test job's original values afterward.
- Confirm compression is still enabled: a compressed request should return `Content-Encoding: gzip`. Preserve IIS IP restrictions and existing DEV/production proxy ports. If configuring compression, install IIS Static and Dynamic Content Compression, enable both in the site's **Compression** settings, and ensure dynamic MIME types include `text/*`, `application/json`, and JavaScript. Responses forwarded through ARR may require dynamic compression even for CSS/JavaScript.
- If verification fails, stop the target service, restore the previous complete application files and dependency environment from the backup, then restart and verify. Keep the matching credential/key pair and original service/IIS settings intact. Do not partially mix releases or reset the database to roll back an application-file deployment.
