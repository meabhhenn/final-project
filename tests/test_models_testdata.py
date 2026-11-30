from __future__ import annotations

import unittest
from datetime import datetime, timezone

from drift.models import EventKind, TelemetryEvent
from drift.testdata import (
    InjectedChange,
    SyntheticConfig,
    generate_synthetic_events,
    run_simulation,
    synthetic_weekly_values,
)


class EventTests(unittest.TestCase):
    def test_event_round_trip(self) -> None:
        event = TelemetryEvent(
            timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
            active=True,
            app_name="Editor",
            movement_amount=4.5,
            click_count=2,
        )
        self.assertEqual(TelemetryEvent.from_record(event.to_record()), event)

    def test_naive_timestamp_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            TelemetryEvent(timestamp=datetime(2026, 1, 1))

    def test_tag_event_requires_a_tag(self) -> None:
        with self.assertRaisesRegex(ValueError, "require a tag"):
            TelemetryEvent(timestamp=datetime.now(timezone.utc), kind=EventKind.TAG)


class SyntheticDataTests(unittest.TestCase):
    def test_generation_is_deterministic_and_skips_missing_days(self) -> None:
        config = SyntheticConfig(months=1, seed=7)
        today = datetime(2026, 1, 31, tzinfo=timezone.utc).date()
        first = list(generate_synthetic_events(config, today=today))
        second = list(generate_synthetic_events(config, today=today))
        self.assertEqual(first, second)
        self.assertTrue(first)

    def test_injected_gradual_drift_is_detected(self) -> None:
        config = SyntheticConfig(
            months=12,
            seed=3,
            changes=(InjectedChange("M1", "gradual_drift", 180, 44, 8),),
        )
        results, values = run_simulation(
            config,
            today=datetime(2026, 11, 30, tzinfo=timezone.utc).date(),
        )
        self.assertIn("M1", values)
        m1 = next(result for result in results if result.metric_id == "M1")
        self.assertTrue(m1.detected, {name: gate.detail for name, gate in m1.gates.items()})

    def test_tagged_week_is_excluded_from_weekly_values(self) -> None:
        config = SyntheticConfig(months=1, tagged_days=frozenset({datetime(2026, 1, 15).date()}))
        values = synthetic_weekly_values(
            config,
            today=datetime(2026, 1, 31, tzinfo=timezone.utc).date(),
        )
        self.assertIsNone(values["M1"][2])


if __name__ == "__main__":
    unittest.main()
