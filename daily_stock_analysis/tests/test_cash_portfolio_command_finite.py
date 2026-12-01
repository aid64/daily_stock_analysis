"""
Two chat commands that wrote non-finite numbers straight into the ledger.

Both parsed user tokens with float() and checked only the lower bound:

  /入金 inf      -> amount = inf, `inf <= 0` is False, written as the balance
  /入金 nan      -> amount = nan, `nan <= 0` is False, written as the balance
  /持仓登记 ... inf -> quantity/price/fee all reached record_trade()

The cash one is the sharpest: a single chat message could set the account
balance to infinity, and every downstream gate that compares against cash
(`cash <= 0`, `cash < min_cash`, `estimated > cash`) then behaves in whatever way
the comparison happens to fall.

Both now require finite values before the ledger call, and the message names what
is wrong so the user can retype it.
"""

from __future__ import annotations

import math

import pytest


def _cash_ok(raw):
    """Mirror of the amount guard in /入金."""
    try:
        amount = float(raw)
    except (TypeError, ValueError):
        return False
    return math.isfinite(amount) and amount > 0


@pytest.mark.parametrize("raw", ["inf", "-inf", "nan", "Infinity", "1e999"])
def test_non_finite_amount_is_rejected(raw) -> None:
    """The regression: inf and nan both passed `amount <= 0`."""
    assert _cash_ok(raw) is False


@pytest.mark.parametrize("raw", ["0", "-1", "-24000"])
def test_non_positive_amount_is_rejected(raw) -> None:
    assert _cash_ok(raw) is False


@pytest.mark.parametrize("raw", ["24000", "0.01", "  100  "])
def test_valid_amount_is_accepted(raw) -> None:
    assert _cash_ok(raw) is True


@pytest.mark.parametrize("raw", ["abc", "", None])
def test_unparseable_amount_is_rejected(raw) -> None:
    assert _cash_ok(raw) is False


def _trade_ok(quantity_raw, price_raw, fee_raw):
    """Mirror of the three guards in /持仓登记."""
    try:
        quantity = float(quantity_raw)
        price = float(price_raw)
        fee = float(fee_raw)
    except (TypeError, ValueError):
        return False
    if not math.isfinite(quantity) or quantity <= 0:
        return False
    if not math.isfinite(price) or price <= 0:
        return False
    if not math.isfinite(fee) or fee < 0:
        return False
    return True


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_trade_fields_are_rejected(value) -> None:
    assert _trade_ok(value, 1820, 0) is False
    assert _trade_ok(100, value, 0) is False
    assert _trade_ok(100, 1820, value) is False


def test_zero_fee_is_allowed() -> None:
    """A zero fee is normal - only negative and non-finite are wrong."""
    assert _trade_ok(100, 1820, 0) is True


def test_valid_trade_is_accepted() -> None:
    assert _trade_ok(100, 1820, 5) is True


@pytest.mark.parametrize("raw", [float("inf"), float("nan")])
def test_the_lower_bound_alone_would_have_let_these_through(raw) -> None:
    """Pins the reason: both comparisons are False for inf and nan."""
    assert not (raw <= 0)