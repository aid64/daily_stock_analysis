"""
_normalize_history_days exists to absorb whatever the LLM sends.

It already handled None, bool, "abc", lists, dicts, nan, negatives and over-max by
falling back or clamping with a warning. float("inf") slipped through: int(inf)
raises OverflowError, which was not in the except clause, so the whole tool call
died instead of using the default window.

Measured before:

  inf   -> OverflowError: cannot convert float infinity to integer
  -inf  -> OverflowError
  nan   -> 60 (already fine, because int(nan) raises ValueError)
"""

from __future__ import annotations

import pytest

from src.agent.tools.data_tools import (
    _DAILY_HISTORY_DEFAULT_DAYS,
    _DAILY_HISTORY_MAX_DAYS,
    _normalize_history_days,
)


@pytest.mark.parametrize("value", [float("inf"), float("-inf")])
def test_infinity_falls_back_instead_of_raising(value) -> None:
    days, metadata = _normalize_history_days(value)
    assert days == _DAILY_HISTORY_DEFAULT_DAYS
    assert "warning" in metadata


@pytest.mark.parametrize("value", [None, "abc", True, False, [1], {"a": 1}, float("nan")])
def test_invalid_values_use_the_default(value) -> None:
    days, metadata = _normalize_history_days(value)
    assert days == _DAILY_HISTORY_DEFAULT_DAYS
    assert "warning" in metadata


@pytest.mark.parametrize("value,expected", [(60, 60), ("30", 30), (1, 1), (365, 365)])
def test_valid_values_pass_through(value, expected) -> None:
    days, metadata = _normalize_history_days(value)
    assert days == expected
    assert metadata == {}


@pytest.mark.parametrize("value", [0, -5, -1000])
def test_low_values_clamp_to_one(value) -> None:
    days, metadata = _normalize_history_days(value)
    assert days == 1
    assert "warning" in metadata


def test_high_values_clamp_to_max() -> None:
    days, metadata = _normalize_history_days(100000)
    assert days == _DAILY_HISTORY_MAX_DAYS
    assert "truncated" in metadata["warning"]


def test_metadata_records_what_was_asked_for() -> None:
    days, metadata = _normalize_history_days(100000)
    assert metadata["requested_days"] == 100000
    assert metadata["effective_days"] == days


def test_no_input_can_raise() -> None:
    # The whole point: LLM-supplied arguments are untrusted.
    for value in (
        None, True, False, 0, -1, 10 ** 9, 1.9, "abc", "30", float("inf"),
        float("-inf"), float("nan"), [1], {"a": 1}, object(), b"bytes",
    ):
        days, _metadata = _normalize_history_days(value)
        assert isinstance(days, int)
        assert 1 <= days <= _DAILY_HISTORY_MAX_DAYS
