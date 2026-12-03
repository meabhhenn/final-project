from datetime import date

from drift.detect import detect_change
from drift.metrics import daily_start_times, weekly_start_times
from drift.synthetic import generate_events


def synthetic_weekly_values(drift_minutes: float, noise_minutes: float) -> list[float]:
    events = generate_events(
        weeks=12,
        drift_minutes=drift_minutes,
        noise_minutes=noise_minutes,
        seed=7,
        start_date=date(2026, 1, 5),
    )
    daily = daily_start_times(events)
    weekly = weekly_start_times(daily)
    return list(weekly.values())


def test_detects_40_minute_synthetic_drift():
    result = detect_change(synthetic_weekly_values(40, 10))
    assert result is not None
    assert result["change"] >= 20


def test_stable_synthetic_weeks_with_noise_have_no_change():
    result = detect_change(synthetic_weekly_values(0, 10))
    assert result is None


def test_seven_weeks_with_same_value_have_no_change():
    assert detect_change([540] * 7) is None
