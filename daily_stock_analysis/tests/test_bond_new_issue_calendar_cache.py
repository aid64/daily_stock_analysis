"""
Guard for the bond new-issue calendar cache.

_fetch_calendar() calls ak.bond_zh_cov(), which pulls the full convertible-bond
issuance table - about 1050 rows. Measured 24-26 seconds per call, and there was
no cache at all: a fresh instance cost the same as a reused one.

upcoming_reminders(days=2) only needs reminders within two days, but paid that
full cost every time. It sits under strategy_engine.cb_new_issue, which sits under
build_account_decision - so every /操作单 waited ~25 seconds, usually to report
zero reminders.

The tests below use a stub fetcher so they never touch the network; they assert
the caching contract, not akshare behaviour.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

from src.services import bond_new_issue_calendar as cal


class _StubService(cal.BondNewIssueCalendarService):
    """Counts real fetches so the cache can be observed."""

    def __init__(self) -> None:
        super().__init__()
        self.fetch_count = 0

    def _fetch_calendar_uncached(self) -> List[Dict[str, Any]]:
        self.fetch_count += 1
        return [{"债券代码": "113056", "债券简称": "测试转债", "申购日期": "2026-11-27"}]


@pytest.fixture(autouse=True)
def _clear_cache():
    cal._reset_calendar_cache()
    yield
    cal._reset_calendar_cache()


def test_repeated_calls_hit_the_cache() -> None:
    svc = _StubService()
    first = svc._fetch_calendar()
    second = svc._fetch_calendar()
    third = svc._fetch_calendar()
    assert first == second == third
    assert svc.fetch_count == 1, "only the first call should reach the fetcher"


def test_cache_is_shared_across_instances() -> None:
    # The defect was per-call, not per-instance: a brand-new service paid full
    # price. The cache is module-level precisely so this does not happen.
    a = _StubService()
    a._fetch_calendar()
    b = _StubService()
    b._fetch_calendar()
    assert a.fetch_count == 1
    assert b.fetch_count == 0, "a second instance should reuse the shared cache"


def test_expired_cache_refetches(monkeypatch) -> None:
    svc = _StubService()
    svc._fetch_calendar()
    assert svc.fetch_count == 1

    # Move the clock past the TTL.
    real_monotonic = cal.time.monotonic
    monkeypatch.setattr(
        cal.time, "monotonic",
        lambda: real_monotonic() + cal._CALENDAR_CACHE_TTL_SECONDS + 1,
    )
    svc._fetch_calendar()
    assert svc.fetch_count == 2, "an expired entry must be refetched"


def test_returned_list_is_a_copy() -> None:
    # Callers mutate the records while classifying; that must not poison the
    # cache for the next caller.
    svc = _StubService()
    records = svc._fetch_calendar()
    records.clear()
    again = svc._fetch_calendar()
    assert again, "cache must not hand out the same mutable list"
    assert svc.fetch_count == 1


def test_reset_clears_the_cache() -> None:
    svc = _StubService()
    svc._fetch_calendar()
    cal._reset_calendar_cache()
    svc._fetch_calendar()
    assert svc.fetch_count == 2


def test_ttl_is_bounded() -> None:
    # Issuance dates change at most daily; a long TTL would serve stale windows.
    assert 0 < cal._CALENDAR_CACHE_TTL_SECONDS <= 60 * 60
