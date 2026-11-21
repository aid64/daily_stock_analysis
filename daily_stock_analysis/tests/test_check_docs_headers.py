"""Regression tests for the header checks in scripts/check_docs.py."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_docs.py"
PROJECT_ROOT = SCRIPT.parents[1]
SUMMARY = re.compile(r"\[docs-headers\] checked=(\d+) exempt=(\d+) missing=(\d+)")
EXEMPT_MARKERS = (
    "reports/report_",
    ".trae/",
    ".workbuddy/",
    ".zcode/",
    ".agents/",
    ".claude/",
    "tests/fixtures/",
    "ISSUE_TEMPLATE",
    "PULL_REQUEST_TEMPLATE",
)


def _run(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )


def _stats(result: subprocess.CompletedProcess) -> dict:
    match = SUMMARY.search(result.stdout or "")
    assert match, "missing summary: " + (result.stdout or "") + (result.stderr or "")
    keys = ("checked", "exempt", "missing")
    return dict(zip(keys, [int(x) for x in match.groups()]))


def test_report_mode_never_blocks() -> None:
    result = _run("--headers")
    assert result.returncode == 0
    assert _stats(result)["checked"] > 0


def test_strict_mode_follows_missing_count() -> None:
    result = _run("--strict-headers")
    assert result.returncode == (1 if _stats(result)["missing"] else 0)


def test_exempt_targets_are_not_reported() -> None:
    result = _run("--headers")
    reported = [line for line in (result.stdout or "").splitlines() if line.startswith("  - ")]
    offenders = [line for line in reported if any(marker in line for marker in EXEMPT_MARKERS)]
    assert not offenders, offenders


def test_gate_still_passes() -> None:
    result = _run("--check")
    assert result.returncode == 0, (result.stdout or "") + (result.stderr or "")
