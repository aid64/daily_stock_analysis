"""
One inf in the cash balance used to erase every position suggestion.

build_target_position_caps is wrapped in a broad try/except that logs a warning
and returns an empty mapping - documented behaviour, so a sizing failure never
takes down the main flow. The problem was that a single non-finite number got
there:

  cash = inf        -> equity = inf
  last_price = inf  -> equity = inf

and the position sizer then called int() on the result, raising OverflowError or
ValueError. The outer handler caught it, logged one line, and returned {}.

Measured before the fix, three of four inputs produced an empty mapping:

  healthy      -> equity 101250.0, qty 405
  cash=inf     -> {}
  cash=nan     -> {}
  price=inf    -> {}

So the failure mode was not a wrong number the user could question - it was the
complete absence of position sizing for the whole account, with the only trace a
warning in a log the user never reads.

All monetary reads now route through _finite_or_zero / _finite_or_none, so an
unusable cash balance counts as 0 and an unusable price falls back to avg_cost -
both existing "no value" semantics in this module.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

import src.services.portfolio_analysis_context as context


def _snapshot(cash, last_price):
    return {"accounts": [{"account_id": 1, "total_cash": cash, "positions": [{
        "symbol": "600519",
        "quantity": 100,
        "last_price": last_price,
        "avg_cost": 10.0,
    }]}]}


class _Service:
    def __init__(self, snapshot):
        self._snapshot = snapshot

    def get_portfolio_snapshot(self, **kwargs):
        return self._snapshot

    def _normalize_symbol_for_position(self, symbol):
        return symbol


def _caps(cash, last_price):
    snapshot = _snapshot(cash, last_price)
    with patch.object(context, "_service", lambda: _Service(snapshot)):
        return context.build_target_position_caps(include_realtime=False)


def test_healthy_inputs_produce_caps() -> None:
    caps = _caps(100000.0, 12.5)
    assert "600519" in caps
    assert caps["600519"]["equity"] > 0
    assert caps["600519"]["target_quantity"] > 0


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_cash_still_produces_caps(value) -> None:
    """The regression: this returned {} and the account had no sizing at all."""
    caps = _caps(value, 12.5)
    assert "600519" in caps, "position sizing must survive a corrupt cash balance"
    assert caps["600519"]["target_quantity"] >= 0


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_price_falls_back_to_avg_cost(value) -> None:
    caps = _caps(100000.0, value)
    assert "600519" in caps
    assert caps["600519"]["price_fallback"] is True


def test_caps_never_contain_non_finite_numbers() -> None:
    import math

    for cash, price in [
        (float("inf"), 12.5),
        (100000.0, float("inf")),
        (float("nan"), float("nan")),
    ]:
        caps = _caps(cash, price)
        for symbol, payload in caps.items():
            for key in ("equity", "target_value", "target_pct", "entry_price"):
                value = payload.get(key)
                if isinstance(value, (int, float)):
                    assert math.isfinite(value), f"{symbol}.{key} was {value}"
