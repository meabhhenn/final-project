# Repository rules: this repo is PUBLIC

- Never commit real activity data. The SQLite database, raw event logs,
  exports (CSV), and debug dumps must live outside the repo or be gitignored.
- Default data location: ~/Library/Application Support/Drift/ (never inside the project folder).
- Tests and CI use only synthetic data from the test data generator.
  Never create fixtures from my real usage (app names, window titles, timestamps).
- No hardcoded personal paths (e.g. /Users/<name>/...). Use os.path.expanduser or platform APIs.
- No secrets, API keys, or tokens. The app makes no network calls; do not add any.
- Do not add analytics, telemetry, or crash reporting.
- Log messages must not include window titles or app names at INFO level or above.
- If you add screenshots or sample output to the README, generate them from synthetic data only.
- Before suggesting a commit, check that no .db, .sqlite, .csv, .log, or export files are staged.
# Scope
- Build only what docs/MVP_SPEC.md lists. It overrides DRIFT_SPEC.md and DRIFT_APP_SPEC.md.
- Ask before adding features, dependencies, or files not in the MVP spec.

# Code I write myself
- Do NOT implement core/stats.py (theil_sen, mad) or core/detect.py (gates G1–G4).
  Create them as stubs with function signatures, docstrings and `raise NotImplementedError`.
  Write tests for them so I can check my implementation.
- When I ask about these files, explain concepts or point out bugs; don't write the solution.

# Style
- Keep code simple and readable; I must explain every file in an oral exam.
- Small functions, clear names, comments on non-obvious logic.
- core/ must not import PyObjC or Flask, so tests run on Linux CI.