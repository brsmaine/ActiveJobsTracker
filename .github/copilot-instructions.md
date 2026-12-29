# Repository instructions

## Versioning

Every change that needs to be committed must also:

1. Increment the version in `VERSION` and set `jobs\VERSION` to the same value: patch for fixes and documentation, minor for new features. Use a different number if the user asks for one.
2. Update the `Version **x.y.z**` line in `README.md` to match.
3. Add a `## Version x.y.z - Month D, YYYY` entry at the top of `docs\CHANGELOG.md` describing the change.

Increment once per commit, not once per edit; extend the uncommitted entry if one already exists. Run `python -B scripts\check_release.py` to confirm they agree.
