from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, Sequence


@dataclass(frozen=True, slots=True)
class GateResult:
    passed: bool
    detail: str


@dataclass(frozen=True, slots=True)
class DetectionResult:
    metric_id: str
    direction: str
    reference_value: float
    current_value: float
    gates: dict[str, GateResult]
    detected: bool


def median_absolute_deviation(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    center = statistics.median(values)
    return statistics.median(abs(value - center) for value in values)


def theil_sen(values: Sequence[float]) -> tuple[float, tuple[float, float]]:
    slopes = [
        (right_value - left_value) / (right_index - left_index)
        for (left_index, left_value), (right_index, right_value) in combinations(
            enumerate(values), 2
        )
    ]
    if not slopes:
        return 0.0, (0.0, 0.0)
    slopes.sort()
    estimate = statistics.median(slopes)
    count = len(values)
    variance = count * (count - 1) * (2 * count + 5) / 18
    offset = 1.96 * math.sqrt(variance) / 2
    low_index = max(0, math.floor((len(slopes) - offset) / 2))
    high_index = min(len(slopes) - 1, math.ceil((len(slopes) + offset) / 2))
    return estimate, (slopes[low_index], slopes[high_index])


def mann_kendall_p_value(values: Sequence[float]) -> float:
    """Two-sided Mann-Kendall p-value with a lag-1 autocorrelation adjustment."""
    count = len(values)
    if count < 3:
        return 1.0
    score = sum(
        (right > left) - (right < left)
        for left, right in combinations(values, 2)
    )
    frequencies: dict[float, int] = {}
    for value in values:
        frequencies[value] = frequencies.get(value, 0) + 1
    tie_correction = sum(size * (size - 1) * (2 * size + 5) for size in frequencies.values())
    variance = (count * (count - 1) * (2 * count + 5) - tie_correction) / 18
    if variance <= 0 or score == 0:
        return 1.0

    slope, _ = theil_sen(values)
    intercept = statistics.mean(
        value - slope * index for index, value in enumerate(values)
    )
    residuals = [
        value - (intercept + slope * index) for index, value in enumerate(values)
    ]
    residual_mean = statistics.mean(residuals)
    centered = [value - residual_mean for value in residuals]
    denominator = sum(value * value for value in centered)
    rho = (
        sum(centered[index] * centered[index - 1] for index in range(1, count)) / denominator
        if denominator
        else 0.0
    )
    correlation_limit = 1.96 / math.sqrt(count - 1)
    effective_factor = (
        min(1.0, max(0.1, (1 - rho) / (1 + rho)))
        if abs(rho) > correlation_limit
        else 1.0
    )
    adjusted_variance = variance / effective_factor
    z = (score - (1 if score > 0 else -1)) / math.sqrt(adjusted_variance)
    return math.erfc(abs(z) / math.sqrt(2))


def evaluate_metric(
    metric_id: str,
    reference: Sequence[float],
    current: Sequence[float],
    *,
    size_multiplier: float,
    min_change: float,
    trend_window: int,
    alpha: float,
    min_valid_weeks: int,
    persistence_weeks: int,
    consistency_share: float,
) -> DetectionResult:
    reference_value = statistics.median(reference) if reference else 0.0
    current_value = statistics.median(current) if current else 0.0
    difference = current_value - reference_value
    direction = "increase" if difference >= 0 else "decrease"

    data_passed = len(reference) >= min_valid_weeks and len(current) >= min_valid_weeks
    data_gate = GateResult(
        data_passed,
        f"reference={len(reference)}, current={len(current)} valid weeks",
    )

    trend_values = list(reference) + list(current)
    if len(trend_values) >= trend_window:
        slope, interval = theil_sen(trend_values)
        trend_passed = interval[0] > 0 or interval[1] < 0
        trend_passed = trend_passed and mann_kendall_p_value(trend_values) < alpha
        trend_detail = (
            f"slope={slope:.4g}, 95% CI=({interval[0]:.4g}, {interval[1]:.4g}), "
            f"Mann-Kendall p={mann_kendall_p_value(trend_values):.4g}"
        )
    else:
        trend_passed = False
        trend_detail = f"{len(trend_values)} values; need {trend_window}"
    trend_gate = GateResult(trend_passed, trend_detail)

    spread = median_absolute_deviation(reference)
    size_passed = abs(difference) >= size_multiplier * spread and abs(difference) >= min_change
    size_gate = GateResult(
        size_passed,
        f"change={abs(difference):.4g}, required={max(size_multiplier * spread, min_change):.4g}",
    )

    tail = list(current[-persistence_weeks:])
    consistent_count = sum(
        1 for value in tail if (value - reference_value) * difference > 0
    )
    share = consistent_count / len(tail) if tail else 0.0
    persistence_passed = len(tail) >= persistence_weeks and share >= consistency_share
    persistence_gate = GateResult(
        persistence_passed,
        f"{consistent_count}/{len(tail)} weeks on the same side of reference",
    )

    gates = {"G1": trend_gate, "G2": size_gate, "G3": persistence_gate, "G4": data_gate}
    return DetectionResult(
        metric_id=metric_id,
        direction=direction,
        reference_value=reference_value,
        current_value=current_value,
        gates=gates,
        detected=all(gate.passed for gate in gates.values()),
    )


def evaluate_all(
    weekly_values: dict[str, Sequence[float | None]],
    *,
    reference_window: int,
    gap_weeks: int,
    current_window: int,
    trend_window: int,
    alpha: float,
    size_multiplier: float,
    min_valid_weeks: int,
    persistence_weeks: int,
    consistency_share: float,
    min_changes: dict[str, float] | None = None,
) -> list[DetectionResult]:
    results: list[DetectionResult] = []
    for metric_id, values in weekly_values.items():
        current_period = list(values[-current_window:])
        reference_end = max(0, len(values) - current_window - gap_weeks)
        reference_period = list(
            values[max(0, reference_end - reference_window) : reference_end]
        )
        current = [value for value in current_period if value is not None]
        reference = [value for value in reference_period if value is not None]
        results.append(
            evaluate_metric(
                metric_id,
                reference,
                current,
                size_multiplier=size_multiplier,
                min_change=(min_changes or {}).get(metric_id, 0.0),
                trend_window=trend_window,
                alpha=alpha,
                min_valid_weeks=min_valid_weeks,
                persistence_weeks=persistence_weeks,
                consistency_share=consistency_share,
            )
        )
    return results
