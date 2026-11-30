# Drift MVP spec: Stage 1

This file overrides `DRIFT_SPEC.md` and `DRIFT_APP_SPEC.md`. Build **only Stage 1**. Later stages are listed at the end and are added one at a time, only when asked.

## 1. What Stage 1 does

1. A collector logs whether the Mac is active, every 5 seconds.
2. From that log, the app gets **one number per day: start time** (first active minute after 04:00).
3. It compares the **last 4 weeks** with the **6 weeks before that**.
4. If start time has clearly shifted, the page says so: `"You're starting about 40 min later than in September."`
5. A test-data button fills a separate database with 10+ weeks of fake data, with or without a drift, so it can be demonstrated right away.

## 2. Files

```
src/drift/
  collector.py     # logs active/idle to SQLite every 5 s (macOS)
  db.py            # create tables, insert events, read events
  metrics.py       # events -> daily start times -> weekly medians
  stats.py         # median, mad                     (OWNER WRITES)
  detect.py        # compare periods, decide change  (OWNER WRITES)
  synthetic.py     # fake events, optional drift
  web.py           # Flask app, 127.0.0.1 only
  templates/index.html
  static/style.css
  static/chart.min.js   # vendored Chart.js, no CDN
tests/
  test_stats.py
  test_detect.py
  test_metrics.py
.github/workflows/ci.yml
```

`metrics.py`, `stats.py` and `detect.py` must not import PyObjC or Flask.

## 3. Database

- One table: `events(ts TEXT, active INTEGER)`.
- Real data goes in `~/Library/Application Support/Drift/drift.db`.
- Test data goes in `~/Library/Application Support/Drift/drift_test.db`.

## 4. Collector

- Every 5 s, insert `(now, 1 if idle < 300 s else 0)`.
- Idle time comes from Quartz `CGEventSourceSecondsSinceLastEventType`. No special permissions needed.
- Run with `python -m drift.collector`. Stop with Ctrl+C.

## 5. Metrics

- **Day:** runs 04:00 to 04:00.
- **Start time:** minutes after midnight of the first active event in that day.
- **Valid day:** has at least one active event.
- **Weekly value:** median start time of that week's valid days.
- **Valid week:** at least 3 valid days.

## 6. Detection (owner writes)

`stats.py`:
- `median(values) -> float`
- `mad(values) -> float` (median absolute deviation)

`detect.py`:
- `detect_change(weekly_values) -> dict | None`
- **Reference:** the 6 weeks before the last 4.
- **Current:** the last 4 weeks.
- **Change** = median(current) − median(reference).
- **Report a change only if all are true:**
  1. |change| ≥ 20 min
  2. |change| ≥ 2.5 × mad(reference)
  3. at least 3 of the 4 current weeks are on the same side of median(reference)
  4. at least 3 valid weeks in each period
- **Return:** `{"reference": ..., "current": ..., "change": ...}`, or `None` if no change.

## 7. Page (single page)

- **Sentence:** the change, rounded to 5 min (`"You're starting about 40 min later than in September."`), or `"Everything looks like your usual."`, or `"Not enough data yet (needs 10 weeks). Try test data."`
- **Chart:** weekly start times as a line, with reference and current periods shaded.
- **Toggle:** Real data / Test data.
- **Test data form:** weeks (default 12), drift in minutes (default 40, can be 0), noise in minutes (default 10). A "Generate" button replaces `drift_test.db` and reloads the page.
- **Banner:** "Test data" whenever test data is shown.
- **Style:** one CSS file with an early-2000s desktop look (glossy blue title bar, beveled buttons, Tahoma-style font). Original assets only.
- **Errors:** a friendly message if a database is missing or empty.
- **Never shown:** scores, good/bad words, mood/health words, instructions.

## 8. Tests (pytest)

1. `median` and `mad` give correct results on small hand-made lists.
2. `detect_change` finds a 40 min drift in synthetic weeks.
3. `detect_change` returns `None` for stable synthetic weeks with 10 min noise.
4. `metrics` takes start time from after 04:00, not before.

## 9. CI

GitHub Actions on `ubuntu-latest`: install, then `pytest`.

## 10. Later stages (do not build until asked)

| Stage | Adds |
|---|---|
| 2 | End time and active hours metrics |
| 3 | Theil–Sen trend gate |
| 4 | Tags (holiday, travel…) that exclude weeks |
| 5 | Reactions: More like this / Fewer like this / Never show this kind |
| 6 | Late-night use, longest stretch, breaks |
| 7 | Day boundary detected from activity |
| 8 | Foreground app, app categories |
| 9 | Menu-bar app, launch at login |
| 10 | Everything else in DRIFT_SPEC.md and DRIFT_APP_SPEC.md |
