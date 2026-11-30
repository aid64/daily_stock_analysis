"""
A bad retention setting must not stop the purge task from being registered.

run_data_purge already wrapped every int() in its own try/except, so a bad
retention value degraded there. build_data_purge_background_task did not:

    interval_seconds = int(getattr(config, "data_purge_interval_seconds", 86400))
    if all(int(getattr(config, key, 0)) <= 0 for key in retention_keys):

Both sat outside any try. Measured:

  interval  = inf -> OverflowError: cannot convert float infinity to integer
  interval  = nan -> ValueError: cannot convert float NaN to integer
  retention = inf -> same OverflowError
  retention = nan -> same ValueError

The consequence is not a bad purge run - it is no purge task at all. The scheduler
never registers it, the database and reports directory grow without bound, and the
only trace is one stack trace at startup.

Both reads now go through _safe_positive_int, which falls back to the documented
default instead of raising.
"""

from __future__ import annotations

import pytest

from src.services.data_purge import (
    _safe_positive_int,
    build_data_purge_background_task,
)


class _Config:
    data_purge_interval_seconds = 86400
    llm_usage_retention_days = 30
    decision_signal_retention_days = 30
    analysis_history_retention_days = 30
    report_retention_days = 30


def _task(**overrides):
    config = _Config()
    for key, value in overrides.items():
        setattr(config, key, value)
    return build_data_purge_background_task(config)


def test_healthy_config_registers_a_task() -> None:
    entry = _task()
    assert entry is not None
    assert entry["interval_seconds"] == 86400


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_interval_falls_back_to_default(value) -> None:
    entry = _task(data_purge_interval_seconds=value)
    assert entry is not None, "the purge task must still be registered"
    assert entry["interval_seconds"] == 86400


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_retention_does_not_crash_registration(value) -> None:
    entry = _task(llm_usage_retention_days=value)
    assert entry is not None


def test_all_zero_retention_still_disables_the_task() -> None:
    """The documented opt-out must keep working."""
    assert _task(
        llm_usage_retention_days=0,
        decision_signal_retention_days=0,
        analysis_history_retention_days=0,
        report_retention_days=0,
    ) is None


@pytest.mark.parametrize(
    "value,default,expected",
    [
        (30, 86400, 30),
        ("45", 86400, 45),
        (0, 86400, 86400),
        (-5, 86400, 86400),
        (float("inf"), 86400, 86400),
        (float("nan"), 86400, 86400),
        (None, 86400, 86400),
        ("abc", 86400, 86400),
    ],
)
def test_safe_positive_int(value, default, expected) -> None:
    assert _safe_positive_int(value, default=default) == expected
