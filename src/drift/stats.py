"""Basic robust statistics used by Drift.
"""

from collections.abc import Sequence


def median(values: Sequence[float]) -> float:
    """Return the median of a non-empty sequence of numeric values."""
    if values is None or len(values) == 0:
        raise ValueError("median of empty list")
    return sorted(values)[len(values) // 2] if len(values) % 2 == 1 else (
        sorted(values)[len(values) // 2 - 1] + sorted(values)[len(values) // 2]) / 2


def mad(values: Sequence[float]) -> float:
    """Return the median absolute deviation from the sequence median."""
    return median([abs(x - median(values)) for x in values])
