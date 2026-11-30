"""Basic robust statistics used by Drift.

The project owner will implement these functions.
"""

from collections.abc import Sequence


def median(values: Sequence[float]) -> float:
    """Return the median of a non-empty sequence of numeric values."""
    raise NotImplementedError


def mad(values: Sequence[float]) -> float:
    """Return the median absolute deviation from the sequence median."""
    raise NotImplementedError
