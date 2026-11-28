"""
Stale lock recovery for the isolated paper account.

_exclusive() used O_CREAT|O_EXCL and nothing else: a lock file left behind by a
crashed run blocked advance_day forever. Reproduced by writing a lock file by hand
- the next advance_day raised FileExistsError with no recovery path.

Recovery now follows daily_stock_analysis/src/core/market_review_lock.py: record
the pid, treat a lock whose holder is gone as stale, and fall back to a TTL when
liveness cannot be established.

Windows detail that mattered: os.kill(999999999, 0) raises OSError(errno=22), not
ProcessLookupError, so an "any OSError means alive" rule would never reclaim
anything on this platform.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from quant_research.trade.paper_validation import (
    PaperAccount,
    _LOCK_STALE_TTL_SECONDS,
    _lock_is_stale,
    _pid_alive,
)

BAR = {"open": 4.0, "high": 4.1, "low": 3.9, "close": 4.05, "volume": 1000}


@pytest.fixture
def workdir():
    """A temp dir we clean up ourselves.

    pytest tmp_path raised KeyboardInterrupt during its own teardown in
    tempfile.py on this Windows box, which aborted the whole file after the
    first test. Managing the directory here keeps the run deterministic.
    """
    path = Path(tempfile.mkdtemp(prefix="paper_lock_"))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def _account(workdir: Path) -> PaperAccount:
    return PaperAccount.create(
        workdir / "acct.json", strategy_id="probe", strategy_config={},
        initial_cash=100000.0, start_date=date(2026, 1, 5),
        universe=["510300.SH"], commission=0.0001, min_commission=5.0,
        slippage=0.001,
    )


def _lock_of(account: PaperAccount) -> Path:
    return account.path.with_suffix(account.path.suffix + ".lock")


def test_current_process_counts_as_alive() -> None:
    assert _pid_alive(os.getpid()) is True


def test_impossible_pid_is_not_alive() -> None:
    # This is the Windows-specific bit: OSError(EINVAL) rather than
    # ProcessLookupError. An implementation that treats every OSError as alive
    # fails here.
    assert _pid_alive(999999999) is False


def test_zero_and_negative_pids_are_not_alive() -> None:
    assert _pid_alive(0) is False
    assert _pid_alive(-1) is False


def test_lock_with_dead_holder_is_stale(workdir: Path) -> None:
    lock = workdir / "x.lock"
    lock.write_text("pid=999999999", encoding="utf-8")
    assert _lock_is_stale(lock) is True


def test_lock_with_live_holder_is_not_stale(workdir: Path) -> None:
    lock = workdir / "x.lock"
    lock.write_text("pid=" + str(os.getpid()), encoding="utf-8")
    assert _lock_is_stale(lock) is False


def test_old_lock_is_stale_even_with_live_holder(workdir: Path) -> None:
    lock = workdir / "x.lock"
    lock.write_text("pid=" + str(os.getpid()), encoding="utf-8")
    old = time.time() - _LOCK_STALE_TTL_SECONDS - 60
    os.utime(lock, (old, old))
    assert _lock_is_stale(lock) is True


def test_advance_day_reclaims_a_dead_lock(workdir: Path) -> None:
    account = _account(workdir)
    lock = _lock_of(account)
    lock.write_text("pid=999999999", encoding="utf-8")
    state = account.advance_day(
        date(2026, 1, 5), {"510300.SH": BAR},
        targets={"510300.SH": 100}, signal_id="s1",
    )
    assert state["last_day"] == "2026-01-05"
    assert not lock.exists()


def test_advance_day_still_respects_a_live_lock(workdir: Path) -> None:
    # Recovery must not break mutual exclusion.
    account = _account(workdir)
    lock = _lock_of(account)
    lock.write_text("pid=" + str(os.getpid()), encoding="utf-8")
    with pytest.raises(FileExistsError):
        account.advance_day(
            date(2026, 1, 5), {"510300.SH": BAR},
            targets={"510300.SH": 100}, signal_id="s1",
        )


def test_lock_file_records_the_pid(workdir: Path) -> None:
    account = _account(workdir)
    # Hold the lock briefly and inspect what it wrote.
    from quant_research.trade.paper_validation import _exclusive

    lock = _lock_of(account)
    with _exclusive(account.path):
        assert lock.exists()
        assert "pid=" + str(os.getpid()) in lock.read_text(encoding="utf-8")
    assert not lock.exists()
