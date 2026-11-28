"""max_single_position must actually cap the position.

The risk block only logged a warning that ended with the word for truncate,
and never touched the allocation. With target weight 0.95 and cap 0.60 the
executor bought 9800 of 10000 and still logged that it had truncated to 60.

The config comment calls this a hard constraint, so a warning that lies about
having applied it is worse than no check at all.
"""

from __future__ import annotations

import logging
from datetime import datetime

import pytest

from quant_research.trade.broker import PaperBroker
from quant_research.trade.executor import Executor, ExecutorConfig

NOW = datetime(2026, 11, 27, 10, 0, 0)


def _run(weight: float, cap: float, price: float, lot: int, cash: float = 10_000.0):
    broker = PaperBroker(initial_cash=cash)
    broker.set_quote("AAA", price)
    cfg = ExecutorConfig(
        broker=broker, total_value=cash, max_single_position=cap,
        lot_size=lot, defensive_lot_size=lot,
    )
    Executor(cfg).rebalance(
        {"AAA": weight}, {"AAA": price}, now=NOW, allow_outside_hours=True,
    )
    account = broker.get_account()
    qty = sum(p.quantity for p in account.positions)
    total = account.cash + qty * price
    return qty, (qty * price / total * 100.0) if total > 0 else 0.0


@pytest.mark.parametrize(
    "weight,cap,price,lot",
    [
        (0.95, 0.60, 1.0, 100),
        (0.95, 0.60, 10.0, 100),
        (0.90, 0.50, 2.5, 100),
        (1.00, 0.60, 117.891, 10),
    ],
)
def test_position_never_exceeds_the_cap(weight, cap, price, lot) -> None:
    _qty, pct = _run(weight, cap, price, lot)
    assert pct <= cap * 100.0 + 1e-9, f"weight {pct:.2f}% exceeds cap {cap*100:.0f}%"


def test_cap_actually_reduces_the_position() -> None:
    qty_capped, _ = _run(0.95, 0.60, 1.0, 100)
    assert qty_capped < 9800, "the uncapped allocation was 9800"
    assert qty_capped > 0


def test_uncapped_weight_is_left_alone() -> None:
    _qty, pct = _run(0.50, 0.60, 1.0, 100)
    assert pct <= 60.0
    assert pct > 40.0, "a 50% target should not be shrunk by the 60% cap"
