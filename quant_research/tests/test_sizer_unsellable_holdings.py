"""Unsellable holdings must stay in the target, not vanish from it.

sell_proceeds assumed the full (current - target) gap could be sold, ignoring
avail. Meanwhile the executor truncates the sell diff to avail, so a frozen
position produced no sell order at all - while target_quantity had already
dropped the symbol. Target said "not held", the account said "held", and the
only trace was a reconcile warning after the fact.

Measured: AAA 9800 held with avail=0, target switched to BBB -> orders were
[BUY BBB 100], AAA never sold, cash 1890 -> 884, two positions held.
"""

from __future__ import annotations

from quant_research.trade.sizer import Position, Target, integer_lot_allocate

PRICES = {"AAA": 10.0, "BBB": 10.0}


def _alloc(avail: int, cash: float = 1890.0):
    current = {"AAA": Position("AAA", 9800, avail, 10.0)}
    targets = [Target("BBB", 1.0, 10.0, lot_size=100)]
    return integer_lot_allocate(
        targets, cash=cash, current=current, total_value=100_000.0,
        lot_buffer=0.98, extra_prices=PRICES,
    )


def test_frozen_position_stays_in_target() -> None:
    alloc = _alloc(avail=0)
    assert alloc.target_quantity.get("AAA") == 9800


def test_fully_sellable_position_leaves_target() -> None:
    alloc = _alloc(avail=9800)
    assert "AAA" not in alloc.target_quantity


def test_partially_frozen_keeps_only_the_unsellable_part() -> None:
    alloc = _alloc(avail=4000)
    assert alloc.target_quantity.get("AAA") == 5800


def test_frozen_position_produces_no_buy_from_its_proceeds() -> None:
    # With nothing sellable, the buy must be limited to existing cash.
    frozen = _alloc(avail=0).target_quantity.get("BBB", 0)
    sellable = _alloc(avail=9800).target_quantity.get("BBB", 0)
    assert frozen < sellable


def test_sellable_proceeds_are_fully_usable() -> None:
    alloc = _alloc(avail=9800)
    assert alloc.target_quantity.get("BBB", 0) > 9000
