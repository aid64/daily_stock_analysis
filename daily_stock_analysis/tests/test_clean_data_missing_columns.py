"""
A source that returns incomplete columns must not crash the cleaning stage.

Measured from logs/stock_analysis_20261128.log line 2641:

  2026-11-28 18:14:55 ERROR data_provider.base base.py:530
  [AkshareFetcher] 000899 获取失败: error_type=KeyError, elapsed=46.17s, reason=[volume]

46 seconds of work thrown away, and the source counted as failed, because
_clean_data did dropna(subset=["close", "volume"]) unconditionally and
_calculate_indicators read df["close"] / df["volume"] the same way.

Adding guards alone was not enough. Reproduced: data reduced to just date+close
then flowed through normalize -> clean -> indicators and came out the other side as
a successful result. Silently accepting a two-column frame is worse than raising,
because every downstream consumer believes it has volume.

So the fix has two halves:
  1. get_daily_data validates _REQUIRED_DAILY_COLUMNS and raises DataFetchError
     naming the missing columns, so the manager moves to the next source.
  2. _clean_data / _calculate_indicators guard per column, so they cannot raise
     KeyError regardless of what reaches them.
"""

from __future__ import annotations

import pandas as pd
import pytest

from data_provider.base import (
    BaseFetcher,
    DataFetchError,
    _REQUIRED_DAILY_COLUMNS,
)

COMPLETE = pd.DataFrame({
    "date": ["2026-11-27", "2026-11-26"],
    "open": [10.0, 9.9], "high": [10.6, 10.0],
    "low": [9.9, 9.7], "close": [10.5, 9.8],
    "volume": [12345, 11000], "amount": [1.2e8, 9e7],
})


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    return BaseFetcher._clean_data(None, df)


def _indicators(df: pd.DataFrame) -> pd.DataFrame:
    return BaseFetcher._calculate_indicators(None, df)


def test_required_columns_constant_is_explicit() -> None:
    assert _REQUIRED_DAILY_COLUMNS == (
        "date", "open", "high", "low", "close", "volume"
    )


def test_clean_data_accepts_a_complete_frame() -> None:
    out = _clean(COMPLETE)
    assert "volume" in out.columns
    assert len(out) == 2


def test_clean_data_no_longer_raises_on_missing_volume() -> None:
    # The exact KeyError from the log.
    partial = COMPLETE.drop(columns=["volume"])
    out = _clean(partial)
    assert "volume" not in out.columns
    assert "close" in out.columns


def test_clean_data_no_longer_raises_on_missing_close() -> None:
    partial = COMPLETE.drop(columns=["close", "volume"])
    out = _clean(partial)
    assert "date" in out.columns


def test_clean_data_survives_a_two_column_frame() -> None:
    tiny = pd.DataFrame({"date": ["2026-11-27"], "close": [10.5]})
    out = _clean(tiny)
    assert list(out.columns) == ["date", "close"]


def test_indicators_do_not_raise_without_volume() -> None:
    partial = COMPLETE.drop(columns=["volume"])
    out = _indicators(_clean(partial))
    assert "ma5" in out.columns
    assert "volume_ratio" not in out.columns


def test_indicators_do_not_raise_without_close() -> None:
    partial = COMPLETE.drop(columns=["close", "volume"])
    out = _indicators(_clean(partial))
    assert "ma5" not in out.columns


def test_indicators_still_compute_on_complete_data() -> None:
    out = _indicators(_clean(COMPLETE))
    for col in ("ma5", "ma10", "ma20", "volume_ratio"):
        assert col in out.columns, col


class _PartialSource(BaseFetcher):
    """Source that returns a frame missing volume, like the logged failure."""

    name = "PartialSource"

    def _fetch_raw_data(self, stock_code, start_date, end_date):
        return COMPLETE.drop(columns=["volume"]).copy()

    def _normalize_data(self, df, stock_code):
        out = df.copy()
        out["code"] = stock_code
        return out


def test_get_daily_data_rejects_incomplete_columns() -> None:
    # This is the half that matters: a two-column frame must not be reported as
    # success just because the guards stopped it from raising KeyError.
    fetcher = _PartialSource()
    with pytest.raises(DataFetchError) as excinfo:
        fetcher.get_daily_data("000899", days=10)
    assert "volume" in str(excinfo.value)


class _CompleteSource(_PartialSource):
    name = "CompleteSource"

    def _fetch_raw_data(self, stock_code, start_date, end_date):
        return COMPLETE.copy()


def test_get_daily_data_accepts_complete_columns() -> None:
    fetcher = _CompleteSource()
    out = fetcher.get_daily_data("000899", days=10)
    assert not out.empty
    assert "volume" in out.columns
