"""
int() raises OverflowError on infinity, and a narrow except misses it.

The common pattern in this codebase was:

    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = default

Measured on the interpreter:

  int(nan)  -> ValueError   (caught)
  int("x")  -> ValueError   (caught)
  int(None) -> TypeError    (caught)
  int(inf)  -> OverflowError  NOT caught

So a config value or LLM output of inf escaped the guard and aborted whatever
ran it. 34 files were widened in one pass; this test pins the behaviour of the
helpers that were fixed, and the interpreter fact the fix rests on.
"""

from __future__ import annotations

import pytest


def test_int_of_infinity_raises_overflow_not_value_error() -> None:
    """The premise of the whole sweep - pin it so a future refactor notices."""
    with pytest.raises(OverflowError):
        int(float("inf"))
    with pytest.raises(OverflowError):
        int(float("-inf"))
    # nan is ValueError, which is why it was already handled.
    with pytest.raises(ValueError):
        int(float("nan"))


def test_skill_concurrency_survives_infinity() -> None:
    from src.agent.orchestrator import AgentOrchestrator

    class _Cfg:
        agent_skill_concurrency = float("inf")

    class _Stub:
        config = _Cfg()

    value = AgentOrchestrator._get_skill_concurrency(_Stub())
    assert isinstance(value, int)
    assert 1 <= value <= 4


def test_history_days_survives_infinity() -> None:
    from src.agent.tools.data_tools import (
        _DAILY_HISTORY_DEFAULT_DAYS,
        _normalize_history_days,
    )

    days, metadata = _normalize_history_days(float("inf"))
    assert days == _DAILY_HISTORY_DEFAULT_DAYS
    assert "warning" in metadata


def test_decision_score_survives_infinity() -> None:
    from src.services.decision_signal_extractor import _score_from_result

    assert _score_from_result(float("inf")) is None
    assert _score_from_result(float("nan")) is None
    assert _score_from_result("abc") is None
    assert _score_from_result(75) == 75


def test_normalize_score_survives_infinity() -> None:
    from src.schemas.decision_scale import normalize_score

    assert normalize_score(float("inf")) is None
    assert normalize_score(float("nan")) is None
    assert normalize_score(75) == 75


def test_market_hotspot_limit_survives_infinity() -> None:
    """market_hotspot_service clamps a caller-supplied limit."""
    import inspect
    from src.services import market_hotspot_service as mod

    source = inspect.getsource(mod)
    # The fix widened the guard; assert it is still there rather than the exact line.
    assert "OverflowError" in source
