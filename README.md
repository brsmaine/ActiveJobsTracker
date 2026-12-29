# BRS Jobs Workflow Web Application

Version **2.5.1**

An internal Flask and PostgreSQL application for tracking active jobs and priorities, hosted behind IIS and Waitress.

- **Production:** [Active Jobs](http://192.168.1.102/jobs) | [Priority Jobs](http://192.168.1.102/jobs/priority)
- **Development:** [Active Jobs](http://192.168.1.102/jobs.dev) | [Priority Jobs](http://192.168.1.102/jobs.dev/priority)

## Screenshots and common tasks

These screenshots use fictional demonstration data, not live job records. Check the database name and PRD/DEV badge before making changes.

### Active Jobs

Search and sort jobs, filter deadlines, edit workflow checkboxes and dates, or export the visible rows. Click a workflow cell around its checkbox to set the saved status highlight. The table scrolls horizontally to reveal the remaining workflow columns.

![Active Jobs tracker showing sample jobs, deadline filters and workflow cells](docs/images/active.png)

### Priority Jobs

Choose a priority, edit a deadline, or click a job number to open the corresponding row on the Active page. Column headings sort the table.

![Priority Jobs table with sample priorities, statuses, notes and deadlines](docs/images/priority.png)

For more screenshots and detailed instructions, see the [user guide](docs/USER-GUIDE.md).

## Documentation

- [User guide](docs/USER-GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database setup and verification](docs/DATABASE.md)
- [Updates and changelog](docs/CHANGELOG.md)
- [Automated tests](docs/TESTING.md)
- [Build a release](docs/RELEASE.md)
- [Deploy and roll back](docs/DEPLOYMENT.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Historical installation reference](docs/HISTORICAL-SETUP.md)

For current deployments, use the packaged application and the deployment guide rather than the historical setup examples.
