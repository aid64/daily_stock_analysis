"""Every slice of a split order must be a whole number of lots.

split() divided quantity by n_slices with no regard for lot size:
9800 in 3 gave [3267, 3267, 3266], 150 in 2 gave [75, 75], 100 in 3 gave
[34, 33, 33]. A-share buys must be multiples of 100 shares, so every one of
those would be rejected by the exchange.

Production never hit this because the executor constructs OrderSplitter() with
the default n_slices=1, but the docstring advertises splitting once capital
grows - the first person to enable it would emit illegal orders.
"""

from __future__ import annotations

import pytest

from quant_research.trade.broker import Side
from quant_research.trade.executor import OrderSplitter


def _split(qty: int, n: int, lot: int) -> list[int]:
    orders = OrderSplitter(n_slices=n).split("AAA", Side.BUY, qty, 1.0, lot_size=lot)
    return [o.quantity for o in orders]


@pytest.mark.parametrize(
    "qty,n,lot",
    [(9800, 2, 100), (9800, 3, 100), (1000, 7, 100), (500, 2, 10), (3000, 4, 100)],
)
def test_every_slice_is_a_whole_lot(qty: int, n: int, lot: int) -> None:
    for q in _split(qty, n, lot):
        assert q % lot == 0, f"{q} is not a multiple of {lot}"


@pytest.mark.parametrize(
    "qty,n,lot",
    [(9800, 2, 100), (9800, 3, 100), (1000, 7, 100), (500, 2, 10), (150, 2, 100)],
)
def test_total_quantity_is_conserved(qty: int, n: int, lot: int) -> None:
    assert sum(_split(qty, n, lot)) == qty


def test_too_few_lots_falls_back_to_one_order() -> None:
    assert _split(150, 2, 100) == [150]
    assert _split(100, 3, 100) == [100]


def test_single_slice_is_untouched() -> None:
    assert _split(9800, 1, 100) == [9800]


def test_lot_size_one_keeps_legacy_behaviour() -> None:
    assert _split(150, 2, 1) == [150]
