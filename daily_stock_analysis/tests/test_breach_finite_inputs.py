"""
A non-finite price produced a non-finite breach depth.

diagnose_breach guarded with `if not stop_levels or price <= 0: return None`,
which is the right shape - "no usable data, no diagnosis". It just cannot see inf:

  price = inf  -> depth_pct = -inf
  price = nan  -> depth_pct = nan
  stop  = inf  -> (inf - price) / inf * 100 = nan
  stop  = nan  -> deepest = nan, so `deepest > 0` is False and depth_pct = 0.0

The last one is the quietest: a nan stop level does not look broken, it produces
depth 0.0 - "no breach" - which is a plausible, wrong answer.

Bars also accepted inf close and volume: close=inf passed `close <= 0` and went
into the moving average, where one inf makes every average inf.

All four now return None / are filtered, matching the function's existing
"no valid data" contract.
"""

from __future__ import annotations

import pytest

from src.services.strategies.breach import _load_daily_bars, diagnose_breach


BARS = [("2026-01-01", 10.0, 1000.0), ("2026-01-02", 9.5, 900.0)]


def _diagnose(price, stops):
    return diagnose_breach(
        symbol="600519", price=price, stop_levels=stops, bars=BARS,
    )


def test_healthy_breach_produces_a_depth() -> None:
    result = _diagnose(9.0, [10.0])
    assert result is not None
    assert result.depth_pct == pytest.approx(10.0)


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_price_returns_no_diagnosis(value) -> None:
    """The regression: inf produced depth_pct = -inf."""
    assert _diagnose(value, [10.0]) is None


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_stop_returns_no_diagnosis(value) -> None:
    """nan used to produce depth 0.0 - a plausible "no breach" answer."""
    assert _diagnose(9.0, [value]) is None


def test_finite_stops_survive_a_non_finite_neighbour() -> None:
    result = _diagnose(9.0, [10.0, float("inf")])
    assert result is not None
    assert result.depth_pct == pytest.approx(10.0)


def test_zero_price_still_returns_none() -> None:
    assert _diagnose(0.0, [10.0]) is None


def test_empty_stops_still_returns_none() -> None:
    assert _diagnose(9.0, []) is None
