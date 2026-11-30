"""
An alert rule with a typo must not crash indicator evaluation.

Every evaluator read its parameters straight out of the rule config:

    period = int(params["period"])
    k_period = int(params["k_period"])

params is user-editable, and measured:

  k_period=0     -> ZeroDivisionError (alpha=1/k_period)
  d_period=0     -> ZeroDivisionError
  period=-5      -> ValueError: window must be an integer 0 or greater
  missing key    -> KeyError
  period="abc"   -> ValueError
  period=inf     -> OverflowError

Six of eight malformed shapes raised, in five evaluators plus compute_required_bars
and threshold_for_indicator. All of them now go through _positive_int_param /
_finite_float_param, which fall back to the documented default.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.services import alert_indicators as ai


def _frame(n: int = 60) -> pd.DataFrame:
    return pd.DataFrame({
        "date": pd.date_range("2026-01-01", periods=n),
        "open": np.linspace(10, 12, n),
        "high": np.linspace(11, 13, n),
        "low": np.linspace(9, 11, n),
        "close": np.linspace(10.5, 12.5, n),
        "volume": [1000] * n,
    })


BAD_PARAMS = [
    {},
    {"period": 0},
    {"period": -1},
    {"period": "abc"},
    {"period": float("inf")},
    {"window": 0},
    {"k_period": 0},
    {"threshold": "abc"},
    {"threshold": float("nan")},
    {"fast_period": 0, "slow_period": 0, "signal_period": 0},
]

EVALUATORS = [
    ("ma", ai._evaluate_ma),
    ("rsi", ai._evaluate_rsi),
    ("macd", ai._evaluate_macd),
    ("kdj", ai._evaluate_kdj),
    ("cci", ai._evaluate_cci),
]


@pytest.mark.parametrize("name,fn", EVALUATORS)
@pytest.mark.parametrize("params", BAD_PARAMS)
def test_evaluator_never_raises_on_malformed_params(name, fn, params) -> None:
    result = fn("600519", dict(params), _frame())
    assert result.status in {"triggered", "not_triggered", "unavailable"}


@pytest.mark.parametrize("alert_type", [
    "ma_price_cross", "rsi_threshold", "macd_cross", "kdj_cross", "cci_threshold",
])
@pytest.mark.parametrize("params", BAD_PARAMS)
def test_required_bars_and_threshold_never_raise(alert_type, params) -> None:
    bars = ai.compute_required_bars(alert_type, dict(params))
    assert isinstance(bars, int) and bars >= 1
    ai.threshold_for_indicator(alert_type, dict(params))


def test_positive_int_param_falls_back_to_default() -> None:
    assert ai._positive_int_param({}, "period", 14) == 14
    assert ai._positive_int_param({"period": 0}, "period", 14) == 14
    assert ai._positive_int_param({"period": -3}, "period", 14) == 14
    assert ai._positive_int_param({"period": "x"}, "period", 14) == 14
    assert ai._positive_int_param({"period": float("inf")}, "period", 14) == 14
    assert ai._positive_int_param({"period": 7}, "period", 14) == 7


def test_finite_float_param_falls_back_to_default() -> None:
    assert ai._finite_float_param({}, "threshold", 70.0) == 70.0
    assert ai._finite_float_param({"threshold": "x"}, "threshold", 70.0) == 70.0
    assert ai._finite_float_param({"threshold": float("nan")}, "threshold", 70.0) == 70.0
    assert ai._finite_float_param({"threshold": float("inf")}, "threshold", 70.0) == 70.0
    assert ai._finite_float_param({"threshold": 30.5}, "threshold", 70.0) == 30.5


def test_valid_params_still_produce_a_real_evaluation() -> None:
    result = ai._evaluate_ma(
        "600519", {"window": 5, "direction": "above"}, _frame()
    )
    assert result.status in {"triggered", "not_triggered"}
    assert result.observed_value is not None
