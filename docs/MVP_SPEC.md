# Drift MVP spec (due Wed 12/2)

This file overrides `DRIFT_SPEC.md` and `DRIFT_APP_SPEC.md` for the MVP. Anything not listed here is out of scope.

## 1. What it does

- A background collector logs when the Mac is active or idle and which app is in front.
- The core turns that into daily metrics, then weekly values.
- Detection finds slow, sustained changes compared with the user's own past.
- A local web page shows the weekly digest with charts.
- Test data mode generates months of synthetic activity with injected changes, so detection can be demonstrated and tested immediately.

## 2. Stack

| Part | Choice |
|---|---|
| Language | Python 3.12 |
| Storage | SQLite (`sqlite3` standard library) |
| Collector | PyObjC: `NSWorkspace.frontmostApplication`, Quartz `CGEventSourceSecondsSinceLastEventType`. No special permissions |
| Backend | Flask, bound to `127.0.0.1` only |
| Frontend | HTML/CSS/JS + Chart.js (vendored or CDN) |
| Tests | pytest |
| CI | GitHub Actions on `ubuntu-latest`, running core tests only |

## 3. File structure

```
drift/
  collector/
    mac_collector.py      # macOS only; not imported by core or tests
  core/
    db.py                 # schema + read/write
    days.py               # day boundaries
    metrics.py            # daily metrics
    weekly.py             # weekly aggregation
    stats.py              # theil_sen, mad  (OWNER WRITES)
    detect.py             # gates G1–G4     (OWNER WRITES)
    digest.py             # observation text
    synthetic.py          # test data generator
  web/
    app.py                # Flask routes
    templates/
    static/
tests/
.github/workflows/ci.yml
.github/copilot-instructions.md
README.md
prompt_log.md
REFLECTION.md
```

## 4. Collector

- Polls every 5 s.
- Writes one row per poll: `timestamp, is_active (idle < 5 min), app_name`.
- Data location: `~/Library/Application Support/Drift/drift.db`.
- Run with `python -m drift.collector.mac_collector`.
- Launches manually for the MVP (no login item).

## 5. Day boundaries

- A day ends at the midpoint of the longest idle gap of at least 4 h within each 24-hour span.
- If there's no such gap, the day ends at 04:00.

## 6. Metrics (daily)

| ID | Metric | Definition |
|---|---|---|
| M1 | Start time | First active minute |
| M2 | End time | Last active minute |
| M3 | Active hours | Total active time |
| M5 | Late-night use | Active minutes between 23:00 and 04:00 |
| M6 | Longest stretch | Longest activity run without a 10+ min idle break |
| M7 | Breaks | Count of idle periods of 10+ min within the active day |

## 7. Weekly aggregation

- **Weekly value:** median of valid days.
- **Valid day:** at least 2 active hours recorded.
- **Valid week:** at least 3 valid days.
- **Tagged weeks:** excluded from both periods.

## 8. Detection (owner writes `stats.py` and `detect.py`)

| Gate | Rule |
|---|---|
| G1 Trend | Theil–Sen slope over the last 10 valid weeks; the slope's sign must agree with the level change, and \|slope\| > 0 |
| G2 Size | \|current median − reference median\| ≥ 2.5 × reference MAD **and** ≥ minimum change (M1/M2: 20 min; M3: 45 min; others: 20%) |
| G3 Persistence | At least 3 of the 4 current weeks are on the same side of the reference median |
| G4 Data | At least 3 valid weeks in each period |

- **Reference period:** 6 weeks.
- **Current period:** the last 4 weeks.
- All four gates must pass for an observation to be shown.

## 9. Digest

- Shows up to 2 observations, ranked by size ÷ MAD.
- **Template:** `"[Metric] has moved from about [ref] to about [current] since [month]."`
- If nothing passes the gates: `"Everything looks like your usual."`
- **Rounding:** times to 5 min, hours to 0.5 h.
- **Never use:** scores, colour-coded status, mood/health/productivity words, good/bad words, instructions.

## 10. Web UI

| Page / element | Content |
|---|---|
| Digest | Observations, each with a line chart of weekly values; reference and current periods shaded |
| Reactions | More like this / Fewer like this / Never show this kind (POST to backend; stored; G2 multiplier ±0.25, or the observation disabled) |
| Tags | Tag a week: holiday, travel, illness, new job, other |
| Data view | Today's events count, collector last-seen time, delete-all button |
| Test data mode | Form: months, metric, drift size, drift start, noise. "Run" generates data into a separate `drift_test.db` and shows the resulting digest. Banner "Test data" on every page |
| Style | Early-2000s desktop look: glossy blue title bars, beveled buttons, Tahoma-style font. Original assets only |
| Errors | Friendly message if the database is missing, the collector hasn't run, or there's not enough data yet ("Drift needs about 10 weeks of data. Try test data mode.") |

## 11. Tests (pytest, run in CI)

1. `theil_sen` returns known slopes for hand-made series.
2. An injected 40 min start-time drift is detected.
3. Stable synthetic data with noise produces no observations.
4. Tagged weeks are excluded.
5. Day boundary splits correctly across midnight.

## 12. Out of scope for MVP

- Menu-bar app and launch at login
- Encryption
- Window titles, mouse activity, display setup, browser categories, app categories
- Metrics M4 and M8–M17
- Sudden-shift check, linked patterns, back-to-usual, new-normal check, data-gap report
- Windows/Linux
- Mascot
