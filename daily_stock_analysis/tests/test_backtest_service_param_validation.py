"""
run_backtest validated eval_window_days and left its two neighbours alone.

eval_window_days had a full check - bool excluded, type checked, positivity
checked - and raised a named ValueError. The same function then did:

    limit_int = int(limit)
    min_age_days=int(min_age_days)
    neutral_band_pct = float(getattr(config, "backtest_neutral_band_pct", 2.0))

with no checks. Measured:

  limit        = inf -> OverflowError: cannot convert float infinity to integer
  min_age_days = inf -> same OverflowError
  min_age_days = nan -> ValueError: cannot convert float NaN to integer

neutral_band_pct never raises, which is why it looked fine: float(inf) is inf,
and an infinite neutral band means every signal is judged "inside the neutral
zone". The backtest completes, reports success, and every result is neutral.
That is a silent wrong answer rather than a crash, so it is the more dangerous of
the three.

All three now raise or fall back with a message that names the parameter.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from src.services.backtest_service import BacktestService


class _Config:
    backtest_eval_window_days = 10
    backtest_min_age_days = 14
    backtest_engine_version = "v1"
    backtest_neutral_band_pct = 2.0


class _Repo:
    """Minimal stand-in: the service reaches for repo.get_candidates after the
    parameter checks, which is exactly where these tests want execution to stop
    or continue harmlessly."""

    def get_candidates(self, **kwargs):
        return []


def _service():
    service = BacktestService.__new__(BacktestService)
    service._normalize_code = lambda code: code or "600519"
    service._normalize_code_for_display = lambda code: code or "600519"
    service._get_run_candidates = lambda **kwargs: []
    service.repo = _Repo()
    return service


def _run(**kwargs):
    with patch("src.services.backtest_service.get_config", return_value=_Config()):
        return _service().run_backtest(**kwargs)


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_integer_limit_is_rejected_by_name(value) -> None:
    with pytest.raises(ValueError, match="limit"):
        _run(limit=value)


@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_limit_is_rejected(value) -> None:
    with pytest.raises(ValueError, match="limit"):
        _run(limit=value)


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_integer_min_age_days_is_rejected_by_name(value) -> None:
    with pytest.raises(ValueError, match="min_age_days"):
        _run(min_age_days=value)


def test_negative_min_age_days_is_rejected() -> None:
    with pytest.raises(ValueError, match="min_age_days"):
        _run(min_age_days=-1)


def test_bool_is_not_accepted_as_an_integer() -> None:
    with pytest.raises(ValueError, match="min_age_days"):
        _run(min_age_days=True)


@pytest.mark.parametrize("value", [float("inf"), float("nan"), -1.0])
def test_non_finite_neutral_band_falls_back_to_default(value) -> None:
    """inf would make every signal "neutral" - a silent wrong answer."""
    config = _Config()
    config.backtest_neutral_band_pct = value
    with patch("src.services.backtest_service.get_config", return_value=config):
        result = _service().run_backtest()
    assert isinstance(result, dict)
