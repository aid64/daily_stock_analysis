"""
A corrupt cross-project plan must degrade to empty, not raise.

cb_signal_bridge reads quant_research/output/paper_tracking/current_plan.json -
a file produced by another project. Its docstring promises:

  失败一律返回 None / 空并记日志——信号源缺失时操作单降级为「信号源不可用」，
  绝不拖垮命令。

Measured before the fix, cb_plan_to_targets raised for five of six inputs:

  capital  = inf / nan -> ValueError: cannot convert float NaN to integer
  weight   = inf / nan -> same
  t1_close = nan       -> same
  t1_close = inf       -> silently produced 0, i.e. a liquidation instruction

The last one is the dangerous case: a corrupt price did not fail, it emitted an
order to sell the whole position.
"""

from __future__ import annotations

import pytest

from src.services.cb_signal_bridge import _finite_or_none, cb_plan_to_targets


def _plan(capital, weight=0.5, t1_close=100.0):
    return {
        "capital_base": capital,
        "targets": {"113062.SH": {"weight": weight, "t1_close": t1_close}},
    }


def test_healthy_plan_produces_targets() -> None:
    assert cb_plan_to_targets(_plan(100000.0)) == {"SH113062": 500}


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_capital_returns_empty(value) -> None:
    assert cb_plan_to_targets(_plan(value)) == {}


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_weight_returns_empty(value) -> None:
    assert cb_plan_to_targets(_plan(100000.0, weight=value)) == {}


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_price_never_emits_a_liquidation(value) -> None:
    """inf used to yield qty 0 - an order to clear the position."""
    assert cb_plan_to_targets(_plan(100000.0, t1_close=value)) == {}


def test_zero_capital_returns_empty() -> None:
    assert cb_plan_to_targets(_plan(0.0)) == {}


def test_zero_weight_is_still_a_valid_liquidation() -> None:
    """A genuine zero weight means "clear it" and must survive."""
    assert cb_plan_to_targets(_plan(100000.0, weight=0.0)) == {"SH113062": 0}


@pytest.mark.parametrize(
    "value,expected",
    [(1.5, 1.5), ("2.5", 2.5), (0, 0.0), (None, None), ("abc", None)],
)
def test_finite_or_none_helper(value, expected) -> None:
    assert _finite_or_none(value) == expected


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_finite_or_none_rejects_non_finite(value) -> None:
    assert _finite_or_none(value) is None
