"""
reconcile must compare, not just log.

The method docstring promised to check holdings against targets and poll fill
status. The body fetched the account and wrote one debug line. rebalance step 6
is commented as reconciliation and calls it, so the caller believed positions had
been verified when nothing had been read back.

In live trading an accepted order is not a fill: partial fills, rejections and
limit-locked symbols all leave a gap that only a read-back reveals.
"""

from __future__ import annotations

import datetime as dt

from quant_research.trade.broker import PaperBroker
from quant_research.trade.executor import Executor, ExecutorConfig

NOW = dt.datetime(2026, 11, 27, 10, 0, 0)


def _executor(cash: float = 100_000.0, price: float = 10.0) -> tuple[Executor, PaperBroker]:
    broker = PaperBroker(initial_cash=cash)
    broker.set_quote("AAA", price)
    cfg = ExecutorConfig(broker=broker, total_value=cash, max_single_position=1.0)
    return Executor(cfg), broker


def _holdings(broker: PaperBroker) -> dict[str, int]:
    return {p.symbol: p.quantity for p in broker.get_account().positions}


def test_no_diff_when_expectation_matches_reality() -> None:
    ex, broker = _executor()
    ex.rebalance({"AAA": 0.95}, {"AAA": 10.0}, now=NOW, allow_outside_hours=True)
    assert ex.reconcile(expected=_holdings(broker)) == {}


def test_shortfall_is_reported() -> None:
    ex, broker = _executor()
    ex.rebalance({"AAA": 0.95}, {"AAA": 10.0}, now=NOW, allow_outside_hours=True)
    real = _holdings(broker)["AAA"]
    diffs = ex.reconcile(expected={"AAA": real - 100})
    assert diffs == {"AAA": {"expected": real - 100, "actual": real}}


def test_expected_but_absent_symbol_is_reported() -> None:
    ex, _broker = _executor()
    diffs = ex.reconcile(expected={"BBB": 100})
    assert diffs == {"BBB": {"expected": 100, "actual": 0}}


def test_none_expectation_returns_no_diff() -> None:
    ex, _broker = _executor()
    assert ex.reconcile() == {}


def test_rebalance_leaves_no_diff_of_its_own() -> None:
    ex, broker = _executor()
    ex.rebalance({"AAA": 0.95}, {"AAA": 10.0}, now=NOW, allow_outside_hours=True)
    # The internal reconcile uses alloc.target_quantity; a clean paper fill
    # must match it exactly, so a second pass reports nothing.
    assert ex.reconcile(expected=_holdings(broker)) == {}
