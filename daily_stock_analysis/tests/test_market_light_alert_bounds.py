"""
A nan min_drop validates and then makes the alert unreachable.

Two paths in market_light_alerts accepted it:

  normalize_market_alert_parameters -> _positive_float, which checked
    `number <= 0`. nan <= 0 is False, so nan passed.
  _threshold -> bypassed _positive_float entirely and called float() directly,
    so a rule already persisted with nan/inf never got validated again.

Consequence: `drop >= nan` is False forever. The rule validates, saves, and can
never fire - the same silent failure as the event-rule round, in a different
module.
"""

from __future__ import annotations

import pytest

from src.services.market_light_alerts import (
    MarketLightAlert,
    _positive_float,
    _threshold,
    normalize_market_alert_parameters,
)

DROP_TYPE = "market_light_score_drop"


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_min_drop_is_rejected(value) -> None:
    with pytest.raises(ValueError) as excinfo:
        normalize_market_alert_parameters(DROP_TYPE, {"min_drop": value})
    assert "min_drop" in str(excinfo.value)
    assert "finite" in str(excinfo.value)


@pytest.mark.parametrize("value", [0, -1, -0.5])
def test_non_positive_min_drop_keeps_its_message(value) -> None:
    with pytest.raises(ValueError, match="must be > 0"):
        normalize_market_alert_parameters(DROP_TYPE, {"min_drop": value})


def test_unparseable_min_drop_still_reports_the_value() -> None:
    with pytest.raises(ValueError) as excinfo:
        normalize_market_alert_parameters(DROP_TYPE, {"min_drop": "abc"})
    assert "invalid min_drop" in str(excinfo.value)


def test_valid_min_drop_is_preserved() -> None:
    assert normalize_market_alert_parameters(DROP_TYPE, {"min_drop": 3.5}) == {
        "min_drop": 3.5
    }


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_threshold_rejects_non_finite_on_a_persisted_rule(value) -> None:
    """Old rows may already hold nan; reading them back must not stay silent."""
    rule = MarketLightAlert(
        target_scope="market",
        target="cn",
        alert_type=DROP_TYPE,
        parameters={"min_drop": value},
    )
    with pytest.raises(ValueError) as excinfo:
        _threshold(rule)
    assert "min_drop" in str(excinfo.value)


def test_positive_float_accepts_a_real_number() -> None:
    assert _positive_float("2.5", "x") == 2.5
