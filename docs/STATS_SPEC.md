# Drift: stats specification

Covers data collected, metrics, detection and reports. App behaviour, UI, storage and platforms are in `DRIFT_APP_SPEC.md`.

## 1. Scope

- Input: timing of the user's own laptop activity, collected by the app's own collector.
- Output: observations of change in the user's own patterns, compared with the user's own past.
- All processing on-device.

## 2. Data collected

| Data | Detail |
|---|---|
| Active / idle state | Timestamps of input activity; idle after `idle_after` without input |
| Foreground app | App name and timestamps |
| Window titles | Timestamps and title text. Used only for user-assigned categorization; not analyzed for content |
| App category | User-assigned |
| Browser activity | User setting: Off / Site categories only |
| Mouse activity | Movement amount and click counts per interval (no positions, no content) |
| Display setup | Built-in screen, external monitor(s), clamshell mode, with timestamps |
| Camera / mic in use | On/off state and timestamps only |
| Lock / unlock, sleep / wake | Timestamps |
| User tags | Holiday, travel, illness, new job, other |
| User reactions | Per observation (section 8) |

**Sampling:** every `sample_interval`.

**Not collected:** keystroke content, key identities, cursor positions, screen content, screenshots, audio, video, message or email content, document content, full browsing URLs.

**User notes:** stored for the user only; never read or used by any part of this spec.

## 3. Day structure (detected from activity)

| Item | Rule |
|---|---|
| Day boundary | Midpoint of the longest idle gap of at least `min_rest_gap` in each 24-hour span. If none, use `fallback_cutoff` |
| Rest days | A weekday is a rest day if its median active hours over the reference window are below `rest_day_ratio` × the median of the user's other weekdays. Recomputed weekly |
| Work hours | Not user-set. Derived only from activity (M1, M2) |

All metrics are computed separately for working days and rest days where relevant.

## 4. Daily metrics

| ID | Metric | Definition | Unit |
|---|---|---|---|
| M1 | Start time | First active minute of the day | Clock time |
| M2 | End time | Last active minute of the day | Clock time |
| M3 | Active hours | Total active (non-idle) time | Hours |
| M4 | Rest-day use | Active time on detected rest days | Hours; rest days used |
| M5 | Late-night use | Active time between `late_night_start` and `late_night_end` | Minutes; nights used |
| M6 | Longest stretch | Longest period of activity without a break of at least `break_length` | Minutes |
| M7 | Breaks | Count of idle periods of at least `break_length` during the active day | Count |
| M8 | Midday gap | Longest idle period between 35% and 65% of the day's active span | Minutes |
| M9 | App switching | Foreground app changes per active hour | Count/hour |
| M10 | Focus blocks | Periods of at least `focus_length` in one app | Count |
| M11 | Time mix | Share of active time per app category (and site category, if enabled) | % |
| M12 | Call time | Time with camera or mic in use | Hours |
| M13 | Email time | Time with an email-category app in the foreground | Hours |
| M14 | Regularity | Spread of M1 and M2 across days | Minutes (robust spread) |
| M15 | Fragmentation | Number of separate active sessions per day | Count |
| M16 | Mouse activity | Movement amount and clicks per active hour | Normalized units/hour; count/hour |
| M17 | Display setup | Share of active time on built-in screen, external monitor(s), clamshell mode | % |

All metrics M1–M17 are in v1. Each metric can be turned on or off by the user.

## 5. Weekly aggregation

- **Weekly value:** median of valid days for each metric.
- **Valid day:** at least `coverage_threshold` of expected data observed.
- **Valid week:** at least `min_valid_days` valid days.
- **Tagged weeks:** excluded from reference and current periods.
- **Working days and rest days:** aggregated separately.

## 6. Detection

### 6.1 Gates (all must pass)

| Gate | Test | Parameters |
|---|---|---|
| G1 Trend | Theil–Sen slope over the comparison period; confidence interval excludes zero. Mann–Kendall test with autocorrelation correction | `trend_window`, `alpha` |
| G2 Size | (current level − reference level) ≥ `size_multiplier` × the user's weekly spread (MAD) AND ≥ `min_change[metric]` | `size_multiplier`, `min_change[metric]` |
| G3 Persistence | New level holds for ≥ `persistence_weeks`, with ≥ `consistency_share` of those weeks on the same side of the reference | `persistence_weeks`, `consistency_share` |
| G4 Data | ≥ `min_valid_weeks` valid weeks in both reference and current periods | `min_valid_weeks` |

### 6.2 Periods

- **Reference period:** `reference_window` weeks, ending `gap` weeks before the current period.
- **Current period:** the last `current_window` weeks.
- **Minimum history before first observation:** `reference_window` + `gap` + `current_window` weeks of valid data.

### 6.3 Sudden-shift check (v1)

- EWMA control chart per metric, with weight `ewma_lambda`.
- Flags a change of at least `shift_multiplier` × MAD that holds for at least `shift_days` days.

### 6.4 Per-metric threshold adjustment

- G2 `size_multiplier` is stored per metric and direction.
- It is changed by user reactions (section 8).

## 7. Observation types

### 7.1 Single-pattern

One observation per metric (M1–M17) per direction:

- Increase
- Decrease
- More variable
- Less variable

**Template:** `"[Metric] has moved from [reference value] to [current value] since [reference month]."`

### 7.2 Linked patterns (v1)

Shown only when each component passes all gates on its own.

| ID | Name | Components |
|---|---|---|
| L1 | Day stretching at both ends | M1 earlier + M2 later |
| L2 | Shifted day | M1, M8 and M2 all later, or all earlier |
| L3 | Longer days, fewer breaks | M3 up + M7 down |
| L4 | More calls, fewer focus blocks | M12 up + M10 down |

## 8. Reactions

| Reaction | Effect |
|---|---|
| More like this | `size_multiplier` for that metric and direction − `adjust_step` (floor: `size_multiplier_min`) |
| Fewer like this | `size_multiplier` for that metric and direction + `adjust_step` |
| Never show this kind | Observations for that metric and direction disabled (user can re-enable) |

## 9. Report types

| ID | Type | Trigger | Content | v1 |
|---|---|---|---|---|
| R1 | Weekly digest | Digest timing (see app spec) | Up to `max_observations` observations, ranked by size and consistency; or "Everything looks like your usual." | Yes |
| R2 | Sudden shift | Sudden-shift check fires | One-time note of the change | Yes |
| R3 | Back to usual | A previously reported metric returns to within `return_threshold` of its reference | Note that the metric is back near its earlier level | Yes |
| R4 | New normal check | A reported change is stable for `new_normal_weeks` | Question: treat as new usual? Yes resets the reference for that metric | Yes |
| R5 | Monthly look-back | Monthly | Trend lines for selected metrics over `lookback_months` | Later |
| R6 | Same time last year | After 12 months of data | Comparison with the same weeks one year earlier | Later |
| R7 | Data gap | Fewer than `gap_threshold` valid days in `gap_window` | Neutral note; options: resume, pause, ignore | Yes |
| R8 | User question | On request | Answer about any metric over any period | Later |

## 10. Output rules

Reports contain only:

- metric values
- comparisons with the user's own past

Reports never contain:

- scores, grades, ratings or rankings
- comparisons with other users or population averages
- mood, stress, health, burnout or productivity terms
- evaluative words (good, bad, poor, healthy, unhealthy, abnormal, warning, alert)
- warning icons, red badges or colour-coded status
- streaks, points or levels
- instructions ("you should")

## 11. Test data mode

- **Synthetic events:** generates raw events for a chosen number of months.
- **Injected changes, per metric:**
  - gradual drift (size, start date, duration)
  - sudden shift
  - return to usual
  - more or less variability
- **Configurable noise:**
  - missing days
  - tagged periods
  - rest-day pattern
  - display setup changes
- **Simulated clock:** runs the full pipeline (sections 3–9) on the synthetic data.
- **Output:** for each injected change, whether it was detected, when, and through which gates.
- **Isolation:** test data is stored separately from real data.

## 12. Parameters

| Parameter | Starting value |
|---|---|
| `sample_interval` | 1 s |
| `idle_after` | 5 min |
| `min_rest_gap` | 4 h |
| `fallback_cutoff` | 04:00 |
| `rest_day_ratio` | 0.5 |
| `break_length` | 10 min |
| `focus_length` | 25 min |
| `late_night_start` / `late_night_end` | 23:00 / 04:00 |
| `coverage_threshold` | 70% |
| `min_valid_days` (per week) | 3 |
| `trend_window` | 10 weeks |
| `alpha` | 0.05 |
| `size_multiplier` (initial, per metric and direction) | 2.5 |
| `size_multiplier_min` | 1.5 |
| `min_change[M1, M2]` | 20 min |
| `min_change[M3]` | 45 min |
| `min_change[other]` | 20% |
| `reference_window` | 6 weeks |
| `gap` | 0 weeks |
| `current_window` | 4 weeks |
| `persistence_weeks` | 4 |
| `consistency_share` | 75% |
| `min_valid_weeks` (per period) | 3 |
| `ewma_lambda` | 0.2 |
| `shift_multiplier` | 3 |
| `shift_days` | 5 |
| `max_observations` (per digest) | 2 |
| `return_threshold` | 1 × MAD |
| `new_normal_weeks` | 8 |
| `lookback_months` | 6 |
| `gap_threshold` / `gap_window` | 2 valid days / 7 days |
| `adjust_step` | 0.25 |
