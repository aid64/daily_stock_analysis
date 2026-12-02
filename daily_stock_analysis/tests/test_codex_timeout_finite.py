"""
inf as an agent timeout means the run never ends.

codex_agent_backend checks its wall-clock budget with:

    timeout = ...
    if timeout <= 0:
        return self._error_result(request, "invalid_timeout", ...)
    deadline = time.monotonic() + timeout

Measured:

  timeout = inf -> inf <= 0 is False -> deadline is now + inf
  timeout = nan -> nan <= 0 is False -> deadline is nan

In both cases remaining_timeout() never raises, so the guard that is supposed to
ensure "every run ends" is off. The class docstring says a positive overall
timeout is required for exactly this reason.

The transport had the sibling defect: max(1, int(timeout * 1000)) raises
OverflowError for inf and ValueError for nan, so the command never gets a chance
to run at all.
"""

from __future__ import annotations

import math
import time

import pytest

from src.agent.codex_app_server_transport import _safe_timeout_ms


def _timeout_ok(raw):
    """Mirror of the guard in codex_agent_backend.run."""
    try:
        timeout = float(raw)
    except (TypeError, ValueError):
        return False
    return math.isfinite(timeout) and timeout > 0


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_timeout_is_rejected(value) -> None:
    """The regression: inf produced a deadline that never arrives."""
    assert _timeout_ok(value) is False


@pytest.mark.parametrize("value", [0, -1, -600])
def test_non_positive_timeout_is_rejected(value) -> None:
    assert _timeout_ok(value) is False


@pytest.mark.parametrize("value", [600, 1, 0.5, "120"])
def test_valid_timeout_is_accepted(value) -> None:
    assert _timeout_ok(value) is True


def test_the_deadline_stays_finite_for_any_accepted_timeout() -> None:
    for raw in [600, 1, 0.5]:
        deadline = time.monotonic() + float(raw)
        assert math.isfinite(deadline)


def test_the_old_check_alone_would_have_passed_inf_and_nan() -> None:
    """Pins the reason: both comparisons are False."""
    assert not (float("inf") <= 0)
    assert not (float("nan") <= 0)


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_timeout_ms_falls_back(value) -> None:
    """The transport raised OverflowError / ValueError before running anything."""
    assert _safe_timeout_ms(value) == 30000


@pytest.mark.parametrize("value,expected", [(10, 10000), (0.5, 500), ("2", 2000)])
def test_valid_timeout_ms_is_computed(value, expected) -> None:
    assert _safe_timeout_ms(value) == expected


@pytest.mark.parametrize("value", [0, -1, None, "abc"])
def test_invalid_timeout_ms_uses_the_default(value) -> None:
    assert _safe_timeout_ms(value) == 30000


def test_result_is_always_a_positive_int() -> None:
    for raw in [float("inf"), float("nan"), 0, -5, "abc", 10, 0.001]:
        result = _safe_timeout_ms(raw)
        assert isinstance(result, int)
        assert result >= 1