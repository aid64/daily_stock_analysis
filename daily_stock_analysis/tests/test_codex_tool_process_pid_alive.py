"""
Platform-safe pid liveness for the codex tool process.

_pid_alive used os.kill(pid, 0) with no platform guard. On Windows, asking about a
pid that does not exist raises OSError(WinError 87) instead of ProcessLookupError,
so the function blew up instead of returning False. It is called from the cleanup
path in _run()'s finally block, where an exception turns a tidy teardown into a
crash.

Measured before the fix: _pid_alive(999999999) -> OSError [WinError 87] 参数错误.

I also checked the scarier hypothesis first - that os.kill(pid, 0) terminates a
live process on Windows. It does not: a spawned child survived the probe. The real
defect is the exception on a missing pid.

Windows now goes through ctypes OpenProcess + GetExitCodeProcess, matching
src/core/market_review_lock.py and scripts/compare_deck_runner.py.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))

from src.agent.codex_tool_process import _pid_alive, _windows_pid_alive


def _spawn_sleeper():
    return subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def test_missing_pid_returns_false_instead_of_raising() -> None:
    # The regression this fix exists for.
    assert _pid_alive(999999999) is False


def test_zero_and_negative_pids_are_dead() -> None:
    assert _pid_alive(0) is False
    assert _pid_alive(-1) is False


def test_current_process_is_alive() -> None:
    assert _pid_alive(os.getpid()) is True


def test_live_child_is_alive() -> None:
    proc = _spawn_sleeper()
    try:
        time.sleep(0.3)
        assert _pid_alive(proc.pid) is True
    finally:
        proc.kill()
        proc.wait(timeout=10)


def test_exited_child_is_dead() -> None:
    proc = _spawn_sleeper()
    proc.kill()
    proc.wait(timeout=10)
    time.sleep(0.2)
    assert _pid_alive(proc.pid) is False


def test_probe_does_not_kill_a_live_child() -> None:
    # Guards the scariest possible failure mode: a liveness probe that has side
    # effects on the process it is inspecting.
    proc = _spawn_sleeper()
    try:
        time.sleep(0.3)
        _pid_alive(proc.pid)
        time.sleep(0.3)
        assert proc.poll() is None, "liveness probe terminated the target process"
    finally:
        proc.kill()
        proc.wait(timeout=10)


@pytest.mark.skipif(os.name != "nt", reason="Windows-specific probe")
def test_windows_helper_agrees_with_public_function() -> None:
    assert _windows_pid_alive(999999999) is False
    assert _windows_pid_alive(os.getpid()) is True
