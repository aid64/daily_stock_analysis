"""
Target weights are strategy output; out-of-range values must be rejected.

integer_lot_allocate never validated them. Measured:

  nan   -> ValueError: cannot convert float NaN to integer (from int())
  inf   -> inf/inf = nan, same ValueError
  -0.5  -> that symbol silently dropped, and because total_weight shrank the
           remaining symbols were mis-sized: with -0.5 and 1.5, BBB should get
           150 units and got 100
  all 0 -> total_weight fell back to 1.0 via `or 1.0`, every desired became 0,
           and the function returned an empty target - a silent full liquidation

The negative-weight case is the dangerous one: no exception, no warning, just a
position table that looks plausible and is wrong.
"""

from __future__ import annotations

import pytest

from quant_research.trade.sizer import Position, Target, integer_lot_allocate


@pytest.mark.parametrize("weight", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_weight_is_rejected(weight) -> None:
    with pytest.raises(ValueError) as excinfo:
        integer_lot_allocate(
            [Target("AAA.SH", weight, 4.0, 100)],
            cash=1000.0, current={}, total_value=10000.0,
        )
    assert "must be finite" in str(excinfo.value)
    assert "AAA.SH" in str(excinfo.value)


def test_negative_weight_is_rejected() -> None:
    with pytest.raises(ValueError) as excinfo:
        integer_lot_allocate(
            [Target("AAA.SH", -0.5, 4.0, 100), Target("BBB.SH", 1.5, 5.0, 100)],
            cash=1000.0, current={}, total_value=10000.0,
        )
    assert "must be non-negative" in str(excinfo.value)
    assert "-0.5" in str(excinfo.value)


def test_all_zero_weights_do_not_silently_liquidate() -> None:
    held = {"AAA.SH": Position("AAA.SH", 1000, 1000, 4.0)}
    with pytest.raises(ValueError) as excinfo:
        integer_lot_allocate(
            [Target("AAA.SH", 0.0, 4.0, 100)],
            cash=1000.0, current=held, total_value=10000.0,
        )
    assert "sum to zero" in str(excinfo.value)


def test_positive_weights_still_allocate() -> None:
    result = integer_lot_allocate(
        [Target("AAA.SH", 1.0, 4.0, 100), Target("BBB.SH", 1.0, 5.0, 100)],
        cash=1000.0, current={}, total_value=10000.0,
    )
    assert result.target_quantity == {"AAA.SH": 100, "BBB.SH": 100}


def test_empty_targets_still_return_empty() -> None:
    held = {"AAA.SH": Position("AAA.SH", 1000, 1000, 4.0)}
    result = integer_lot_allocate([], cash=1000.0, current=held, total_value=10000.0)
    assert result.target_quantity == {}


def test_zero_price_target_is_skipped_not_raised() -> None:
    # A missing quote is a data problem, handled by skipping the symbol.
    result = integer_lot_allocate(
        [Target("AAA.SH", 1.0, 0.0, 100)],
        cash=1000.0, current={}, total_value=10000.0,
    )
    assert result.target_quantity == {}
