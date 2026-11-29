"""
A failed announcement fetch must not be cached as "this day had none".

_fetch_announcements returns [] both when the network fails and when the day
genuinely has no announcements. _collect_events wrote that [] into
_closed_day_cache for any closed day, so one HTTPS failure marked the date as
permanently empty and no later round retried it.

Measured before the fix:

  round 1, network down  -> [] , cache["20261127"] = []
  round 2, network back, one real announcement -> []   (cache hit)

Event arbitrage was blind to that date from then on. The fetch now records
whether it failed, and the caller skips the cache write when it did.
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.services.event_arbitrage_monitor import EventArbitrageMonitorService

ROW = {
    "代码": "000899", "名称": "测试", "公告标题": "重大合同",
    "公告类型": "A", "公告日期": "20261127", "网址": "http://example.invalid/x",
}


def _monitor() -> EventArbitrageMonitorService:
    m = EventArbitrageMonitorService.__new__(EventArbitrageMonitorService)
    m._closed_day_cache = {}
    m._last_fetch_failed = False
    m.now_provider = lambda: datetime(2026, 11, 28)
    return m


def _ak(*, side_effect=None, rows=None):
    fake = MagicMock()
    if side_effect is not None:
        fake.stock_notice_report.side_effect = side_effect
    else:
        fake.stock_notice_report.return_value = pd.DataFrame(rows or [])
    return patch.dict("sys.modules", {"akshare": fake})


def test_network_failure_sets_the_flag() -> None:
    m = _monitor()
    with _ak(side_effect=Exception("HTTPSConnectionPool failed")):
        assert m._fetch_announcements("20261127", cache_closed_day=True) == []
    assert m._last_fetch_failed is True


def test_empty_success_clears_the_flag() -> None:
    # A day with genuinely no announcements is not a failure.
    m = _monitor()
    m._last_fetch_failed = True
    with _ak(rows=[]):
        assert m._fetch_announcements("20261127", cache_closed_day=True) == []
    assert m._last_fetch_failed is False


def test_real_announcements_clear_the_flag() -> None:
    m = _monitor()
    with _ak(rows=[ROW]):
        out = m._fetch_announcements("20261127", cache_closed_day=True)
    assert len(out) == 1
    assert m._last_fetch_failed is False


def test_failure_does_not_populate_the_cache() -> None:
    """The regression: a failed fetch used to poison the closed-day cache."""
    m = _monitor()
    with _ak(side_effect=Exception("HTTPSConnectionPool failed")):
        records = m._fetch_announcements("20261127", cache_closed_day=True)
    # This mirrors the guard in _collect_events.
    if not m._last_fetch_failed:
        m._closed_day_cache["20261127"] = [dict(r) for r in records]
    assert "20261127" not in m._closed_day_cache


def test_recovery_after_failure_returns_real_data() -> None:
    """End to end: fail, then succeed, and the success must not be masked."""
    m = _monitor()
    with _ak(side_effect=Exception("HTTPSConnectionPool failed")):
        first = m._fetch_announcements("20261127", cache_closed_day=True)
    if not m._last_fetch_failed:
        m._closed_day_cache["20261127"] = [dict(r) for r in first]
    with _ak(rows=[ROW]):
        second = m._fetch_announcements("20261127", cache_closed_day=True)
    assert len(second) == 1, "the real announcement was dropped by a stale cache"


def test_successful_fetch_is_cached_and_reused() -> None:
    # The cache must still work for its actual purpose.
    m = _monitor()
    with _ak(rows=[ROW]):
        first = m._fetch_announcements("20261127", cache_closed_day=True)
    m._closed_day_cache["20261127"] = [dict(r) for r in first]
    fake = MagicMock()
    fake.stock_notice_report.side_effect = AssertionError("must not refetch")
    with patch.dict("sys.modules", {"akshare": fake}):
        second = m._fetch_announcements("20261127", cache_closed_day=True)
    assert len(second) == 1
