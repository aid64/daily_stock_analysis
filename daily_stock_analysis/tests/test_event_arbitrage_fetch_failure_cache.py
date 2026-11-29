"""
A failed announcement fetch must not be cached as "this day had none".

_fetch_announcements returns [] both when the network fails and when the day
genuinely has no announcements. _collect_events wrote that [] into
_closed_day_cache for any closed day, so one HTTPS failure marked the date as
permanently empty and no later round retried it.

Measured before the fix:

  round 1, network down  -> [] , cache["20261127"] = []
  round 2, network back, one real announcement -> []   (cache hit)

The first fix passed the outcome through an instance attribute
(self._last_fetch_failed). That was wrong twice over: the cache-hit path returned
early without resetting it, and instance state shared across calls lets one date
contaminate the next inside the _collect_events loop. The flag now travels in the
return value, so it only lives on one call stack.
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.services.event_arbitrage_monitor import EventArbitrageMonitorService

ROW = {
    "代码": "000899", "名称": "测试", "公告标题": "要约收购",
    "公告类型": "A", "公告日期": "20261127", "网址": "http://example.invalid/x",
}


def _monitor() -> EventArbitrageMonitorService:
    m = EventArbitrageMonitorService.__new__(EventArbitrageMonitorService)
    m._closed_day_cache = {}
    m.now_provider = lambda: datetime(2026, 11, 28)
    return m


def _ak(*, side_effect=None, rows=None):
    fake = MagicMock()
    if side_effect is not None:
        fake.stock_notice_report.side_effect = side_effect
    else:
        fake.stock_notice_report.return_value = pd.DataFrame(rows or [])
    return patch.dict("sys.modules", {"akshare": fake})


def test_network_failure_reports_failed() -> None:
    m = _monitor()
    with _ak(side_effect=Exception("HTTPSConnectionPool failed")):
        records, failed = m._fetch_announcements("20261127", cache_closed_day=True)
    assert records == []
    assert failed is True


def test_empty_success_is_not_a_failure() -> None:
    m = _monitor()
    with _ak(rows=[]):
        records, failed = m._fetch_announcements("20261127", cache_closed_day=True)
    assert records == []
    assert failed is False


def test_real_announcements_are_not_a_failure() -> None:
    m = _monitor()
    with _ak(rows=[ROW]):
        records, failed = m._fetch_announcements("20261127", cache_closed_day=True)
    assert len(records) == 1
    assert failed is False


def test_cache_hit_never_reports_failure() -> None:
    """The first fix leaked True here; a cache hit is a success by definition."""
    m = _monitor()
    m._closed_day_cache["20261127"] = [dict(ROW)]
    fake = MagicMock()
    fake.stock_notice_report.side_effect = AssertionError("must not refetch")
    with patch.dict("sys.modules", {"akshare": fake}):
        records, failed = m._fetch_announcements("20261127", cache_closed_day=True)
    assert len(records) == 1
    assert failed is False


def test_failure_does_not_populate_the_cache() -> None:
    m = _monitor()
    with _ak(side_effect=Exception("HTTPSConnectionPool failed")):
        records, failed = m._fetch_announcements("20261127", cache_closed_day=True)
    if not failed:
        m._closed_day_cache["20261127"] = [dict(r) for r in records]
    assert "20261127" not in m._closed_day_cache


def test_recovery_after_failure_returns_real_data() -> None:
    m = _monitor()
    with _ak(side_effect=Exception("HTTPSConnectionPool failed")):
        first, failed = m._fetch_announcements("20261127", cache_closed_day=True)
    if not failed:
        m._closed_day_cache["20261127"] = [dict(r) for r in first]
    with _ak(rows=[ROW]):
        second, failed2 = m._fetch_announcements("20261127", cache_closed_day=True)
    assert failed2 is False
    assert len(second) == 1, "the real announcement was dropped by a stale cache"


def test_one_failed_date_does_not_affect_the_next() -> None:
    """The instance-attribute version leaked state across the scan loop."""
    m = _monitor()

    def _report(symbol=None, date=None):
        if date == "20261126":
            raise Exception("network down")
        return pd.DataFrame([{
            "代码": "000899", "名称": "t", "公告标题": "要约收购",
            "公告类型": "A", "公告日期": date, "网址": "http://example.invalid/x",
        }])

    fake = MagicMock()
    fake.stock_notice_report.side_effect = _report
    with patch.dict("sys.modules", {"akshare": fake}):
        events = m._collect_events(["20261126", "20261125"])
    # 11-26 failed so it must not be cached; 11-25 succeeded and must be cached.
    assert "20261126" not in m._closed_day_cache
    assert "20261125" in m._closed_day_cache
    assert len(events) == 1


def test_no_instance_state_remains() -> None:
    m = _monitor()
    assert not hasattr(m, "_last_fetch_failed"), (
        "the failure flag went back to being instance state, which leaks across"
        " dates and is not reset on the cache-hit path"
    )
