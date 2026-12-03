import pytest

from drift.stats import mad, median


def test_median_on_small_lists():
    assert median([1, 3, 5]) == 3
    assert median([1, 3, 5, 7]) == 4


def test_median_of_empty_list_raises_value_error():
    with pytest.raises(ValueError):
        median([])


def test_mad_on_small_lists():
    assert mad([1, 3, 5]) == 2
    assert mad([1, 3, 5, 7]) == 2
