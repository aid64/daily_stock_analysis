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

from datetime import date, datetime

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


def _do_buy_at_validation(symbol_raw, **kwargs):
    """Call _do_buy with the two disk-backed gates stubbed out.

    2026-12-01: the original tests called _do_buy directly, so they read
    output/trading_halt.json and output/order_sheets/<today> from disk. Alone they
    passed; in the full suite another test had left different state behind, the
    function returned at gate ② ("今日还没有操作单") and never reached the price
    or quantity validation these cases are about - 5 failures that reproduced
    only in the full run. The gates are real behaviour and stay tested elsewhere;
    here they must not decide the outcome.
    """
    from unittest.mock import patch

    from src.services.order_sheet_service import OrderSheet

    today = date.today().isoformat()
    sheet = OrderSheet(
        sheet_id=f"test-sheet-{today}",
        trade_date=today,
        created_at=datetime.now().isoformat(timespec="seconds"),
        orders=[],
        holds=[],
        fills={},
    )
    with (
        patch(
            "src.services.trading_halt_service.halt_status",
            return_value={"halted": False},
        ),
        patch(
            "src.services.order_sheet_service.load_latest_sheet",
            return_value=sheet,
        ),
    ):
        return _do_buy(symbol_raw, **kwargs)


@pytest.mark.parametrize("price", [float("nan"), float("inf"), float("-inf")])
def test_do_buy_rejects_non_finite_price_with_a_sentence(price) -> None:
    result = _do_buy_at_validation("600519", quantity=100, price=price)
    assert isinstance(result, str)
    assert "有限" in result
    # No traceback vocabulary, no nonsense cap message.
    assert "inf" not in result or "有限" in result


@pytest.mark.parametrize("quantity", [float("nan"), float("inf")])
def test_do_buy_rejects_non_finite_quantity_with_a_sentence(quantity) -> None:
    result = _do_buy_at_validation("600519", quantity=quantity, price=10.0)
    assert isinstance(result, str)
    assert "正整数" in result
