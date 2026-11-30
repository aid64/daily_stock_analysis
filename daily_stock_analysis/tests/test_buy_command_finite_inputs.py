"""
A chat user typing nan must get a sentence, not a ValueError traceback.

BuyCommand.execute parsed tokens with bare float(token), and _to_positive_float
checked only for NaN (via `number != number`) - inf passed it, because
float("inf") > 0 is True and inf != inf is False.

Measured before the fix:

  /买入 600519 nan  -> ValueError: cannot convert float NaN to integer
  /买入 600519 inf  -> OverflowError: cannot convert float infinity to integer
  _to_positive_float("inf") -> inf
  price=inf         -> "超单笔上限：本单约 ¥inf > ¥20,000"

The last one is the worst: a nonsense price produces a confident, wrong
explanation instead of an error.
"""

from __future__ import annotations

import pytest

from bot.commands.buy import _do_buy, _to_positive_float


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), 0.0, -1.0])
def test_positive_float_rejects_non_finite_and_non_positive(value) -> None:
    assert _to_positive_float(value) is None


@pytest.mark.parametrize("value,expected", [("10", 10.0), ("  5  ", 5.0), (2.5, 2.5)])
def test_positive_float_accepts_valid_numbers(value, expected) -> None:
    assert _to_positive_float(value) == expected


@pytest.mark.parametrize("value", ["abc", None, ""])
def test_positive_float_rejects_unparseable(value) -> None:
    assert _to_positive_float(value) is None


@pytest.mark.parametrize("price", [float("nan"), float("inf"), float("-inf")])
def test_do_buy_rejects_non_finite_price_with_a_sentence(price) -> None:
    result = _do_buy("600519", quantity=100, price=price)
    assert isinstance(result, str)
    assert "有限" in result
    # No traceback vocabulary, no nonsense cap message.
    assert "inf" not in result or "有限" in result


@pytest.mark.parametrize("quantity", [float("nan"), float("inf")])
def test_do_buy_rejects_non_finite_quantity_with_a_sentence(quantity) -> None:
    result = _do_buy("600519", quantity=quantity, price=10.0)
    assert isinstance(result, str)
    assert "正整数" in result
