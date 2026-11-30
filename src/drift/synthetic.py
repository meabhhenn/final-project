"""Deterministic synthetic activity events for the separate test database."""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta


def generate_events(
    weeks: int = 12,
    drift_minutes: float = 40,
    noise_minutes: float = 10,
    *,
    seed: int = 1,
    start_date: date | None = None,
) -> list[tuple[datetime, bool]]:
    """Generate one active start event per day, with drift in the last four weeks."""
    if weeks < 10:
        raise ValueError("at least 10 weeks are required")
    if noise_minutes < 0:
        raise ValueError("noise_minutes cannot be negative")

    first_day = start_date or date.today()
    first_day -= timedelta(days=first_day.weekday())
    rng = random.Random(seed)
    events: list[tuple[datetime, bool]] = []
    drift_start = weeks - 4
    for day_number in range(weeks * 7):
        week_number = day_number // 7
        drift = drift_minutes if week_number >= drift_start else 0
        start_minute = round(9 * 60 + drift + rng.gauss(0, noise_minutes))
        start_minute = min(max(start_minute, 4 * 60), 23 * 60 + 59)
        event_day = first_day + timedelta(days=day_number)
        timestamp = datetime.combine(
            event_day,
            time(start_minute // 60, start_minute % 60),
        )
        events.append((timestamp, True))
    return events
