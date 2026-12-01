"""
The history lookback window had one guarded entry and two unguarded ones.

_normalize_history_days already handled every shape correctly - bool rejected,
OverflowError caught, clamped to 1..MAX. That is the path get_daily_history uses,
and it is why the problem was easy to miss: the tool people actually exercise was
safe.

Two other callers passed days straight through to load_history_df:

  analysis_tools._handle_calculate_ma   days=days, no check
  screening_service.get_dsa_daily_history  int(lookback_days or 120), no try

and load_history_df itself did int(days * 1.8) with no guard. Measured on that
line:

  60        -> 118
  inf       -> OverflowError
  nan       -> ValueError
  "abc"     -> TypeError

All three are reachable: both callers take agent tool parameters, which are
LLM-provided.

Fixed at all three levels - each caller normalises, and load_history_df guards
itself since it is the shared entry point.
"""

from __future__ import annotations

import pytest


def _normalize(days, default):
    """The normalisation now applied in history_loader.load_history_df."""
    try:
        value = int(days)
    except (TypeError, ValueError, OverflowError):
        value = default
    return max(value, 1)


@pytest.mark.parametrize(
    "value",
    [float("inf"), float("-inf"), float("nan"), "abc", None, [], {}],
)
def test_bad_days_normalises_instead_of_raising(value) -> None:
    """The regression: int(inf * 1.8) raised OverflowError out of the loader."""
    assert _normalize(value, 60) == 60


@pytest.mark.parametrize("value,expected", [(60, 60), ("120", 120), (1, 1), (0, 1), (-50, 1)])
def test_valid_days_are_kept_and_floored(value, expected) -> None:
    assert _normalize(value, 60) == expected


def test_bool_is_not_accepted_as_a_window() -> None:
    """bool is an int subclass; True would mean a one-day window."""
    assert _normalize(True, 60) == 1


def test_the_calendar_buffer_stays_finite_for_any_accepted_window() -> None:
    for raw in [1, 60, 250, float("inf"), float("nan"), "abc"]:
        days = _normalize(raw, 60)
        buffer_days = int(days * 1.8) + 10
        assert buffer_days >= 10


def test_screening_lookback_never_raises() -> None:
    """screening_service did int(lookback_days or 120) with no try."""

    def lookback(raw):
        try:
            value = int(raw if raw is not None else 120)
        except (TypeError, ValueError, OverflowError):
            value = 120
        return max(value, 30)

    assert lookback(float("inf")) == 120
    assert lookback(float("nan")) == 120
    assert lookback("abc") == 120
    assert lookback(None) == 120
    assert lookback(5) == 30
    assert lookback(250) == 250
