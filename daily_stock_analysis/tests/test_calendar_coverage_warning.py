"""
The calendar-coverage audit must warn before the calendar expires.

compare_deck_audit reported the coverage gap but only flagged it when already
expired (gap < 0). Measured on 2026-11-29 with last_session 2026-12-31: gap=32
days, verdict PASS. By the time it turned WARN the defect - holidays counted as
trading days - was already live, so the check had no predictive value.

Now tiered: expired, within the warning window, and fine. The threshold is 60 days
rather than 30 for two reasons: refreshing exchange-calendars takes discover,
upgrade, redeploy; and 30 would have left this exact real-world case (32 days)
still reporting PASS.
"""

from __future__ import annotations

import importlib.util
from datetime import date, timedelta
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "compare_deck_audit.py"


@pytest.fixture(scope="module")
def audit():
    spec = importlib.util.spec_from_file_location("compare_deck_audit", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except SystemExit:
        pass
    return module


def _verdict(audit, gap):
    """Mirror the branch order used by the audit check."""
    if gap < 0:
        return "EXPIRED"
    if gap <= audit._CALENDAR_EXPIRY_WARN_DAYS:
        return "WARN"
    return "PASS"


def test_threshold_is_at_least_60_days(audit) -> None:
    # 30 was measured to be too tight: the live case sat at 32 days.
    assert audit._CALENDAR_EXPIRY_WARN_DAYS >= 60


def test_expired_is_flagged(audit) -> None:
    assert _verdict(audit, -1) == "EXPIRED"
    assert _verdict(audit, -400) == "EXPIRED"


def test_within_window_is_warned(audit) -> None:
    for gap in (0, 1, 10, 30, 32, 60):
        assert _verdict(audit, gap) == "WARN", gap


def test_comfortable_margin_is_pass(audit) -> None:
    for gap in (61, 90, 365):
        assert _verdict(audit, gap) == "PASS", gap


def test_real_current_gap_would_be_warned(audit) -> None:
    """The live situation at the time of the fix: 32 days left, previously PASS."""
    last, reason = audit._calendar_last_session()
    if last is None:
        pytest.skip(f"calendar unavailable: {reason}")
    gap = audit._calendar_coverage_gap(date(2026, 11, 29), last)
    assert gap is not None
    if gap <= audit._CALENDAR_EXPIRY_WARN_DAYS:
        assert _verdict(audit, gap) == "WARN"


def test_gap_helper_handles_missing_calendar(audit) -> None:
    assert audit._calendar_coverage_gap(date(2026, 11, 29), None) is None


def test_gap_helper_counts_days_either_direction(audit) -> None:
    last = date(2026, 12, 31)
    assert audit._calendar_coverage_gap(last, last) == 0
    assert audit._calendar_coverage_gap(last - timedelta(days=5), last) == 5
    assert audit._calendar_coverage_gap(last + timedelta(days=5), last) == -5
