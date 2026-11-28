"""get_platform must build each adapter exactly once under concurrency.

handle_webhook starts a thread per request (see _deferred_dispatch), and
get_platform used an unlocked check-then-set, so simultaneous callbacks each
built their own adapter and the last one won. Measured with 8 threads and a
50ms constructor: 8 constructions, 1 surviving cache entry.
"""

from __future__ import annotations

import threading
import time

import bot.handler as handler


def test_concurrent_get_platform_builds_once(monkeypatch):
    built: list[str] = []
    guard = threading.Lock()

    class _SlowPlatform:
        def __init__(self) -> None:
            time.sleep(0.05)
            with guard:
                built.append(threading.current_thread().name)

    monkeypatch.setattr(handler, "_platform_instances", {})
    monkeypatch.setitem(handler.ALL_PLATFORMS, "slow", _SlowPlatform)
    try:
        threads = [
            threading.Thread(target=lambda: handler.get_platform("slow"))
            for _ in range(8)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        assert len(built) == 1, f"expected one construction, got {len(built)}"
    finally:
        handler.ALL_PLATFORMS.pop("slow", None)


def test_get_platform_returns_same_instance(monkeypatch):
    monkeypatch.setattr(handler, "_platform_instances", {})
    monkeypatch.setitem(handler.ALL_PLATFORMS, "slow", object)
    try:
        first = handler.get_platform("slow")
        second = handler.get_platform("slow")
        assert first is second
    finally:
        handler.ALL_PLATFORMS.pop("slow", None)


def test_unknown_platform_returns_none(monkeypatch):
    monkeypatch.setattr(handler, "_platform_instances", {})
    assert handler.get_platform("does-not-exist") is None
