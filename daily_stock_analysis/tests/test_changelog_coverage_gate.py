"""
The docs gate must notice a change that was never written down.

check_changelog() in scripts/check_docs.py only enforces the shape of the
[Unreleased] section: flat bullets, no ### headings. That gate was green through
twelve consecutive fix commits whose subjects appear nowhere in CHANGELOG - four
keywords with zero occurrences, the rest only "covered" by unrelated older entries.

--changelog-coverage closes that: it compares modified code files against the
presence of any [Unreleased] entry and warns when there is nothing. --strict-
changelog-coverage turns the warning into a failure for ci_gate.sh.

These tests pin the wiring and both branches, without depending on whether the
working tree happens to be dirty.
"""

from __future__ import annotations

import os
import pytest
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DSA = REPO_ROOT / "daily_stock_analysis"
SCRIPT = DSA / "scripts" / "check_docs.py"
CI_GATE = DSA / "scripts" / "ci_gate.sh"


def _run(*args: str) -> subprocess.CompletedProcess:
    # encoding="utf-8" is required: the child prints Chinese, and on this box the
    # default decode is GBK, which raises UnicodeDecodeError on the first CJK byte.
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(DSA), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120,
        env={**os.environ, "PYTHONIOENCODING": "utf8"},
    )


def test_flag_is_recognised() -> None:
    result = _run("--changelog-coverage")
    assert result.returncode in (0, 1), result.stderr
    assert "[docs-changelog]" in result.stdout, result.stdout


def test_reports_modified_code_files_or_says_none() -> None:
    out = _run("--changelog-coverage").stdout
    assert ("code file(s) modified" in out) or ("no uncommitted code changes" in out), out


def test_non_strict_never_fails_on_missing_entries() -> None:
    # Non-strict is a prompt, not a gate: exit 0 unless CHANGELOG is malformed.
    result = _run("--changelog-coverage")
    assert result.returncode == 0, result.stdout + result.stderr


def test_ci_gate_invokes_the_check() -> None:
    text = CI_GATE.read_text(encoding="utf-8")
    assert "--changelog-coverage" in text, (
        "ci_gate.sh no longer runs the changelog coverage check; the shape-only"
        " gate cannot notice an undocumented change"
    )


def test_shape_check_still_exists_alongside_it() -> None:
    # The two checks are complementary, not replacements.
    text = SCRIPT.read_text(encoding="utf-8")
    assert "def check_changelog()" in text
    assert "def _run_changelog_coverage(" in text


def test_docstring_records_why_it_exists() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    start = text.index("def _run_changelog_coverage(")
    window = text[start:start + 2000]
    assert "AGENTS.md" in window, "the check must cite the rule it enforces"


def test_base_ref_path_exists_for_ci() -> None:
    """In CI the checkout is clean, so git status alone finds nothing.

    Measured: `bash scripts/ci_gate.sh syntax` printed "no uncommitted code
    changes; nothing to check" on a clean tree - which is exactly what CI always
    has. The gate was green without ever inspecting a change.
    """
    text = SCRIPT.read_text(encoding="utf-8")
    assert "GITHUB_BASE_REF" in text, (
        "the CI code path disappeared; the gate is back to checking only an "
        "always-clean working tree"
    )


def test_base_ref_override_is_supported() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert "CHANGELOG_COVERAGE_BASE_REF" in text


def test_ci_mode_finds_changes_against_a_real_ref() -> None:
    # Only meaningful in a repo with history; skip otherwise.
    probe = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD~1"],
        cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30,
    )
    if probe.returncode != 0:
        pytest.skip("no parent commit to diff against")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--changelog-coverage"],
        cwd=str(DSA), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120,
        env={**os.environ, "PYTHONIOENCODING": "utf8",
             "CHANGELOG_COVERAGE_BASE_REF": "HEAD~1"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "code file(s) modified" in result.stdout
