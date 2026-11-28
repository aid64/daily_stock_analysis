"""Subscribing the same queue twice must not duplicate delivery or leak."

subscribe() appended unconditionally while unsubscribe() removes one match,
so a repeated subscribe left an entry behind that nothing could clear.
Measured before the fix: subscribers=2 after two subscribes, still 1 after an
unsubscribe.

The SSE endpoint builds a fresh queue per request, so this never fired in
production - but subscribe is a public entry point and idempotence costs one
membership test.
"""

from __future__ import annotations

import asyncio

from src.services.task_queue import AnalysisTaskQueue


def _queue() -> AnalysisTaskQueue:
    queue = AnalysisTaskQueue(max_workers=1)
    queue._subscribers.clear()
    return queue


def test_duplicate_subscribe_is_idempotent() -> None:
    queue = _queue()
    subscriber: asyncio.Queue = asyncio.Queue()
    queue.subscribe(subscriber)
    queue.subscribe(subscriber)
    assert len(queue._subscribers) == 1


def test_unsubscribe_after_duplicate_removes_completely() -> None:
    queue = _queue()
    subscriber: asyncio.Queue = asyncio.Queue()
    queue.subscribe(subscriber)
    queue.subscribe(subscriber)
    queue.unsubscribe(subscriber)
    assert queue._subscribers == []


def test_distinct_subscribers_both_receive() -> None:
    queue = _queue()

    async def run() -> tuple[int, int]:
        first: asyncio.Queue = asyncio.Queue()
        second: asyncio.Queue = asyncio.Queue()
        queue.subscribe(first)
        queue.subscribe(second)
        queue._broadcast_event("test", {"x": 1})
        await asyncio.sleep(0.05)
        return first.qsize(), second.qsize()

    assert asyncio.run(run()) == (1, 1)
