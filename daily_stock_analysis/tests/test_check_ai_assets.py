"""Regression tests for scripts/check_ai_assets.py.

The script is a blocking gate in the ai-governance CI job. These tests pin
the success output on the real repository and the fail-fast contract for the
first two preconditions, using a throwaway repository skeleton so a negative
case never depends on mutating the checkout.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_ai_assets.py"
PROJECT_ROOT = SCRIPT.parents[1]


def _run(script: Path, cwd: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(script)],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )


def _skeleton(tmp_path: Path) -> Path:
    """Mirror the real layout so ROOT resolves to the temporary repo root."""
    repo = tmp_path / "repo"
    script = repo / "daily_stock_analysis" / "scripts" / "check_ai_assets.py"
    script.parent.mkdir(parents=True)
    shutil.copy2(SCRIPT, script)
    return repo


def test_repository_assets_pass() -> None:
    result = _run(SCRIPT, PROJECT_ROOT)
    assert result.returncode == 0, (result.stdout or "") + (result.stderr or "")
    assert "[ai-assets] OK" in (result.stdout or "")


def test_missing_agents_md_fails(tmp_path: Path) -> None:
    repo = _skeleton(tmp_path)
    script = repo / "daily_stock_analysis" / "scripts" / "check_ai_assets.py"
    (repo / "CLAUDE.md").write_text("AGENTS.md", encoding="utf-8")
    result = _run(script, repo)
    assert result.returncode == 1
    assert "canonical AGENTS.md is missing" in (result.stderr or "")


def test_missing_claude_md_fails(tmp_path: Path) -> None:
    repo = _skeleton(tmp_path)
    script = repo / "daily_stock_analysis" / "scripts" / "check_ai_assets.py"
    (repo / "AGENTS.md").write_text("# AGENTS.md" + chr(10), encoding="utf-8")
    result = _run(script, repo)
    assert result.returncode == 1
    assert "CLAUDE.md is missing" in (result.stderr or "")
