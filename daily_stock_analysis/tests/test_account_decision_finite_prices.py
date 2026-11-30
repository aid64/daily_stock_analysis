"""
An infinite price must not become a stop-loss level or a "not enough cash" note.

Both sites read `float(x or 0)` and then checked `<= 0`. That combination looks
like a complete guard and is not:

  float(inf) or 0  -> inf    (inf is truthy, `or 0` never fires)
  inf <= 0         -> False  (the range check never fires)

So load_price_rules let a price_cross rule with price=inf into the stop_loss /
take_profit list - the trigger level for that symbol became infinity. And
_reference_execution_line accepted close=inf, then int(cash / inf / lot) became 0,
so the user was told "现金不足一手" - a confident, specific, wrong explanation for
what is actually a corrupt quote.

Both now require isfinite, the only check that covers inf.
"""

from __future__ import annotations

import pytest

from src.services.account_decision_service import (
    _reference_execution_line,
    load_price_rules,
)


@pytest.mark.parametrize("value", ["inf", "Infinity", "-inf", float("inf")])
def test_infinite_rule_price_is_dropped(monkeypatch, value) -> None:
    import src.config as src_config
    """A rule at price=inf must not create a level at infinity."""
    payload = (
        '[{"alert_type": "price_cross", "stock_code": "600519",'
        ' "direction": "below", "price": ' + str(value) + '}]'
    )

    class _Cfg:
        agent_event_alert_rules_json = payload

    monkeypatch.setattr(
        src_config.Config, "get_instance", classmethod(lambda cls: _Cfg()),
    )
    rules = load_price_rules()
    assert rules == {} or all(not bucket for bucket in rules.values())


def test_finite_rule_price_is_kept(monkeypatch) -> None:
    import src.config as src_config
    class _Cfg:
        agent_event_alert_rules_json = (
            '[{"alert_type": "price_cross", "stock_code": "600519",'
            ' "direction": "below", "price": 12.5}]'
        )

    monkeypatch.setattr(
        src_config.Config, "get_instance", classmethod(lambda cls: _Cfg()),
    )
    rules = load_price_rules()
    assert rules["600519"]["stop_loss"] == [12.5]


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_infinite_close_yields_no_hint(value) -> None:
    line = _reference_execution_line({"symbol": "600519", "close": value}, cash=100000.0)
    assert line == ""


def test_infinite_close_never_claims_insufficient_cash() -> None:
    """The specific wrong answer this fix removes."""
    line = _reference_execution_line({"symbol": "600519", "close": float("inf")},
                                     cash=100000.0)
    assert "现金不足" not in line


def test_normal_close_still_produces_a_hint() -> None:
    line = _reference_execution_line({"symbol": "600519", "close": 12.5}, cash=100000.0)
    assert "12.5" in line
