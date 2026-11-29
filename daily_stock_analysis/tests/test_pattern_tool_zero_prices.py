"""
Pattern detection must survive price series containing zeros.

The double-bottom check compared two lows with

    abs(l[lo1] - l[lo2]) / max(l[lo1], l[lo2]) < 0.03

When both lows are 0 - suspended stock, missing data filled as 0, a provider
returning an empty frame - max() returns 0 and the division raises
ZeroDivisionError, taking down the whole pattern tool rather than reporting
"no patterns".

Verified by running the handler against an all-zero frame: it used to raise, it now
returns a normal result with an empty pattern list.
"""

from __future__ import annotations

from unittest.mock import patch

import pandas as pd
import pytest

import src.agent.tools.analysis_tools as analysis_tools


def _frame(values, n=30):
    return pd.DataFrame({
        "date": pd.date_range("2026-01-01", periods=n),
        "open": values, "high": values, "low": values,
        "close": values, "volume": [0] * n,
    })


@pytest.mark.parametrize("values", [
    [0.0] * 30,
    [0.0] * 15 + [10.0] * 15,
    [10.0] * 15 + [0.0] * 15,
])
def test_pattern_tool_survives_zero_prices(values) -> None:
    with patch.object(analysis_tools, "_fetch_trend_data", return_value=_frame(values)):
        result = analysis_tools._handle_analyze_pattern("600519", days=30)
    assert isinstance(result, dict)
    assert "patterns" in result


def test_all_zero_frame_does_not_raise_and_names_its_patterns() -> None:
    """Flat OHLC legitimately looks like a doji plus a zero-range box.

    The assertion here is only that the handler completes and returns a coherent
    shape - not that it finds nothing. With high == low == close every bar is a
    doji, so a non-empty list is correct output, not a bug.
    """
    with patch.object(
        analysis_tools, "_fetch_trend_data", return_value=_frame([0.0] * 30)
    ):
        result = analysis_tools._handle_analyze_pattern("600519", days=30)
    assert result["patterns_count"] == len(result["patterns"])
    assert all(isinstance(p, dict) and "pattern" in p for p in result["patterns"])


def test_flat_positive_frame_still_works() -> None:
    with patch.object(
        analysis_tools, "_fetch_trend_data", return_value=_frame([10.0] * 30)
    ):
        result = analysis_tools._handle_analyze_pattern("600519", days=30)
    assert isinstance(result, dict)
    assert result["code"] == "600519"
