"""
Session boundaries are half-open: the closing instant is already closed.

Both ranges used inclusive bounds, so 11:30:00 and 15:00:00 reported the
market as open. Those are the closing instants - nothing trades after them.

The existing tests only sampled 10:00, 12:00, 20:00 and a Sunday, all strictly
inside or outside a range, so the edges were never exercised.
"""

from __future__ import annotations

import datetime as dt

import pytest

from quant_research.trade.executor import MarketClock

CLOCK = MarketClock()


def _at(hh: int, mm: int, ss: int = 0) -> dt.datetime:
    return dt.datetime(2026, 11, 27, hh, mm, ss)  # a Friday


@pytest.mark.parametrize(
    "moment",
    [_at(9, 30), _at(10, 0), _at(11, 29, 59), _at(13, 0), _at(14, 59, 59)],
)
def test_open_inside_the_sessions(moment: dt.datetime) -> None:
    assert CLOCK.is_open(moment) is True


@pytest.mark.parametrize(
    "moment",
    [
        _at(9, 29, 59),
        _at(11, 30),      # morning close
        _at(11, 30, 1),
        _at(12, 59, 59),
        _at(15, 0),       # afternoon close
        _at(15, 0, 1),
    ],
)
def test_closed_at_and_after_the_close(moment: dt.datetime) -> None:
    assert CLOCK.is_open(moment) is False


def test_weekend_is_closed() -> None:
    assert CLOCK.is_open(dt.datetime(2026, 11, 28, 10, 0)) is False  # Saturday
    assert CLOCK.is_open(dt.datetime(2026, 11, 29, 14, 0)) is False  # Sunday
