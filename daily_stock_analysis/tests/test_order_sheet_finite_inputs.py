"""
Order-sheet inputs must be finite or the whole sheet fails to build.

Measured before the fix:

  available_cash = nan   -> ValueError: cannot convert float NaN to integer
  target_positions = nan -> same
  current_positions = inf -> same
  abandon_pct = nan      -> an order was still generated

The abandon_pct case is the quiet one. nan * price is nan, so the abandon
threshold compares False forever: the order is emitted with a rule that can
never fire. Nothing warns, and the operator believes a safety net exists.

available_cash is downgraded to 0 (the account simply cannot afford anything)
rather than raising, because a nan snapshot is an upstream data fault and an
empty order sheet is a usable answer. Positions and the abandon ratio are
programming inputs, so they raise.
"""

from __future__ import annotations

from datetime import date

import pytest

from src.services.order_sheet_service import generate_order_sheet


def _sheet(**overrides):
    kwargs = dict(
        trade_date=date(2026, 1, 5),
        current_positions={},
        target_positions={"AAA.SH": 100},
        t1_close_prices={"AAA.SH": 10.0},
        available_cash=10000.0,
    )
    kwargs.update(overrides)
    return generate_order_sheet(**kwargs)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_nan_cash_yields_an_empty_sheet_not_a_crash(value) -> None:
    sheet = _sheet(available_cash=value)
    assert len(sheet.orders or []) == 0
    assert len(sheet.holds or []) == 1


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_target_quantity_is_rejected(value) -> None:
    with pytest.raises(ValueError) as excinfo:
        _sheet(target_positions={"AAA.SH": value})
    assert "target_positions" in str(excinfo.value)
    assert "AAA.SH" in str(excinfo.value)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_non_finite_current_quantity_is_rejected(value) -> None:
    with pytest.raises(ValueError) as excinfo:
        _sheet(current_positions={"AAA.SH": value}, target_positions={"AAA.SH": 0})
    assert "current_positions" in str(excinfo.value)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -0.1])
def test_invalid_abandon_pct_is_rejected(value) -> None:
    with pytest.raises(ValueError) as excinfo:
        _sheet(abandon_pct=value)
    assert "abandon_pct" in str(excinfo.value)


def test_valid_inputs_still_produce_an_order() -> None:
    sheet = _sheet()
    assert len(sheet.orders or []) == 1
    assert sheet.orders[0].symbol == "AAA.SH"
