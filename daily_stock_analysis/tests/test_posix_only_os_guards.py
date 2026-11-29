"""
Process-group helpers must not call POSIX-only os functions unguarded.

os.killpg, os.getpgid, os.setsid and os.getpgrp exist only on POSIX. On Windows the
attributes are absent, so calling them raises AttributeError - not OSError, not
ProcessLookupError - which the existing except clauses do not cover.

Measured on this machine (os.name == "nt"):

  hasattr(os, "killpg")  -> False
  _probe_process_group_alive(999999)             -> AttributeError
  codex_app_server_transport._process_group_alive -> AttributeError
  codex_tool_process._process_group_alive         -> AttributeError

agent_backend_status_service._run_codex_probe calls the first one unconditionally
on every probe (line 109), so every codex compatibility check raised on Windows.
In codex_tool_process the failure was swallowed by a broad except and surfaced as a
worker_error frame instead - quieter, but every tool call still failed with a
message about a missing os attribute.

These helpers now return False when the platform has no process groups. Callers
already fall back to process.poll()/terminate()/kill(), which is the correct
mechanism there.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

from src.agent.codex_app_server_transport import _process_group_alive as transport_alive
from src.agent.codex_tool_process import _process_group_alive as tool_alive
from src.services.agent_backend_status_service import (
    _probe_process_group_alive,
    _terminate_probe_process_group,
)


def test_platform_really_lacks_killpg_or_has_it() -> None:
    # Documents the premise instead of assuming it; on Linux CI this is True.
    assert hasattr(os, "killpg") == (os.name == "posix")


@pytest.mark.parametrize(
    "probe",
    [_probe_process_group_alive, transport_alive, tool_alive],
)
def test_probe_never_raises_for_a_missing_group(probe) -> None:
    assert probe(999999) is False


@pytest.mark.parametrize(
    "probe",
    [_probe_process_group_alive, transport_alive, tool_alive],
)
def test_probe_never_raises_for_a_nonpositive_id(probe) -> None:
    assert probe(0) is False


def test_terminate_reclaims_a_real_child() -> None:
    """The whole point of the helper: kill the child on whatever platform this is."""
    process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"],
    )
    try:
        time.sleep(0.3)
        _terminate_probe_process_group(process)
        process.wait(timeout=10)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
    assert process.poll() is not None


def test_guards_are_present_in_source() -> None:
    # Pin the guard itself: a refactor that drops it would still pass the
    # behavioural tests on POSIX CI.
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    for relative in (
        "src/services/agent_backend_status_service.py",
        "src/agent/codex_app_server_transport.py",
        "src/agent/codex_tool_process.py",
    ):
        text = (root / relative).read_text(encoding="utf-8")
        assert 'hasattr(os, "killpg")' in text, relative
