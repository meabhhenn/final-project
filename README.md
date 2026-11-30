# Drift

Drift is a local-only macOS activity-pattern tracker. This initial headless build
contains the Python core, encrypted event storage, a macOS collector, and an
isolated synthetic-data command. The menu-bar app and main window are not part
of this foundation.

## Development

The project targets Python 3.12. Install it on macOS with:

```sh
python3.12 -m pip install -e '.[dev]'
python3.12 -m unittest discover -s tests
```

The macOS collector requires Accessibility and Input Monitoring permissions.
It listens for input events without recording key identities or cursor
positions. The normal database and synthetic test database have separate files
and Keychain accounts.

## Synthetic test data

On macOS, run:

```sh
drift test-data --months 12 --seed 1 \
  --change M1:gradual_drift:100:48:4
```

The command writes synthetic events to `test-data.sqlite3` and prints the
per-metric result and G1–G4 gate details. It never opens the production
database. Change arguments use
`METRIC:KIND:MAGNITUDE:START_WEEK:DURATION_WEEKS`, where `KIND` is
`gradual_drift`, `sudden_shift`, `return_to_usual`, `more_variability`, or
`less_variability`.

The data model and collector intentionally expose no fields for key
identities, cursor coordinates, screen content, audio, or video. Window titles
are retained as specified; browser titles are omitted by default.
