"""
Trading-day gap must not log one fail-open warning per day outside the calendar.

exchange_calendars ships a bounded XSHG calendar (measured: first=2006-11-29,
last=2026-12-31). _count_trading_days_gap walked day by day calling
is_market_open(), which fail-opens on any date outside that window - and logs a
warning each time.

Measured before the fix:

    2026-12-20 -> 2027-01-15 : gap=24,  15 warnings
    2027-01-01 -> 2028-01-01 : gap=365, 365 warnings
    2000-01-03 -> 2026-11-27 : gap=7380, 2521 warnings

The count itself degraded sensibly (natural days), but a year of drift means a
year of warnings, and a report dated 2000 buried the log.

_count_trading_days_gap_bounded probes the calendar bounds once and degrades in a
single step. In-range intervals keep the exact trading-day behaviour.
"""

from __future__ import annotations

import logging
from datetime import date

import pytest

from src.services.strategy_intake import (
    _count_trading_days_gap,
    _count_trading_days_gap_bounded,
)


@pytest.fixture
def fail_open_warnings(caplog):
    """Count fail-open warnings emitted while a call runs."""

    def _run(fn, *args, **kwargs):
        with caplog.at_level(logging.WARNING, logger="src.core.trading_calendar"):
            caplog.clear()
            result = fn(*args, **kwargs)
        hits = [r for r in caplog.records if "fail-open" in r.getMessage()]
        return result, len(hits)

    return _run


def test_in_range_interval_still_counts_trading_days() -> None:
    # 2026-11-20 Fri -> 2026-11-27 Fri: one trading week, 7 natural days.
    assert _count_trading_days_gap_bounded("2026-11-20", today=date(2026, 11, 27)) == 5


def test_in_range_interval_emits_no_warning(fail_open_warnings) -> None:
    _, warnings = fail_open_warnings(
        _count_trading_days_gap_bounded, "2026-11-20", today=date(2026, 11, 27)
    )
    assert warnings == 0


def test_beyond_calendar_end_degrades_in_one_step(fail_open_warnings) -> None:
    # This is the regression: the old path emitted one warning per day.
    gap, warnings = fail_open_warnings(
        _count_trading_days_gap_bounded, "2026-12-20", today=date(2027, 1, 15)
    )
    assert gap == (date(2027, 1, 15) - date(2026, 12, 20)).days
    assert warnings == 0, f"expected no per-day fail-open warnings, got {warnings}"


def test_before_calendar_start_degrades_in_one_step(fail_open_warnings) -> None:
    # The lower bound matters too: a report dated 2000 walked 2521 out-of-range
    # days and logged a warning for each.
    gap, warnings = fail_open_warnings(
        _count_trading_days_gap_bounded, "2000-01-03", today=date(2026, 11, 27)
    )
    assert gap == (date(2026, 11, 27) - date(2000, 1, 3)).days
    assert warnings == 0, f"expected no per-day fail-open warnings, got {warnings}"


def test_bounded_matches_unbounded_inside_the_calendar() -> None:
    # The bounded wrapper must not change in-range results.
    for as_of, today in [
        ("2026-11-20", date(2026, 11, 27)),
        ("2026-11-02", date(2026, 11, 27)),
        ("2026-12-01", date(2026, 12, 31)),
    ]:
        assert (
            _count_trading_days_gap_bounded(as_of, today=today)
            == _count_trading_days_gap(as_of, today=today)
        ), as_of


def test_future_or_equal_date_returns_zero() -> None:
    today = date(2026, 11, 27)
    assert _count_trading_days_gap_bounded("2026-11-27", today=today) == 0
    assert _count_trading_days_gap_bounded("2026-12-01", today=today) == 0


def test_invalid_date_returns_none() -> None:
    assert _count_trading_days_gap_bounded("not-a-date") is None
    assert _count_trading_days_gap_bounded(None) is None
