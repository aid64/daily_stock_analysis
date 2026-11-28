"""Regression tests: EventMonitor must fetch each symbol once per round.

The production config carries 16 alert rules that only cover two symbols
(000899 and 002475, eight rules each). The original implementation called
get_realtime_quote once per rule, so each symbol was fetched eight times per
round - with a 3-4 second random sleep between fetches - which pinned the web
service at over one core (measured 49s of CPU in a 30s sample).
"""

from __future__ import annotations

import asyncio

from src.agent.events import EventMonitor, PriceAlert


class _Quote:
    price = 10.0
    change_pct = 1.0


def _monitor_with_rules(per_symbol: int = 8):
    monitor = EventMonitor()
    for i in range(per_symbol):
        monitor.add_alert(PriceAlert(stock_code="000899", direction="above", price=9.0 + i))
    for i in range(per_symbol):
        monitor.add_alert(PriceAlert(stock_code="002475", direction="above", price=50.0 + i))
    return monitor


def test_check_all_fetches_each_symbol_once(monkeypatch):
    monitor = _monitor_with_rules()
    calls: list[str] = []

    def _fake_fetch(code: str):
        calls.append(code)
        return _Quote()

    monkeypatch.setattr(monitor, "_fetch_realtime_quote", _fake_fetch)
    asyncio.run(monitor.check_all())

    assert len(monitor.rules) == 16
    assert sorted(calls) == ["000899", "002475"]


def test_cache_is_per_round_not_global(monkeypatch):
    """A second round must re-fetch: quotes go stale between rounds."""
    monitor = _monitor_with_rules()
    calls: list[str] = []

    def _fake_fetch(code: str):
        calls.append(code)
        return _Quote()

    monkeypatch.setattr(monitor, "_fetch_realtime_quote", _fake_fetch)
    asyncio.run(monitor.check_all())
    first_round = len(calls)
    asyncio.run(monitor.check_all())

    assert first_round == 2
    assert len(calls) == 4, "second round must fetch again, not reuse round one"
