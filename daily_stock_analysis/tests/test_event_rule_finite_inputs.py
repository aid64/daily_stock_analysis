"""
A price alert with a nan threshold can never fire, and says nothing about it.

validate_event_alert_rule guarded four numeric fields with `<= 0` only:

  price, change_pct, multiplier, ttl_hours

nan passes all four comparisons, so measured before the fix every one of these
was accepted. The consequence is not a crash:

  rule.price = nan -> `current_price >= nan` is False forever

The alert silently never triggers. An operator who set up a price alert and saw
it validate would have no reason to look again.
"""

from __future__ import annotations

import pytest

from src.agent.events import validate_event_alert_rule


BASE = {"stock_code": "600519", "alert_type": "price_cross", "direction": "above"}


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_price_cross_rejects_non_finite_price(value) -> None:
    with pytest.raises(ValueError) as excinfo:
        validate_event_alert_rule(dict(BASE, price=value))
    assert "price" in str(excinfo.value)
    assert "finite" in str(excinfo.value)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_price_change_rejects_non_finite_change_pct(value) -> None:
    rule = {
        "stock_code": "600519", "alert_type": "price_change_percent",
        "direction": "up", "change_pct": value,
    }
    with pytest.raises(ValueError) as excinfo:
        validate_event_alert_rule(rule)
    assert "change_pct" in str(excinfo.value)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_volume_spike_rejects_non_finite_multiplier(value) -> None:
    rule = {"stock_code": "600519", "alert_type": "volume_spike", "multiplier": value}
    with pytest.raises(ValueError) as excinfo:
        validate_event_alert_rule(rule)
    assert "multiplier" in str(excinfo.value)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_non_finite_ttl_is_rejected(value) -> None:
    with pytest.raises(ValueError) as excinfo:
        validate_event_alert_rule(dict(BASE, price=10.0, ttl_hours=value))
    assert "ttl_hours" in str(excinfo.value)


def test_ordinary_rejections_still_fire() -> None:
    with pytest.raises(ValueError, match="price"):
        validate_event_alert_rule(dict(BASE, price=0))
    with pytest.raises(ValueError, match="price"):
        validate_event_alert_rule(dict(BASE, price=-1))


def test_valid_rule_still_passes() -> None:
    validate_event_alert_rule(dict(BASE, price=10.0))
    validate_event_alert_rule(dict(BASE, price=10.0, ttl_hours=24))
