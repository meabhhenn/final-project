from datetime import datetime

from drift.metrics import daily_start_times


def test_start_time_uses_first_active_event_after_0400():
    events = [
        (datetime(2026, 1, 5, 3, 15), True),
        (datetime(2026, 1, 5, 9, 20), True),
        (datetime(2026, 1, 5, 10, 0), False),
        (datetime(2026, 1, 5, 8, 55), True),
    ]

    assert daily_start_times(events) == {datetime(2026, 1, 5).date(): 8 * 60 + 55}
