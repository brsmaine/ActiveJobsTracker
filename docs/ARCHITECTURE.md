# Architecture and database

## System architecture and request flow

The application serves an internal Active tracker and Priority page backed by PostgreSQL. This diagram describes the current application and recommended deployment arrangement, not a verified inventory of any particular server. See the [deployment guide](DEPLOYMENT.md) for operational steps and the [historical setup](HISTORICAL-SETUP.md) for the original diagram.

![System architecture showing browser, PRD and DEV IIS applications, Flask services, configuration and PostgreSQL databases](images/diagram.svg)

### How the layers fit together

- **Browser:** The PRD Active tracker is under `/jobs/` and its Priority page under `/jobs/priority`; DEV uses `/jobs.dev/` and `/jobs.dev/priority`. Each Flask instance renders the pages and static JavaScript/CSS. JavaScript refreshes Active jobs through `api/jobs` and sends changes to `update`, `priority/update`, and `notes`, relative to the corresponding IIS application.
- **IIS:** URL Rewrite and ARR proxy each sub-application to its corresponding Waitress listener; IIS IP restrictions and compression depend on the actual site configuration. The included `jobs\web.config` is an example, not a replacement for a server's existing configuration.
- **Application service:** NSSM can run each `WebTableViewer.py` instance using a standalone Python 3.12 environment with the pinned dependencies. The script starts Waitress on `127.0.0.1:5000` when run directly. Verify the service, interpreter, proxy target, and port for each environment rather than assuming they match the example.
- **Configuration and data:** Each instance reads its `config.json` and `secret.key` from its application directory and uses a `psycopg2` threaded connection pool to query and update the configured `brs_jobs` table. Confirm the actual PRD and DEV database, application directory, service, and listener mappings before deploying; the diagram is not a verified server inventory. Keep each matching configuration and key outside the release package and protect them on the server.

## Database and operations

See [database setup and verification](DATABASE.md) for required fields, permissions, and schema-change precautions. The [historical setup](HISTORICAL-SETUP.md) contains the original incomplete SQL example; it is not a current migration. For operating instructions, see the [user guide](USER-GUIDE.md), and for diagnostic steps see [troubleshooting](TROUBLESHOOTING.md).
