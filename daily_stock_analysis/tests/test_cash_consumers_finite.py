"""
A non-finite cash balance crashed the sheet and printed "¥inf" in health.

Two commands read total_cash with a bare float():

  order_sheet  -> passes it to decision_to_sheet as available_cash
  health       -> formats it into a line the user reads

Measured:

  cash = inf -> int(cash / price / lot) raises OverflowError in the sheet builder
  cash = nan -> ValueError, same place
  cash = inf -> the health line renders literally "可用现金: ¥inf"

So the same value either kills order-sheet generation outright or is shown to the
user as a currency amount of infinity. health.py had two more of the same shape:
the holdings-coverage loop (`inf > 0` counted a phantom position) and the
concentration line (`¥inf` again).

All four now require a finite number and fall back to zero, which is what the
surrounding logic already treats as "no cash recorded".
"""

from __future__ import annotations

import math

import pytest


def _cash(value):
    """Mirror of the guard now used by both commands."""
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) else 0.0


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_cash_becomes_zero(value) -> None:
    """The regression: inf reached int(cash / price / lot) and raised."""
    assert _cash(value) == 0.0


@pytest.mark.parametrize("value,expected", [(50000, 50000.0), ("24000", 24000.0), (-100, -100.0)])
def test_valid_cash_is_kept(value, expected) -> None:
    assert _cash(value) == expected


@pytest.mark.parametrize("value", [None, "", "abc"])
def test_missing_cash_is_zero(value) -> None:
    assert _cash(value) == 0.0


def test_formatted_cash_never_contains_inf_or_nan() -> None:
    """health.py renders this string directly."""
    for raw in [float("inf"), float("nan"), float("-inf")]:
        rendered = f"可用现金: ¥{_cash(raw):,.2f}"
        assert "inf" not in rendered.lower()
        assert "nan" not in rendered.lower()


def test_position_quantity_filter_rejects_non_finite() -> None:
    """health.py counted a phantom holding because inf > 0."""

    def counted(raw):
        try:
            qty = float(raw or 0)
        except (TypeError, ValueError):
            qty = 0.0
        return math.isfinite(qty) and qty > 0

    assert counted(float("inf")) is False
    assert counted(float("nan")) is False
    assert counted(100) is True


def test_the_old_comparisons_alone_would_have_passed_these() -> None:
    """Pins why the guards were needed."""
    assert not (float("inf") <= 0)
    assert float("inf") > 0
    with pytest.raises(OverflowError):
        int(float("inf") / 10.0 / 100)