"""Daily start times and weekly medians derived from activity events."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time
from typing import Iterable

from drift.stats import median

Event = tuple[datetime | str, bool | int]


def _event_values(event: Event | dict[str, object]) -> tuple[datetime, bool]:
    if isinstance(event, dict):
        timestamp = event["ts"]
        active = event["active"]
    else:
        timestamp, active = event
    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(timestamp)
    if not isinstance(timestamp, datetime):
        raise TypeError("event timestamp must be datetime or ISO-formatted text")
    if timestamp.tzinfo is not None:
        timestamp = timestamp.astimezone()
    return timestamp, bool(active)


def daily_start_times(events: Iterable[Event | dict[str, object]]) -> dict[date, int]:
    """Return each date's first active minute at or after 04:00."""
    starts: dict[date, int] = {}
    cutoff = time(4, 0)
    for event in events:
        timestamp, active = _event_values(event)
        if not active or timestamp.time().replace(tzinfo=None) < cutoff:
            continue
        day = timestamp.date()
        minute = timestamp.hour * 60 + timestamp.minute
        if day not in starts or minute < starts[day]:
            starts[day] = minute
    return starts


def weekly_start_times(
    daily_values: dict[date, int], *, minimum_valid_days: int = 3
) -> dict[date, float]:
    """Return each valid Monday-based week's median start time."""
    if minimum_valid_days < 1:
        raise ValueError("minimum_valid_days must be positive")
    weeks: dict[date, list[float]] = defaultdict(list)
    for day, start_minute in daily_values.items():
        week_start = day.fromordinal(day.toordinal() - day.weekday())
        weeks[week_start].append(float(start_minute))
    return {
        week_start: median(values)
        for week_start, values in sorted(weeks.items())
        if len(values) >= minimum_valid_days
    }
