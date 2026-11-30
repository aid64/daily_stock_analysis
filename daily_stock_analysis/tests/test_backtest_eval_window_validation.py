"""
A bad eval_window_days should name the setting, not the int() internals.

Both evaluators did `eval_days = int(config.eval_window_days)`. With the value
coming from config, measured:

  nan -> ValueError: cannot convert float NaN to integer
  inf -> OverflowError: cannot convert float infinity to integer

Neither mentions eval_window_days. In a backtest run over hundreds of signals
the first bad evaluation aborts the whole batch with a message pointing at
CPython internals.

Both sites now raise ValueError naming the setting and the received value. The
zero and negative paths keep their original message.
"""

from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from src.core.backtest_engine import BacktestEngine, EvaluationConfig


def _bars(n: int = 40):
    start = date(2026, 1, 5)
    return [
        SimpleNamespace(
            date=start + timedelta(days=i), open=10.0, high=10.5,
            low=9.5, close=10.0, volume=1000,
        )
        for i in range(n)
    ]


def _evaluate_single(days):
    return BacktestEngine.evaluate_single(
        operation_advice="买入",
        analysis_date=date(2026, 1, 5),
        start_price=10.0,
        forward_bars=_bars(),
        stop_loss=None,
        take_profit=None,
        config=EvaluationConfig(eval_window_days=days),
    )


def _evaluate_decision_signal(days):
    return BacktestEngine.evaluate_decision_signal(
        direction_expected="up",
        anchor_date=date(2026, 1, 5),
        start_price=10.0,
        forward_bars=_bars(),
        config=EvaluationConfig(eval_window_days=days),
    )


@pytest.mark.parametrize("evaluate", [_evaluate_single, _evaluate_decision_signal])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_eval_window_names_the_setting(evaluate, value) -> None:
    with pytest.raises(ValueError) as excinfo:
        evaluate(value)
    message = str(excinfo.value)
    assert "eval_window_days" in message
    # Must not be the bare CPython conversion error.
    assert "cannot convert float" not in message


@pytest.mark.parametrize("evaluate", [_evaluate_single, _evaluate_decision_signal])
@pytest.mark.parametrize("value", [0, -5])
def test_zero_and_negative_keep_their_message(evaluate, value) -> None:
    with pytest.raises(ValueError, match="must be positive"):
        evaluate(value)


def test_valid_window_still_evaluates() -> None:
    result = _evaluate_single(30)
    assert result["eval_status"] == "completed"
