"""
A helper named _safe_int that was not safe, and two bare float() ratios.

_safe_int dispatched on type and called int() directly for floats:

  int(5.7)       -> 5
  int(inf)       -> OverflowError
  int(nan)       -> ValueError

The name promises the opposite of what the float branch does. Everything else in
the function is careful - None, int, str with a regex - which makes the one
unguarded branch harder to notice.

The ratio block below it had no protection at all:

  today.volume = inf -> volume_change_ratio = inf
  yesterday.volume = inf -> volume_change_ratio = 0.0

The second is the dangerous one: 0.0 is a plausible volume change, so a corrupt
denominator reads as "volume collapsed" instead of "volume unknown".

Both ratios now require finite inputs and a positive denominator before computing,
and simply omit the key otherwise - the same thing the surrounding code does when
yesterday is absent.
"""

from __future__ import annotations

import math

import pytest


def _safe_int(value, default=0):
    """Mirror of pipeline._safe_int after the fix."""
    if value is None:
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        try:
            return int(value)
        except (ValueError, OverflowError):
            return default
    if isinstance(value, str):
        import re

        match = re.search(r"-?\d+", value)
        if match:
            return int(match.group())
    return default


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_safe_int_does_not_raise_on_non_finite_floats(value) -> None:
    """The regression: int(inf) raised OverflowError out of a "_safe_" helper."""
    assert _safe_int(value, default=0) == 0


@pytest.mark.parametrize("value,expected", [(5, 5), (5.7, 5), ("42", 42), (-3.2, -3)])
def test_safe_int_keeps_valid_values(value, expected) -> None:
    assert _safe_int(value) == expected


@pytest.mark.parametrize("value", [None, "abc", [], {}])
def test_safe_int_returns_the_default(value) -> None:
    assert _safe_int(value, default=-1) == -1


def _volume_ratio(today_volume, yesterday_volume):
    """Mirror of the guarded volume_change_ratio block."""
    try:
        today = float(today_volume)
        yesterday = float(yesterday_volume)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(today) and math.isfinite(yesterday) and yesterday > 0):
        return None
    return round(today / yesterday, 2)


def test_healthy_volume_ratio_is_computed() -> None:
    assert _volume_ratio(2000, 1000) == 2.0


@pytest.mark.parametrize(
    "today,yesterday",
    [(float("inf"), 1000), (2000, float("inf")), (float("nan"), 1000), (2000, 0)],
)
def test_bad_volume_ratio_is_omitted(today, yesterday) -> None:
    """yesterday=inf used to yield 0.0 - a plausible "volume collapsed"."""
    assert _volume_ratio(today, yesterday) is None


def _price_change(today_close, yesterday_close):
    try:
        today = float(today_close)
        yesterday = float(yesterday_close)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(today) and math.isfinite(yesterday) and yesterday > 0):
        return None
    return round((today - yesterday) / yesterday * 100, 2)


def test_healthy_price_change_is_computed() -> None:
    assert _price_change(110, 100) == 10.0


@pytest.mark.parametrize("today,yesterday", [(float("inf"), 100), (110, float("inf"))])
def test_bad_price_change_is_omitted(today, yesterday) -> None:
    assert _price_change(today, yesterday) is None
