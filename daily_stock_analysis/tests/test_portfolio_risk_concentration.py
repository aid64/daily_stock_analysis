"""
Concentration risk must not be computed from inf, and "cannot compute" must be
distinguishable from "not concentrated".

Two problems in _build_concentration:

  total_market_value = inf -> every weight became 0, so every concentration
  alert silently stopped firing. The service reported "no risk" when in fact it
  had no denominator.

  market_value_base = inf -> weight became inf; nan -> weight became nan. Both
  went straight into the API response, where a client renders Infinity% or NaN%.

Coercing non-finite to 0 fixes the second problem but worsens the first: 0% is a
plausible-looking answer that means the opposite of the truth. So the result now
carries valuation_usable, letting a caller tell the two apart instead of guessing.
"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

import pytest

from src.services.portfolio_risk_service import PortfolioRiskService


def _service() -> PortfolioRiskService:
    service = PortfolioRiskService.__new__(PortfolioRiskService)
    service.portfolio_service = MagicMock()
    service.portfolio_service.convert_amount = (
        lambda amount, from_currency, to_currency, as_of_date: (amount, None, None)
    )
    return service


def _snapshot(total_mv, market_value):
    return {
        "total_market_value": total_mv,
        "accounts": [{"positions": [{
            "symbol": "600519",
            "market_value_base": market_value,
            "valuation_currency": "CNY",
        }]}],
    }


def _build(total_mv, market_value):
    return _service()._build_concentration(
        _snapshot(total_mv, market_value), 35.0, as_of_date=date(2026, 1, 5),
    )


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_total_never_reaches_the_response(value) -> None:
    result = _build(value, 500000.0)
    assert result["top_weight_pct"] == result["top_weight_pct"]  # not nan
    assert abs(result["top_weight_pct"]) != float("inf")
    assert result["total_market_value"] == result["total_market_value"]


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_market_value_never_reaches_the_response(value) -> None:
    result = _build(1000000.0, value)
    assert result["top_weight_pct"] == result["top_weight_pct"]
    assert abs(result["top_weight_pct"]) != float("inf")
    assert all(row["weight_pct"] == row["weight_pct"] for row in result["top_positions"])


def test_usable_valuation_is_flagged_true() -> None:
    result = _build(1000000.0, 500000.0)
    assert result["valuation_usable"] is True
    assert result["top_weight_pct"] == 50.0
    assert result["alert"] is True


def test_genuinely_unconcentrated_is_not_flagged() -> None:
    result = _build(1000000.0, 100000.0)
    assert result["valuation_usable"] is True
    assert result["alert"] is False


@pytest.mark.parametrize("value", [float("inf"), float("nan"), 0.0, None])
def test_uncomputable_denominator_is_flagged_false(value) -> None:
    """The distinction that matters: 0% because it is safe vs 0% because it is unknown."""
    result = _build(value, 500000.0)
    assert result["valuation_usable"] is False
    assert result["alert"] is False
