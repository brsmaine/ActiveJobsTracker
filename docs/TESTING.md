# Automated testing

## Automated tests

The GitHub Actions workflow in `.github\workflows\tests.yml` runs on pushes to all branches and on pull requests. It can also be started manually from the Actions tab. Separate jobs run the Python tests on Python 3.12 and the JavaScript UI tests on Node.js 24. Tests use mocks and do not require a live database, deployment credentials, or access to the LAN server.

Run the same checks locally after installing `requirements.txt`:

```powershell
python -B -m unittest discover -s tests -p 'test_*.py'
node tests\test_priority_ui.js
node tests\test_tracker_selection.js
node tests\test_tracker_reliability.js
python -B scripts\check_release.py
```

The release check verifies local Markdown links and referenced PNG screenshots, and checks that the README and changelog match `VERSION`. The Python suite includes tests for the release checker. External URLs, Markdown anchors, and links inside code examples are not checked.

The Windows **Deployment package** job builds the ZIP and validates its exact expected contents, file hashes, source bytes, version, commit, and clean status before uploading it. To check a locally built package, run `python -B scripts\check_release.py --archive 'dist\ActiveJobsTracker-<version>.zip' --require-clean`; omit `--require-clean` and use the `-dirty` filename when checking a dirty working-tree build. These checks do not prove that the application works against the live database.

To require passing tests before merging, configure a GitHub branch ruleset for the protected branch and require the **Python tests**, **JavaScript tests**, and **Deployment package** checks after their first run.
