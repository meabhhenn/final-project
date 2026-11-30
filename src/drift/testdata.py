from __future__ import annotations

import calendar
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Iterator, Literal

from .analysis import DetectionResult, evaluate_all
from .config import DEFAULT_PARAMETERS, Parameters
from .models import EventKind, TelemetryEvent

ChangeKind = Literal["gradual_drift", "sudden_shift", "return_to_usual", "more_variability", "less_variability"]


@dataclass(frozen=True, slots=True)
class InjectedChange:
    metric_id: str
    kind: ChangeKind
    magnitude: float
    start_week: int
    duration_weeks: int = 4


@dataclass(frozen=True, slots=True)
class SyntheticConfig:
    months: int = 12
    seed: int = 1
    missing_days: frozenset[date] = frozenset()
    tagged_days: frozenset[date] = frozenset()
    rest_days: frozenset[int] = frozenset({5, 6})
    display_setup_changes: tuple[tuple[date, str], ...] = ()
    changes: tuple[InjectedChange, ...] = ()

    def __post_init__(self) -> None:
        if self.months < 1:
            raise ValueError("months must be at least one")
        if any(day not in range(7) for day in self.rest_days):
            raise ValueError("rest_days must contain weekday numbers from 0 to 6")
        if any(
            setup not in {"built-in", "external", "clamshell", "built-in-and-external"}
            for _, setup in self.display_setup_changes
        ):
            raise ValueError("unsupported display setup")
        if any(change.start_week < 0 or change.duration_weeks < 1 for change in self.changes):
            raise ValueError("change week and duration must be positive")


def subtract_months(day: date, months: int) -> date:
    month_index = day.year * 12 + day.month - 1 - months
    year, month = divmod(month_index, 12)
    month += 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _activity_schedule(
    day: date, index: int, config: SyntheticConfig, rng: random.Random
) -> tuple[datetime, datetime, int, str]:
    weekday = day.weekday()
    is_rest_day = weekday in config.rest_days
    usual_start = 10 * 60 if is_rest_day else 9 * 60
    start_shift = rng.randint(-20, 20)
    end_shift = rng.randint(-20, 20)
    start_minute = usual_start + start_shift
    active_minutes = (240 if is_rest_day else 450) + rng.randint(-25, 25)
    app_name = "Synthetic Browser"

    for change in config.changes:
        week = index // 7
        if change.metric_id != "M1" or week < change.start_week:
            continue
        elapsed = week - change.start_week
        if change.kind == "gradual_drift":
            fraction = min(1.0, elapsed / max(change.duration_weeks, 1))
            start_minute += int(change.magnitude * fraction)
        elif change.kind == "sudden_shift":
            start_minute += int(change.magnitude)
        elif change.kind == "return_to_usual" and elapsed >= change.duration_weeks:
            start_minute = usual_start

    start_minute = min(max(start_minute, 0), 23 * 60)
    end_minute = min(start_minute + active_minutes + end_shift, 23 * 60 + 59)
    start_at = datetime.combine(day, time(start_minute // 60, start_minute % 60), tzinfo=timezone.utc)
    end_at = datetime.combine(day, time(end_minute // 60, end_minute % 60), tzinfo=timezone.utc)
    return start_at, end_at, max(1, active_minutes), app_name


def generate_synthetic_events(
    config: SyntheticConfig,
    *,
    today: date | None = None,
    parameters: Parameters = DEFAULT_PARAMETERS,
) -> Iterator[TelemetryEvent]:
    """Yield deterministic state-transition events; intervals carry the sampled state."""
    end_day = today or datetime.now(timezone.utc).date()
    first_day = subtract_months(end_day, config.months)
    rng = random.Random(config.seed)
    day = first_day
    index = 0
    while day <= end_day:
        if day not in config.missing_days:
            start_at, end_at, active_minutes, app_name = _activity_schedule(day, index, config, rng)
            is_rest_day = day.weekday() in config.rest_days
            start_at = start_at.replace(minute=(start_at.minute // 5) * 5)
            end_at = end_at.replace(minute=(end_at.minute // 5) * 5)
            break_start = start_at + timedelta(minutes=120)
            break_end = start_at + timedelta(minutes=135)
            display_setup = dict(config.display_setup_changes).get(
                day, "built-in" if not is_rest_day else "external"
            )
            for timestamp, active in (
                (start_at, True),
                (break_start, False),
                (break_end, True),
                (end_at, False),
            ):
                if timestamp > end_at:
                    continue
                minute_offset = int((timestamp - start_at).total_seconds() // 60)
                category = "communication" if minute_offset % 90 < 15 else "browser"
                yield TelemetryEvent(
                    timestamp=timestamp,
                    active=active,
                    app_name=app_name if active else None,
                    app_category=category if active else None,
                    window_title=None,
                    movement_amount=1.5 if active else 0.0,
                    click_count=1 if active and minute_offset % 15 == 0 else 0,
                    display_setup=display_setup,
                    camera_in_use=False,
                    microphone_in_use=False,
                )
            if day in config.tagged_days:
                yield TelemetryEvent(
                    timestamp=end_at,
                    kind=EventKind.TAG,
                    tag="other",
                )
        day += timedelta(days=1)
        index += 1


def synthetic_weekly_values(
    config: SyntheticConfig,
    *,
    today: date | None = None,
    parameters: Parameters = DEFAULT_PARAMETERS,
) -> dict[str, list[float | None]]:
    """Create reproducible metric histories with user-selected injected changes."""
    end_day = today or datetime.now(timezone.utc).date()
    first_day = subtract_months(end_day, config.months)
    weeks = max(1, ((end_day - first_day).days + 1 + 6) // 7)
    missing_weeks: set[int] = set()
    start_of_week = first_day
    for week in range(weeks):
        days = [
            start_of_week + timedelta(days=offset)
            for offset in range(7)
            if start_of_week + timedelta(days=offset) <= end_day
        ]
        if any(day in config.tagged_days for day in days) or sum(
            day not in config.missing_days for day in days
        ) < parameters.min_valid_days:
            missing_weeks.add(week)
        start_of_week += timedelta(days=7)

    rng = random.Random(config.seed)
    baseline = {
        "M1": 540.0,
        "M2": 1050.0,
        "M3": 7.5,
        "M4": 3.0,
        "M5": 30.0,
        "M6": 180.0,
        "M7": 4.0,
        "M8": 30.0,
        "M9": 10.0,
        "M10": 5.0,
        "M11": 70.0,
        "M12": 0.5,
        "M13": 1.0,
        "M14": 30.0,
        "M15": 4.0,
        "M16": 20.0,
        "M17": 50.0,
    }
    result: dict[str, list[float | None]] = {}
    for metric_id, base in baseline.items():
        values = [base + rng.gauss(0, max(abs(base) * 0.02, 0.1)) for _ in range(weeks)]
        for change in config.changes:
            if change.metric_id != metric_id:
                continue
            end_week = min(weeks, change.start_week + change.duration_weeks)
            if change.kind == "gradual_drift":
                denominator = max(1, change.duration_weeks)
                for week in range(change.start_week, weeks):
                    fraction = min(1, (week - change.start_week + 1) / denominator)
                    values[week] += change.magnitude * fraction
            elif change.kind == "sudden_shift":
                for week in range(change.start_week, weeks):
                    values[week] += change.magnitude
            elif change.kind == "return_to_usual":
                for week in range(change.start_week, end_week):
                    values[week] += change.magnitude
            elif change.kind == "more_variability":
                for week in range(change.start_week, weeks):
                    values[week] += rng.gauss(0, abs(change.magnitude))
            elif change.kind == "less_variability":
                center = statistics_median(values[: max(1, change.start_week)])
                for week in range(change.start_week, weeks):
                    values[week] = center + (values[week] - center) * max(0, 1 - change.magnitude)
        result[metric_id] = [
            None if week in missing_weeks else value for week, value in enumerate(values)
        ]
    return result


def statistics_median(values: list[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def run_simulation(
    config: SyntheticConfig,
    *,
    parameters: Parameters = DEFAULT_PARAMETERS,
    today: date | None = None,
) -> tuple[list[DetectionResult], dict[str, list[float | None]]]:
    values = synthetic_weekly_values(config, today=today, parameters=parameters)
    results = evaluate_all(
        values,
        reference_window=parameters.reference_window,
        gap_weeks=parameters.gap_weeks,
        current_window=parameters.current_window,
        trend_window=parameters.trend_window,
        alpha=parameters.alpha,
        size_multiplier=parameters.size_multiplier,
        min_valid_weeks=parameters.min_valid_weeks,
        persistence_weeks=parameters.persistence_weeks,
        consistency_share=parameters.consistency_share,
        min_changes={"M1": 20.0, "M2": 20.0, "M3": 0.75},
    )
    return results, values
