"""
inf and nan must behave like "no quote", not like a price.

apply_budget_gate read `float(prices.get(symbol) or 0)` and checked `<= 0`.
Both halves miss inf: `inf or 0` is inf, and `inf <= 0` is False. The value then
went into `buy_value = (target - current) * inf`, which is inf, which tripped the
budget check, and `int(remaining_budget / inf / lot)` came out 0 - so the target
was pushed back to current and dropped from result.targets.

Measured, before the fix:

  price = 12.5 -> {"600519": 1000}
  price = 0    -> {"600519": 1000}
  price = nan  -> {"600519": 1000}
  price = inf  -> {}              <- the only input that silently removes a target

compose_account_decision had the same shape on cash, quantity and last_price.

All of them now route through _finite_price, which maps non-finite to 0 - the
existing "no valid quote" semantics - so all four inputs agree.
"""

from __future__ import annotations

import pytest

from src.services.portfolio_compositor import (
    ComposeResult,
    _finite_price,
    apply_budget_gate,
    compose_account_decision,
)


class _Sizer:
    class config:
        max_position_pct = 20.0
        max_total_exposure_pct = 95.0


def _gate(prices):
    result = ComposeResult()
    result.targets = {"600519": 1000}
    result.notes = []
    return apply_budget_gate(
        result, current_positions={}, prices=prices,
        account_equity=100000.0, sizer=_Sizer(),
    )


@pytest.mark.parametrize("value", [float("inf"), float("nan"), 0.0])
def test_invalid_price_keeps_the_target(value) -> None:
    """All three invalid shapes must agree - inf used to be the odd one out."""
    result = _gate({"600519": value})
    assert result.targets == {"600519": 1000}


def test_valid_price_keeps_the_target() -> None:
    assert _gate({"600519": 12.5}).targets == {"600519": 1000}


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_finite_price_maps_non_finite_to_zero(value) -> None:
    assert _finite_price(value) == 0.0


@pytest.mark.parametrize("value,expected", [(12.5, 12.5), ("3.5", 3.5), (0, 0.0), (None, 0.0)])
def test_finite_price_keeps_real_numbers(value, expected) -> None:
    assert _finite_price(value) == expected


@pytest.mark.parametrize("cash", [float("inf"), float("nan")])
def test_non_finite_cash_does_not_produce_nan_weights(cash) -> None:
    snapshot = {
        "total_cash": cash,
        "accounts": [{"positions": [
            {"symbol": "600519", "quantity": 100, "last_price": 12.5, "avg_cost": 10.0},
        ]}],
    }
    decision = compose_account_decision(snapshot=snapshot, rules={}, include_e2=False)
    for position in decision.positions:
        assert position.weight_pct == position.weight_pct  # not nan
        assert position.weight_pct >= 0


@pytest.mark.parametrize("price", [float("inf"), float("nan")])
def test_non_finite_position_price_falls_back_to_no_quote(price) -> None:
    snapshot = {
        "total_cash": 100000.0,
        "accounts": [{"positions": [
            {"symbol": "600519", "quantity": 100, "last_price": price, "avg_cost": 10.0},
        ]}],
    }
    decision = compose_account_decision(snapshot=snapshot, rules={}, include_e2=False)
    position = decision.positions[0]
    assert position.weight_pct == 0.0
    assert "无有效报价" in position.rule_state
