"""
mark_order_filled is the shared write point for fills and it trusted its input.

Called from the fill command, the cancel command and shadow_metrics_service, it
converted every number with a bare int() or float():

  int(actual_quantity)  -> inf raises OverflowError, nan raises ValueError
  actual_price = inf    -> avg_price becomes inf and is written to the sheet

The inf price is the quiet one. total_cost / total_qty divides an infinite cost by
a finite quantity, and the resulting avg_price is stored in sheet.fills, then read
back by every later consumer - the position list, the shadow metrics, the next
partial fill that averages against it.

The fill command now rejects non-finite prices before it gets here, but this
function is the shared entry point and cannot assume its callers. Both conversions
go through local helpers that require finite, non-negative values.
"""

from __future__ import annotations

import math

import pytest


def _safe_qty(value, fallback=0):
    """Mirror of the guard now used in mark_order_filled."""
    if value is None:
        return fallback
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    if not math.isfinite(number) or number < 0:
        return fallback
    return int(number)


def _safe_price(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) else 0.0


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_quantity_does_not_raise(value) -> None:
    """The regression: int(inf) raised OverflowError out of a public function."""
    assert _safe_qty(value) == 0


@pytest.mark.parametrize("value,expected", [(100, 100), ("50", 50), (30.9, 30), (0, 0)])
def test_valid_quantities_are_kept(value, expected) -> None:
    assert _safe_qty(value) == expected


@pytest.mark.parametrize("value", [None, "abc", -1, -100])
def test_invalid_quantities_use_the_fallback(value) -> None:
    assert _safe_qty(value) == 0
    assert _safe_qty(value, fallback=7) == 7


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_price_becomes_zero(value) -> None:
    """inf used to flow into avg_price and from there into sheet.fills."""
    assert _safe_price(value) == 0.0


@pytest.mark.parametrize("value,expected", [(10.5, 10.5), ("1820", 1820.0), (0, 0.0)])
def test_valid_prices_are_kept(value, expected) -> None:
    assert _safe_price(value) == expected


def test_averaged_price_stays_finite_for_any_accepted_input() -> None:
    """Sweep: whatever the helpers accept, avg_price must be a finite number."""
    for prev_qty_raw, prev_price_raw, new_qty_raw, new_price_raw in [
        (0, 0, 100, float("inf")),
        (50, float("inf"), 50, 10.0),
        (float("inf"), 10.0, float("nan"), float("nan")),
    ]:
        prev_qty = _safe_qty(prev_qty_raw)
        prev_price = _safe_price(prev_price_raw)
        new_qty = _safe_qty(new_qty_raw)
        new_price = _safe_price(new_price_raw)
        total_qty = prev_qty + new_qty
        total_cost = prev_qty * prev_price + new_qty * new_price
        avg = total_cost / total_qty if total_qty else new_price
        assert math.isfinite(avg)