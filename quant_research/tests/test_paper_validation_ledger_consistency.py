"""
A ledger claiming last_day with no events must say so, not raise IndexError.

advance_day compared the incoming payload hash against state["events"][-1]
whenever the day matched last_day. If the ledger has last_day set but an empty
events list - hand-edited, truncated mid-write, or produced by an older schema -
that indexing raised "IndexError: list index out of range", which says nothing
about what is actually wrong.

It is now an explicit ValueError naming the inconsistency.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from quant_research.trade.paper_validation import PaperAccount, _fingerprint, _save


def _ledger(path: Path, **overrides) -> Path:
    state = {
        "schema": "etf_paper_account_v1",
        "mode": "paper_only",
        "strategy_id": "s",
        "strategy_config": {},
        "config_hash": _fingerprint({}),
        "universe": ["510300.SH"],
        "initial_cash": 10000.0,
        "cash": 10000.0,
        "start_date": "2026-01-01",
        "last_day": "2026-01-05",
        "fees": {
            "commission": 0.0001, "min_commission": 5.0, "slippage": 0.001,
            "stamp_duty": 0.0, "transfer_fee": 0.0,
        },
        "positions": {}, "fills": [], "pending": None,
        "events": [], "equity_curve": [],
    }
    state.update(overrides)
    _save(path, state)
    return path


BAR = {"open": 4.0, "high": 4.1, "low": 3.9, "close": 4.05, "volume": 100000}


def test_last_day_without_events_raises_a_clear_error(tmp_path: Path) -> None:
    path = _ledger(tmp_path / "acct.json")
    account = PaperAccount(path)
    with pytest.raises(ValueError) as excinfo:
        account.advance_day(date(2026, 1, 5), {"510300.SH": BAR})
    message = str(excinfo.value)
    assert "no settled events" in message
    assert "inconsistent" in message
    assert not isinstance(excinfo.value, IndexError)


def test_last_day_with_events_still_compares_the_hash(tmp_path: Path) -> None:
    path = _ledger(
        tmp_path / "acct.json",
        events=[{"day": "2026-01-05", "input_hash": "deadbeef"}],
    )
    account = PaperAccount(path)
    with pytest.raises(ValueError) as excinfo:
        account.advance_day(date(2026, 1, 5), {"510300.SH": BAR})
    assert "Changed data for a settled session" in str(excinfo.value)


def test_earlier_day_still_rejected_before_the_event_check(tmp_path: Path) -> None:
    path = _ledger(tmp_path / "acct.json")
    account = PaperAccount(path)
    with pytest.raises(ValueError) as excinfo:
        account.advance_day(date(2026, 1, 2), {"510300.SH": BAR})
    assert "backwards" in str(excinfo.value)
