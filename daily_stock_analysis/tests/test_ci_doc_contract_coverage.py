"""
Every doc a backend test reads must trigger the backend suite in CI.

ci.yml decides whether to run backend-tests via two path filters. Markdown is
excluded from backend_non_web, so a doc only triggers the suite if it is listed in
backend_contract_assets. That list is hand-maintained.

Measured: tests/test_strategy_autostop_wiring_status.py:58 reads
docs/strategy-catalog.md and asserts three strings in it, but the file was not in
backend_contract_assets. Editing those strings would have broken the suite while CI
reported backend: false and skipped it entirely.

This test derives the requirement instead of restating the list: it scans the test
tree for docs/*.md paths that are actually read, then asserts each one is covered by
the filter. Adding a new doc-reading test without updating ci.yml now fails here.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CI_YML = REPO_ROOT.parent / ".github" / "workflows" / "ci.yml"
TESTS = REPO_ROOT / "tests"

# Docs whose content is only mentioned in comments or used as a diff fixture, never
# read for assertions. Each entry needs a reason; an unexplained exclusion is how the
# original gap would come back.
NOT_READ = {
    # test_ci_workflow_contract.py asserts this doc does NOT trigger the suite.
    "CONTRIBUTING.md",
    # Only referenced in prose comments (test_account_decision_service.py,
    # test_concentration_strategy.py); never opened.
    "decision-layer-changelog.md",
}


def _read_doc_references() -> set[str]:
    """Return docs/*.md names that some test actually reads."""
    # Path separators appear as / or \\ in the tree; match either.
    # Two spellings occur in the tree: the Path form ("docs" / "x.md") and the
    # literal form (docs/x.md). Match both.
    patterns = (
        re.compile(r'"docs"[ ]*/[ ]*"([A-Za-z0-9_.-]+[.]md)"'),
        re.compile("docs[/\\\\]([A-Za-z0-9_.-]+[.]md)"),
    )
    found: set[str] = set()
    for path in TESTS.rglob("test_*.py"):
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if not ("read_text" in line or "open(" in line):
                continue
            for pattern in patterns:
                for match in pattern.finditer(line):
                    found.add(match.group(1))
    return found


def _contract_asset_line() -> str:
    text = CI_YML.read_text(encoding="utf-8")
    marker = "backend_contract_assets:"
    start = text.index(marker)
    # The single brace-pattern line follows the two comment lines.
    for line in text[start:].splitlines():
        if "daily_stock_analysis/docs/" in line:
            return line
    raise AssertionError("backend_contract_assets pattern not found")


def test_every_read_doc_is_in_the_contract_asset_filter() -> None:
    read_docs = _read_doc_references() - NOT_READ
    assert read_docs, "the scanner found no doc reads; it has drifted"
    line = _contract_asset_line()
    missing = sorted(
        name for name in read_docs
        if f"daily_stock_analysis/docs/{name}" not in line
    )
    assert not missing, (
        "these docs are read by backend tests but absent from "
        "backend_contract_assets, so editing them skips the suite in CI: "
        + repr(missing)
    )


def test_strategy_catalog_specifically_is_covered() -> None:
    # The regression that motivated this file.
    assert "daily_stock_analysis/docs/strategy-catalog.md" in _contract_asset_line()


def test_exclusions_stay_documented() -> None:
    assert "CONTRIBUTING.md" in NOT_READ
    assert "decision-layer-changelog.md" in NOT_READ
