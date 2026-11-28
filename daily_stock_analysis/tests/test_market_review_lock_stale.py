"""A live process must keep its lock even if its metadata is corrupt.

_is_stale_lock checked the pid first and only then parsed started_at. If the
parse failed it returned True - declaring the lock stale - even though the pid
probe had just confirmed the process was still running. A second market review
would then take the lock and both would write the same report.

A corrupt started_at is a secondary signal; a live pid is the primary one.
Returning False lets the 24h file-mtime TTL reclaim genuinely abandoned locks
without ever seizing a running one.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path

from src.core.market_review_lock import _is_stale_lock

DEAD_PID = 999999


def _lock(tmp_path: Path, name: str, body: str) -> Path:
    path = tmp_path / name
    path.write_text(body, encoding="utf-8")
    return path


def test_live_process_with_corrupt_started_at_is_not_stale(tmp_path: Path) -> None:
    path = _lock(tmp_path, "live-bad.lock", f"pid={os.getpid()}\nstarted_at=NOT-A-DATE\n")
    assert _is_stale_lock(path) is False, "a running process must keep its lock"


def test_live_process_with_fresh_started_at_is_not_stale(tmp_path: Path) -> None:
    body = f"pid={os.getpid()}\nstarted_at={datetime.now().isoformat()}\n"
    assert _is_stale_lock(_lock(tmp_path, "live-ok.lock", body)) is False


def test_dead_process_with_corrupt_started_at_is_reclaimable(tmp_path: Path) -> None:
    path = _lock(tmp_path, "dead-bad.lock", f"pid={DEAD_PID}\nstarted_at=NOT-A-DATE\n")
    assert _is_stale_lock(path) is True, "a dead process must not block forever"


def test_live_process_past_ttl_is_reclaimable(tmp_path: Path) -> None:
    old = (datetime.now() - timedelta(days=2)).isoformat()
    path = _lock(tmp_path, "live-old.lock", f"pid={os.getpid()}\nstarted_at={old}\n")
    assert _is_stale_lock(path) is True, "the 24h TTL still reclaims long-held locks"
