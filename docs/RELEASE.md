# Building a release

## Packaging and deployment

For current releases, deploy the packaged `WebTableViewer.py` rather than recreating the older backend example. Use a standalone Python 3.12 environment for the current pinned dependencies, not the historical QGIS Python 3.7 environment.

### Build a complete release

From the repository root (the script and tests are not included in the deployment ZIP), run the [automated tests](TESTING.md), then:

```powershell
.\scripts\package.ps1
```

If local script execution is disabled, and your organization's policy permits trusted local scripts, run `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\package.ps1`. This sets the policy only for that process, not permanently; do not override a managed policy.

The script reads the release version from `VERSION` and creates `dist\ActiveJobsTracker-<version>.zip`. It does not overwrite an existing archive; move or rename the existing ZIP before rebuilding. The manifest records the version, commit, and build time, and `VERSION` is included in the package. It uses an explicit file list and includes:

- `WebTableViewer.py`, all three templates, and all four static files, including `static\deadline.js`.
- `requirements.txt`, `VERSION`, `README.md`, and the linked documentation in `docs`.
- `deployment-manifest.json` containing the Git commit, UTC build time, working-tree status, and SHA-256 hash of each included file.
- `iis-example\web.config` for reference only, separate from the application files so it does not overwrite the deployed IIS configuration.

It excludes `config*.json`, `secret.key`, test files, bytecode, and editor/session files. Existing server credentials must be supplied separately. Packages built with local changes are marked `-dirty`; commit the release changes before building a production package. The GitHub Actions **Deployment package** job creates and verifies the ZIP only after both test jobs pass; download it from the successful run's Artifacts section. See [automated testing](TESTING.md) to verify a local ZIP. For pull requests, the recorded commit can be GitHub's test merge commit, so prefer a successful push run on the deployment branch for a release.
