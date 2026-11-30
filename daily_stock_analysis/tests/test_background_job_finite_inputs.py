"""
Two more non-finite inputs on background-job paths.

1. bond_new_issue_calendar.upcoming_reminders:

       span = max(1, min(int(days), 7))
       try:
           records = self._fetch_calendar()

   The int() sits one line ABOVE the try, so days=inf raised OverflowError and
   days=nan raised ValueError with nothing to catch them - the whole summary
   aborted before the guarded fetch even started.

2. event_arbitrage_monitor._current_price:

       value = float(pair["value"].iloc[0])
       return value if value > 0 else None

   inf passes `value > 0` and is returned as the current price, then flows into
   the premium calculation.

Both fixed; the calendar clamps to a one-day span, the price lookup rejects.
"""

from __future__ import annotations

from datetime import date

import pytest

from src.services.bond_new_issue_calendar import BondNewIssueCalendarService


def _calendar():
    calendar = BondNewIssueCalendarService.__new__(BondNewIssueCalendarService)
    calendar.now_provider = lambda: date(2026, 1, 5)
    calendar._fetch_calendar = lambda: []
    return calendar


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_days_does_not_abort_the_summary(value) -> None:
    """The regression: int(days) raised before the guarded fetch was reached."""
    calendar = _calendar()
    seen = []
    calendar._collect_reminders = lambda day, records=None: seen.append(day) or []

    assert calendar.upcoming_reminders(value) == []
    assert len(seen) == 1, "a bad span must clamp to one day, not skip the work"


@pytest.mark.parametrize("days,expected", [(1, 1), (3, 3), (7, 7), (30, 7), (0, 1)])
def test_normal_days_still_clamps_to_the_documented_range(days, expected) -> None:
    calendar = _calendar()
    seen = []
    calendar._collect_reminders = lambda day, records=None: seen.append(day) or []

    calendar.upcoming_reminders(days)
    assert len(seen) == expected
