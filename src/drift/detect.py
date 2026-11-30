"""Stage 1 change detection.

The project owner will implement the reference/current comparison and gates.
"""

from collections.abc import Sequence


def detect_change(weekly_values: Sequence[float]) -> dict[str, float] | None:
    """Return reference, current, and change values when the change qualifies."""
    raise NotImplementedError
