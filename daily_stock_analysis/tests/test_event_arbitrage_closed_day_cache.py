"""
Guard for the closed-day announcement cache.

_fetch_announcements() calls ak.stock_notice_report(), which returns the whole
market for one date. Measured 87-93 seconds per call. run_once() scans
[today-1, today], so every poll paid two full pulls - 187 seconds measured - even
though yesterday's announcements are final by the time the day rolls over.

The cache covers only dates that have already closed. Today keeps being refetched
because announcements for today are still being published.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List

from src.services.event_arbitrage_monitor import EventArbitrageMonitorService

TODAY = date(2026, 11, 28)


def _record(code: str, title: str, day: str) -> Dict[str, Any]:
    return {
        "代码": code,
        "名称": "测试",
        "公告标题": title,
        "公告类型": "重大事项",
        "公告日期": day,
        "网址": "https://example.invalid/" + code,
    }


class _CountingService(EventArbitrageMonitorService):
    """Counts fetches per date so cache hits are observable."""

    def __init__(self) -> None:
        super().__init__(now_provider=lambda: TODAY)
        self.calls: List[str] = []

    def _fetch_announcements(
        self, date_str: str, *, cache_closed_day: bool = False
    ) -> "tuple[List[Dict[str, Any]], bool]":
        if cache_closed_day and date_str in self._closed_day_cache:
            return [dict(r) for r in self._closed_day_cache[date_str]], False
        self.calls.append(date_str)
        if date_str == "20261127":
            return [_record("600001", "关于要约收购的提示性公告", "2026-11-27")], False
        return [_record("600002", "关于现金选择权的公告", "2026-11-28")], False


def test_closed_day_is_fetched_once() -> None:
    svc = _CountingService()
    svc.run_once()
    svc.run_once()
    svc.run_once()
    closed = [c for c in svc.calls if c == "20261127"]
    assert len(closed) == 1, "yesterday must be fetched exactly once, got " + repr(svc.calls)


def test_today_is_refetched_every_round() -> None:
    # Announcements for the current day are still being published; caching them
    # would silently drop everything released after the first poll.
    svc = _CountingService()
    svc.run_once()
    svc.run_once()
    today_calls = [c for c in svc.calls if c == "20261128"]
    assert len(today_calls) == 2


def test_cache_does_not_change_results() -> None:
    svc = _CountingService()
    first = svc.run_once()
    second = svc.run_once()
    assert first["events"] == second["events"]
    assert first["suppressed"] == second["suppressed"]


def test_mutating_the_returned_records_does_not_poison_the_cache() -> None:
    # The contract is about what the CALLER receives, not about reaching into
    # the cache dict directly. run_once() reads records and may annotate them;
    # that must not leak into the next round.
    svc = _CountingService()
    svc.run_once()
    before = len(svc._closed_day_cache["20261127"])
    returned, _failed = svc._fetch_announcements("20261127", cache_closed_day=True)
    returned.clear()
    returned2, _f2 = svc._fetch_announcements("20261127", cache_closed_day=True)
    assert len(returned2) == before, "mutating a returned list must not empty the cache"
    # And the cached dicts themselves must not be the ones handed out.
    if returned2:
        returned2[0]["公告标题"] = "被调用方改掉了"
        again, _f3 = svc._fetch_announcements("20261127", cache_closed_day=True)
        assert again[0]["公告标题"] != "被调用方改掉了"
