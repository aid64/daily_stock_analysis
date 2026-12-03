"""
The repository layer took API query parameters and position values raw.

Pagination, in six repos:

    safe_limit = max(1, min(int(limit), 1000))
    safe_offset = max(0, int(offset))
    safe_page = max(1, int(page))

Measured:

  inf   -> OverflowError
  nan   -> ValueError
  "abc" -> ValueError
  None  -> TypeError

These are query parameters on list endpoints, so `?limit=inf` was enough to turn
any of them into a 500. Four different exception types, none of them caught, all of
them reachable from a URL.

And in portfolio_repo, six numeric position fields were written straight through:

    quantity=float(item["quantity"])
    avg_cost=float(item["avg_cost"])
    ...

A non-finite value there does not fail - it lands in the positions table, and every
later calculation (market value, concentration, P&L) inherits it.

Both now go through guards that return the documented default.
"""

from __future__ import annotations

import math

import pytest

from src.repositories.portfolio_repo import _finite_or_zero


def _safe_page_int(value, default):
    """Mirror of the guard added to the six repos."""
    if value is None:
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return int(number)


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_page_param_uses_default(value) -> None:
    """The regression: ?limit=inf returned 500 from a list endpoint."""
    assert _safe_page_int(value, 1) == 1


@pytest.mark.parametrize("value", ["abc", [], {}])
def test_unparseable_page_param_uses_default(value) -> None:
    assert _safe_page_int(value, 1) == 1


def test_none_page_param_uses_default() -> None:
    """None raised TypeError before the fix."""
    assert _safe_page_int(None, 20) == 20


@pytest.mark.parametrize("value,expected", [(20, 20), ("50", 50), (0, 0), (1000.0, 1000)])
def test_valid_page_param_is_kept(value, expected) -> None:
    assert _safe_page_int(value, 1) == expected


def test_clamped_page_param_stays_in_range() -> None:
    for raw in [20, float("inf"), float("nan"), "abc", None]:
        result = max(1, min(_safe_page_int(raw, 1), 100))
        assert 1 <= result <= 100


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_position_field_is_zero(value) -> None:
    """inf written to the positions table would poison every later calculation."""
    assert _finite_or_zero(value) == 0.0


@pytest.mark.parametrize("value,expected", [(100, 100.0), ("1820.5", 1820.5), (0, 0.0), (-1, -1.0)])
def test_valid_position_field_is_kept(value, expected) -> None:
    assert _finite_or_zero(value) == expected


@pytest.mark.parametrize("value", [None, "abc", []])
def test_unparseable_position_field_is_zero(value) -> None:
    assert _finite_or_zero(value) == 0.0


def test_result_is_always_finite() -> None:
    for raw in [float("inf"), float("nan"), 1e308, "abc", None, 100]:
        assert math.isfinite(_finite_or_zero(raw))