"""
A failed lock write must not leak the file descriptor.

_exclusive opened the lock file, wrote the pid, then closed it - with no
protection between open and close. Measured on Windows by forcing os.write to
raise (the real error is WinError 32, file in use):

  before: fd still open after the exception
  after : no descriptor left behind

A long-running process that retries a failing lock would exhaust descriptors.
"""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from quant_research.trade.paper_validation import _exclusive


def _open_fds() -> set[int]:
    alive = set()
    for fd in range(3, 200):
        try:
            os.fstat(fd)
        except OSError:
            continue
        alive.add(fd)
    return alive


def test_write_failure_does_not_leak_a_descriptor(tmp_path: Path) -> None:
    target = tmp_path / "state.json"
    before = _open_fds()
    with patch("os.write", side_effect=OSError("disk full")):
        with pytest.raises(OSError):
            with _exclusive(target):
                pass
    leaked = _open_fds() - before
    assert not leaked, f"leaked descriptors: {sorted(leaked)}"


def test_write_failure_leaves_no_lock_file(tmp_path: Path) -> None:
    target = tmp_path / "state.json"
    with patch("os.write", side_effect=OSError("disk full")):
        with pytest.raises(OSError):
            with _exclusive(target):
                pass
    assert not target.with_suffix(target.suffix + ".lock").exists()


def test_normal_use_writes_pid_and_cleans_up(tmp_path: Path) -> None:
    target = tmp_path / "state.json"
    lock = target.with_suffix(target.suffix + ".lock")
    with _exclusive(target):
        assert lock.exists()
        assert f"pid={os.getpid()}" in lock.read_text(encoding="utf-8")
    assert not lock.exists()


def test_repeated_failures_do_not_accumulate_descriptors(tmp_path: Path) -> None:
    target = tmp_path / "state.json"
    before = _open_fds()
    for _ in range(20):
        with patch("os.write", side_effect=OSError("boom")):
            with pytest.raises(OSError):
                with _exclusive(target):
                    pass
    leaked = _open_fds() - before
    assert not leaked, f"leaked after 20 attempts: {sorted(leaked)}"
