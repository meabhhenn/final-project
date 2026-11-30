# Drift: app specification

Data collection, metrics, detection and report logic are defined in `DRIFT_SPEC.md` (the stats spec). This document covers everything else.

---

## 1. Platforms

| Item | Decision |
|---|---|
| First platform | macOS |
| Later platforms | Windows, then Linux |
| Minimum OS versions | macOS 13 (Ventura). Later: Windows 10 22H2 / Windows 11; Ubuntu 22.04+ (X11 and Wayland) |
| Architecture | OS-specific collector, kept separate from a shared core (storage, analysis, reports) and UI. Later ports replace only the collector |

## 2. Tech stack

| Layer | Choice |
|---|---|
| Core (storage, analysis, reports, test data mode) | Python 3.12 |
| macOS collector | Python + PyObjC. Uses `NSWorkspace` (foreground app), Quartz `CGEventSourceSecondsSinceLastEventType` (idle), listen-only `CGEventTap` (mouse/input timing, no key identities), Accessibility API (window titles), CoreAudio/CoreMediaIO "running somewhere" (camera/mic in use), `NSScreen` (display setup), IOKit/NSWorkspace notifications (sleep/wake, lock/unlock) |
| Menu-bar icon | `rumps` |
| Main window | `pywebview` with HTML/CSS/JS |
| Storage | SQLite with SQLCipher encryption |
| Encryption key | macOS Keychain |
| Packaging | py2app (signed and notarized when distributed) |
| Launch at login | `SMAppService` login item |
| Later collectors | Windows: pywin32 (`GetForegroundWindow`, `GetLastInputInfo`, low-level mouse hook). Linux: X11 / Wayland libraries |

## 3. App form

| Item | Decision |
|---|---|
| Entry point | Menu-bar icon (macOS) / system-tray icon (Windows, Linux) |
| Main window | Opens from the icon; shows reports, history and settings |
| Background process | Collector runs continuously while the user is logged in |
| Launch at login | On by default; user can turn off |
| App lock (password / Touch ID) | None |

## 4. Users and accounts

| Item | Decision |
|---|---|
| First version | Owner only |
| Users per laptop | One |
| Accounts / login | None |
| Network | None (the app makes no network connections) |
| Sync across computers | Not in v1 |

## 5. Data sources

| Item | Decision |
|---|---|
| Source | The app's own collector only. No third-party trackers, and no import of OS history |
| History | Collected from install onward |
| Sampling interval | 1 second (stats spec `sample_interval`) |
| Window titles | Collected |
| Browser activity | User setting: Off (default) / Site categories only |
| App categories | Assigned by the user |
| Display setup | Recorded: built-in screen, external monitor(s), clamshell mode |
| Mouse activity | Recorded (timing and amount only) |

## 6. Onboarding

1. **Explanation screen:** what the app collects, what it never collects, and that everything stays on this Mac.
2. **Permission checklist:** each permission (Accessibility, Input Monitoring), what it enables, its status, and a button that opens the matching System Settings pane.
3. **Question:** "What are you curious about?" The user picks patterns from the metric list. Picked metrics are ranked first when observations tie in the weekly digest.
4. **App categories:** the user assigns categories to apps detected so far. They can skip this and do it later. New apps are queued for categorizing.
5. **Digest timing:** the user picks a day and time.

**If a permission is denied:** the app keeps running with less data. Settings show which metrics are unavailable and why, with a button to grant the permission.

## 7. User actions

### 7.1 Reactions on each observation

| Button | Effect |
|---|---|
| More like this | Show this kind of observation more readily |
| Fewer like this | Show this kind of observation less readily |
| Never show this kind | Stop showing this kind (can be re-enabled in Settings) |

Effects on detection thresholds are defined in the stats spec.

### 7.2 Tags

- The user can tag a past, current or future period: holiday, travel, illness, new job, other.
- Tags are read by the app (handling defined in the stats spec).

### 7.3 Notes

- The user can add notes to a week.
- Notes are stored for the user only. The app never reads, analyzes or uses them.

### 7.4 Global controls

- **Pause tracking:** options are 1 hour, until tomorrow, or until I resume. The menu-bar icon shows a paused state.
- **Reset reference ("new normal")**, per metric or all.
- **View collected data:**
  - raw events from the last 30 days
  - daily summaries
- **Delete data:** by date range, or all.
- **Digest timing:** choose day and time.
- **Metrics:** turn individual metrics on or off.
- **Browser activity setting.**
- **Edit app categories.**
- **Export:** CSV of daily summaries.
- **Developer mode:** turns on the debug view and test data mode.

## 8. Reports and notifications

| Item | Decision |
|---|---|
| Report types and triggers | Stats spec section 9 |
| Digest timing | User-chosen day and time (default Monday 09:00). Delivered at the first active moment at or after that time, but not while camera or mic is in use |
| Notification method | Menu-bar icon shows a dot when a report is ready. No system notifications by default; user can turn them on |
| Observation format | Text plus a small line chart of weekly values (reference period and current period visibly marked) |
| Number format | Rounded, with "about". Clock times to the nearest 5 min, durations to the nearest 5 min (under 2 h) or 0.5 h (2 h and over), percentages to the nearest 5%, counts to whole numbers |
| Export | CSV of daily summaries. No PDF |
| User questions (R8) | Not in v1 |
| Report history | All past reports stay viewable in the main window |

## 9. Storage and privacy

| Item | Decision |
|---|---|
| Location | `~/Library/Application Support/Drift/` |
| Raw events (including window titles) | Kept 30 days, then deleted |
| Daily metric summaries | Kept until the user deletes them |
| Weekly values, reports, reactions, tags, notes | Kept until the user deletes them |
| Encryption at rest | SQLCipher; key stored in the macOS Keychain |
| Internet access | None. No update checks; updates are manual downloads |
| Crash reports / analytics | None. Local error log only, viewable and deletable in Settings |
| Uninstall | Settings has "Delete all data and uninstall". Removes the data folder, Keychain key, login item and the app. A plain drag-to-Trash leaves the data folder, and the uninstall instructions say so |

## 10. Look and feel

| Item | Decision |
|---|---|
| Visual style | Early-2000s desktop look: glossy gradient title bars, beveled buttons, bright blue/green palette, rounded window corners, Tahoma-style sans-serif |
| Assets | Original artwork only. No Microsoft logos, icons or wallpapers |
| Light/dark mode | Light only in v1 |
| Text tone | Plain and short |
| Language | English |
| Locale | Follows the system's 12/24-hour time and date format |
| Accessibility | VoiceOver labels on all controls. Respects system text size. Text contrast at least 4.5:1. Meaning never shown by colour alone. Full keyboard navigation |

## 11. Mascot (not in v1)

The v1 UI must leave room for an animated mascot added later.

- **UI layer:** support a sprite that can move across the screen outside the main window.
- **Event hooks** the mascot can subscribe to:
  - digest ready
  - reaction given (per reaction type)
  - pause started / ended
  - data deleted
  - tag added
  - new normal accepted
  - back to usual
  - data gap
- **Quiet mode setting:** mascot hidden; plain icon only.
- **Mascot sounds:** off by default.

## 12. Distribution

| Item | Decision |
|---|---|
| v1 | Local build for the owner |
| Later | Direct download (signed and notarized DMG) |
| Price | Free |
| Name | "Drift" (working name) |

## 13. Testing

### 13.1 Test data mode

Defined in stats spec section 11. In the app:

- Available in Developer mode.
- Has its own separate database.
- A banner on every screen says "Test data".
- Has controls to set the number of months, inject changes and run the simulated clock.

### 13.2 Debug view (Developer mode)

- Raw events (live and last 30 days).
- Daily and weekly metric values.
- Per metric:
  - reference and current periods
  - MAD
  - Theil–Sen slope and confidence interval
  - Mann–Kendall result
  - pass/fail for each gate (G1–G4)
- Current `size_multiplier` per metric and direction.
- Collector status and uptime.

### 13.3 Automated tests

- Unit tests for every metric (M1–M17) and every gate (G1–G4).
- Test data mode scenarios with known injected changes, run in CI.

### 13.4 v1 success criteria

| Criterion | Target |
|---|---|
| Collector uptime | At least 95% of logged-in time over 4 weeks |
| Detection of injected gradual drifts | At least 90% detected in test data mode |
| False observations on stable synthetic data | At most 1 per 8 simulated weeks |
| Owner use | Runs at least 8 weeks on the owner's Mac with the weekly digest delivered every week |
| Resource use | Average CPU under 1%; memory under 150 MB |
