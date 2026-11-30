from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Parameters:
    sample_interval: int = 1
    idle_after: int = 5 * 60
    min_rest_gap: int = 4 * 60 * 60
    fallback_cutoff_hour: int = 4
    rest_day_ratio: float = 0.5
    break_length: int = 10 * 60
    focus_length: int = 25 * 60
    late_night_start_hour: int = 23
    late_night_end_hour: int = 4
    coverage_threshold: float = 0.70
    min_valid_days: int = 3
    trend_window: int = 10
    alpha: float = 0.05
    size_multiplier: float = 2.5
    size_multiplier_min: float = 1.5
    reference_window: int = 6
    gap_weeks: int = 0
    current_window: int = 4
    persistence_weeks: int = 4
    consistency_share: float = 0.75
    min_valid_weeks: int = 3
    ewma_lambda: float = 0.2
    shift_multiplier: float = 3.0
    shift_days: int = 5
    max_observations: int = 2
    return_threshold: float = 1.0
    new_normal_weeks: int = 8
    lookback_months: int = 6
    gap_threshold: int = 2
    gap_window_days: int = 7
    adjust_step: float = 0.25

    def __post_init__(self) -> None:
        if self.sample_interval < 1:
            raise ValueError("sample_interval must be at least one second")
        if not 0 <= self.coverage_threshold <= 1:
            raise ValueError("coverage_threshold must be between 0 and 1")
        if not 0 < self.alpha < 1:
            raise ValueError("alpha must be between 0 and 1")
        if not 0 <= self.consistency_share <= 1:
            raise ValueError("consistency_share must be between 0 and 1")
        if self.fallback_cutoff_hour not in range(24):
            raise ValueError("fallback_cutoff_hour must be in 0..23")


def data_directory() -> Path:
    return Path.home() / "Library" / "Application Support" / "Drift"


def database_path(*, test_data: bool = False) -> Path:
    filename = "test-data.sqlite3" if test_data else "drift.sqlite3"
    return data_directory() / filename


DEFAULT_PARAMETERS = Parameters()
