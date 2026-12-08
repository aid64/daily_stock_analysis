# -*- coding: utf-8 -*-
"""BaostockFetcher 硬超时与快速故障转移单测（离线 mock，真实导入生产模块）。"""
from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from data_provider.baostock_fetcher import BaostockFetcher
from data_provider.base import DataFetchError


class _FakeResultSet:
    def __init__(self, rows, fields, error_code="0", error_msg=""):
        self._rows = list(rows)
        self._idx = -1
        self.fields = list(fields)
        self.error_code = error_code
        self.error_msg = error_msg

    def next(self) -> bool:
        self._idx += 1
        return self._idx < len(self._rows)

    def get_row_data(self):
        return self._rows[self._idx]


def test_baostock_fetcher_happy_path_and_name_lookup():
    ok = SimpleNamespace(error_code="0", error_msg="ok")
    fake_bs = SimpleNamespace(
        login=lambda: ok,
        logout=lambda: ok,
        query_history_k_data_plus=lambda **kwargs: _FakeResultSet(
            [["2026-12-08", "10.0", "10.5", "9.8", "10.2", "10000", "102000", "2.0"]],
            ["date", "open", "high", "low", "close", "volume", "amount", "pctChg"],
        ),
        query_stock_basic=lambda **kwargs: _FakeResultSet(
            [["sh.600519", "贵州茅台", "2001-08-27", "", "1", "1"]],
            ["code", "code_name", "ipoDate", "outDate", "type", "status"],
        ),
    )
    fetcher = BaostockFetcher(timeout=2.0)
    fetcher._bs_module = fake_bs

    df = fetcher._fetch_raw_data("600519", "2026-12-01", "2026-12-08")
    assert len(df) == 1
    assert df.iloc[0]["close"] == "10.2"
    assert fetcher.get_stock_name("600519") == "贵州茅台"


def test_baostock_fetcher_aborts_promptly_when_login_hangs():
    def _hang():
        time.sleep(5.0)
        return SimpleNamespace(error_code="0", error_msg="ok")

    fake_bs = SimpleNamespace(
        login=_hang,
        logout=lambda: SimpleNamespace(error_code="0", error_msg="ok"),
        query_history_k_data_plus=lambda **kwargs: None,
        query_stock_basic=lambda **kwargs: None,
    )
    fetcher = BaostockFetcher(timeout=0.15)
    fetcher._bs_module = fake_bs

    t0 = time.monotonic()
    with pytest.raises(DataFetchError, match="超时"):
        fetcher._fetch_raw_data("600519", "2026-12-01", "2026-12-08")
    assert (time.monotonic() - t0) < 1.5


def test_baostock_fetcher_aborts_promptly_when_query_hangs():
    ok = SimpleNamespace(error_code="0", error_msg="ok")

    def _hang_query(**kwargs):
        time.sleep(5.0)
        return _FakeResultSet([], [])

    fake_bs = SimpleNamespace(
        login=lambda: ok,
        logout=lambda: ok,
        query_history_k_data_plus=_hang_query,
        query_stock_basic=_hang_query,
    )
    fetcher = BaostockFetcher(timeout=0.15)
    fetcher._bs_module = fake_bs

    t0 = time.monotonic()
    with pytest.raises(DataFetchError, match="超时"):
        fetcher._fetch_raw_data("600519", "2026-12-01", "2026-12-08")
    assert (time.monotonic() - t0) < 1.5

    t1 = time.monotonic()
    assert fetcher.get_stock_name("600519") is None
    assert (time.monotonic() - t1) < 1.5
