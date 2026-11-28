"""Pin how value_positions treats holdings it cannot value.

The docstring used to claim a symbol without an asset-class mapping was
"valued at cost". It never was - the loop hits `continue` and the position
contributes nothing to market_value. Measured: one lot costing 5000 with
cash 1000 returns equity 1000.00, not 6000.00.

Skipping is the right behaviour (an unknown asset must not be silently treated
as a priced stock), but callers have to know that equity alone is not the
answer - fully_valued / unvalued carry the truth. These tests fix that
contract so neither the code nor the comment can drift back.
"""

from __future__ import annotations

from datetime import date

from src.core.paper_execution import AssetClass, Lot, Quote, value_positions

DAY = date(2026, 11, 27)


def _lot(symbol: str = "UNKNOWN", qty: int = 100, price: float = 50.0) -> Lot:
    return Lot(symbol, qty, price, DAY)


def test_missing_asset_class_is_excluded_from_equity():
    result = value_positions(
        cash=1000.0,
        lots=[_lot()],
        quotes={"UNKNOWN": Quote("UNKNOWN", 60.0, 59.0)},
        symbol_asset_class={},
    )
    assert result.market_value == 0.0, "unmapped position must not be priced"
    assert result.equity == 1000.0, "equity is cash only when nothing is valued"
    assert result.unvalued == {"UNKNOWN": "no_asset_class"}
    assert result.fully_valued is False


def test_missing_asset_class_does_not_fall_back_to_cost():
    result = value_positions(
        1000.0, [_lot()], {"UNKNOWN": Quote("UNKNOWN", 60.0, 59.0)}, symbol_asset_class={}
    )
    # cost would be 100 * 50 = 5000; the old docstring claimed this was used.
    assert result.market_value != 5000.0


def test_mapped_position_is_priced_from_quote():
    result = value_positions(
        1000.0,
        [_lot("600519", 100, 1700.0)],
        {"600519": Quote("600519", 1800.0, 1790.0)},
        symbol_asset_class={"600519": AssetClass.STOCK},
    )
    assert result.market_value == 180000.0
    assert result.equity == 181000.0
    assert result.fully_valued is True


def test_stale_quote_is_unvalued_not_costed():
    result = value_positions(
        0.0,
        [_lot("600519", 100, 1700.0)],
        {"600519": Quote("600519", 1800.0, 1790.0, is_stale=True)},
        symbol_asset_class={"600519": AssetClass.STOCK},
    )
    assert result.market_value == 0.0
    assert result.unvalued == {"600519": "stale"}
