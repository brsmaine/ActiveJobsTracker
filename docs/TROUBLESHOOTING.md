# Troubleshooting

Start by noting the affected page, time, error message, and whether the problem occurs in PRD (`/jobs/`), DEV (`/jobs.dev/`), or both. Confirm the displayed database name and independently verify the intended service/database mapping; the PRD/DEV badge is inferred from the database name. Do not include passwords, keys, configuration contents, job notes, or other sensitive data in shared logs or screenshots. Avoid testing writes in PRD without approval.

## Stale page, missing controls, or unexpected filtering

1. Check the URL and environment. On Active, clear the search and turn off **Deadlines Only** and **Overdue Only**; on Priority, cycle the invoicing button until the heading says **All Active**. Invoicing filtering follows the saved cell highlight, not the checkbox.
2. Save or copy any unsaved note text, then use **Ctrl+F5**. If the issue remains, inspect the browser's Network and Console panels for failed `static/deadline.js`, `static/app.js`, `static/priority.js`, or CSS requests, as applicable.
3. An old script served even after a hard reload may be a deployment mismatch, not a browser cache problem. Compare the deployed template and static-file hashes against the intended release's manifest. Deploy the complete matching file set using the [deployment guide](DEPLOYMENT.md), preserving the server's credentials and IIS configuration.

## Save or refresh fails

- Read the on-screen error, confirm connectivity and the environment, and verify the stored value after refresh before retrying. A failed Active date or Priority deadline save restores the previous displayed value, but a network failure can occur after the server saved the change.
- If a priority or note was changed by another user, reload to see the latest value before retrying. Copy unsaved note text before reloading. Use an agreed DEV test job for any write checks, and restore its original values afterward.
- Check the browser Network panel for the failed request and status (`update`, `priority/update`, `notes`, or `api/jobs`). Record a sanitized status and error, not request bodies containing job data. The Active sync indicator reports automatic and manual refresh failures and returns to the updated time after a successful refresh.
- If the page reports a database error, check the target service's logs and the [database guide](DATABASE.md) for missing fields, permissions, or connectivity. Escalate persistent errors rather than repeatedly changing data.

## Site unavailable or service will not start

1. Identify the affected IIS sub-application, its proxy target, and the corresponding NSSM service and listener; PRD and DEV may differ. Check the configured service status, startup directory, interpreter, and output/error logs. Do not restart or reconfigure a different service.
2. From the server, check the configured loopback listener and page, then the correct IIS URL from an authorized client. A working loopback page but failing IIS URL points investigation toward the IIS application, rewrite/ARR target, or IP restrictions; a failing listener points toward the service or its dependencies. Check configured ports rather than assuming both environments use 5000.
3. Startup requires the matching `config.json` and `secret.key`, Python dependencies, and a reachable PostgreSQL database because the connection pool is created at startup. Check file access and sanitized logs for missing files, key/config mismatch, import failures, connection or authentication errors. Do not regenerate or overwrite the key or configuration as a diagnostic step.
4. Check the database host/port, database availability, service account access, and network path with the DBA. A successful TCP connection alone does not establish that authentication, permissions, schema, or SQL queries work. Follow [database verification](DATABASE.md); do not change firewall rules or credentials without authorization.

## Slow page or VPN connection

1. Compare the same environment and page on LAN and VPN. In browser developer tools, compare time to first byte, transfer time, response size, and `Content-Encoding`; capture no sensitive response bodies. A long transfer after a quick first byte suggests a different bottleneck from a slow server response.
2. Confirm IIS compression on the affected site and check that eligible responses include `Content-Encoding: gzip`. Proxied responses may need dynamic compression. The [deployment guide](DEPLOYMENT.md) describes the configuration; do not disable IP restrictions or change proxy ports to test performance.
3. Compare API and page timings, note whether the issue is specific to one client or VPN connection, and provide sanitized results to the server/network administrator. Cached or uncompressed responses and different client paths can affect comparisons; measured results are not performance guarantees.

## Recovery

If a newly deployed release fails verification, follow the [deployment rollback procedure](DEPLOYMENT.md): restore the complete previous application and dependency environment, keeping its matching configuration/key and IIS settings. Database changes require a separate DBA-approved rollback plan. Do not mix individual files from different releases or reset the database as an application rollback.
