"""
math.isnan and np.isnan are half a non-finite check: inf passes both.

Five numeric helpers across the data layer guarded with isnan and nothing else.
Measured before the fix, every one of them returned inf for inf input:

  data_provider/realtime_types.safe_float   <- the realtime quote entry point
  data_provider/tickflow_fetcher._safe_float
  data_provider/base._coerce_chip_metric
  src/analyzer._safe_float (two sites)

realtime_types.safe_float matters most: it is what every realtime quote field
goes through, so one inf from any provider puts inf into price, change_pct,
volume_ratio and everything downstream that reads them.

All five now use math.isfinite, which covers nan, inf and -inf together.
"""

from __future__ import annotations

import pytest

import data_provider.base as base
from data_provider.realtime_types import safe_float as realtime_safe_float
from data_provider.tickflow_fetcher import TickFlowFetcher


NON_FINITE = [float("inf"), float("-inf"), float("nan")]


@pytest.mark.parametrize("value", NON_FINITE + ["inf", "-inf", "nan"])
def test_realtime_safe_float_rejects_non_finite(value) -> None:
    assert realtime_safe_float(value) is None


@pytest.mark.parametrize("value,expected", [(1.5, 1.5), ("2.5", 2.5), (7, 7.0)])
def test_realtime_safe_float_keeps_valid_values(value, expected) -> None:
    assert realtime_safe_float(value) == expected


@pytest.mark.parametrize("value", NON_FINITE + ["inf"])
def test_tickflow_safe_float_rejects_non_finite(value) -> None:
    assert TickFlowFetcher._safe_float(value) is None


def test_tickflow_safe_float_keeps_a_valid_value() -> None:
    assert TickFlowFetcher._safe_float(1.5) == 1.5


@pytest.mark.parametrize("value", NON_FINITE)
def test_coerce_chip_metric_rejects_non_finite(value) -> None:
    assert base._coerce_chip_metric(value) is None


def test_coerce_chip_metric_keeps_a_valid_value() -> None:
    assert base._coerce_chip_metric(1.5) == 1.5


@pytest.mark.parametrize("value", NON_FINITE)
def test_analyzer_safe_float_rejects_non_finite(value) -> None:
    """This helper defaults to 0.0, not None - it must not leak inf as a number."""
    from src.analyzer import _safe_float

    assert _safe_float(value) == 0.0


def test_analyzer_safe_float_keeps_a_valid_value() -> None:
    from src.analyzer import _safe_float

    assert _safe_float(1.5) == 1.5
