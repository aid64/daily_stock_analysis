"""
Portfolio alert evaluation must treat an unmeasurable value as unknown, not zero.

Three sites:

  _threshold returned float(value) unchanged, so a configured threshold of inf
  or nan made every comparison False - the alert could never fire and nothing
  said so.

  _evaluate_concentration read top_weight_pct directly. Now that the risk service
  reports valuation_usable, a false value means the 0% is "cannot compute", not
  "not concentrated" - reading it as 0 repeated the exact mistake the previous
  round removed one layer down.

  _evaluate_drawdown read max_drawdown_pct directly, so inf reached
  observed_value and flipped status to triggered, and nan made every comparison
  False.

Fixing them exposed a fourth: the message f-strings formatted observed with :.2f,
so a None observed raised TypeError. Caught by the probe, fixed alongside.
"""

from __future__ import annotations

import pytest

from src.services.portfolio_alerts import (
    PortfolioRiskAlert,
    _evaluate_concentration,
    _evaluate_drawdown,
    _threshold,
)


class _Rule:
    metadata = {"persisted_rule_id": 1}
    alert_type = "risk"
    parameters = {}


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_threshold_is_treated_as_unset(value) -> None:
    assert _threshold({"thresholds": {"x": value}}, "x") is None


@pytest.mark.parametrize("value,expected", [(35.0, 35.0), ("12.5", 12.5), (0, 0.0)])
def test_finite_threshold_is_preserved(value, expected) -> None:
    assert _threshold({"thresholds": {"x": value}}, "x") == expected


def test_missing_threshold_is_none() -> None:
    assert _threshold({}, "x") is None
    assert _threshold({"thresholds": {"x": "abc"}}, "x") is None


def test_concentration_reports_none_when_valuation_unusable() -> None:
    """The distinction: 0% because safe vs 0% because unknown."""
    report = {
        "concentration": {
            "top_weight_pct": 0.0, "alert": False, "valuation_usable": False,
        },
        "thresholds": {"concentration_alert_pct": 35.0},
    }
    result = _evaluate_concentration(_Rule(), report)
    assert result["observed_value"] is None
    assert result["status"] == "not_triggered"


def test_concentration_reports_the_real_weight_when_usable() -> None:
    report = {
        "concentration": {
            "top_weight_pct": 50.0, "alert": True, "valuation_usable": True,
        },
        "thresholds": {"concentration_alert_pct": 35.0},
    }
    result = _evaluate_concentration(_Rule(), report)
    assert result["observed_value"] == 50.0
    assert result["status"] == "triggered"


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_drawdown_reports_none_for_non_finite(value) -> None:
    report = {
        "drawdown": {"max_drawdown_pct": value, "alert": True},
        "thresholds": {"drawdown_alert_pct": 10.0},
    }
    result = _evaluate_drawdown(_Rule(), report)
    assert result["observed_value"] is None


def test_drawdown_keeps_a_real_value() -> None:
    report = {
        "drawdown": {"max_drawdown_pct": 12.5, "alert": True},
        "thresholds": {"drawdown_alert_pct": 10.0},
    }
    result = _evaluate_drawdown(_Rule(), report)
    assert result["observed_value"] == 12.5


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_unmeasurable_observation_does_not_crash_the_message(value) -> None:
    """The regression that fixing the first three introduced."""
    report = {
        "drawdown": {"max_drawdown_pct": value, "alert": False},
        "thresholds": {"drawdown_alert_pct": 10.0},
    }
    result = _evaluate_drawdown(_Rule(), report)
    assert isinstance(result["message"], str)
    assert "unavailable" in result["message"]
