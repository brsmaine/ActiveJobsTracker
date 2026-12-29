# Automated testing

## Automated tests

The GitHub Actions workflow in `.github\workflows\tests.yml` runs on pushes to all branches and on pull requests. It can also be started manually from the Actions tab. Separate jobs run the Python tests on Python 3.12 and the JavaScript UI tests on Node.js 24. Tests use mocks and do not require a live database, deployment credentials, or access to the LAN server.

Run the same checks locally after installing `requirements.txt`:

```powershell
python -B -m unittest discover -s tests -p 'test_*.py'
node tests\test_priority_ui.js
node tests\test_tracker_selection.js
```

To require passing tests before merging, configure a GitHub branch ruleset for the protected branch and require the **Python tests** and **JavaScript tests** checks after their first run.
