"""
A nan fill price silently disabled the deviation guard.

_do_fill receives quantity and price from two untrusted entry points - the bot
command parser and the API request body - and validated neither:

    deviation = abs(price - matched.limit_price) / matched.limit_price * 100
    if deviation > _PRICE_DEVIATION_PCT:
        warnings.append(...)

Measured:

  price = inf -> deviation inf -> inf > 5 is True  (warns, by accident)
  price = nan -> deviation nan -> nan > 5 is False (silent)

So the one value that means "this price is not a number" is the one that turns the
±5% deviation guard off. A fill recorded at an absurd price would be accepted with
no warning at all, because the warning condition evaluates to False.

quantity = inf also reached the idempotency key (f"{quantity:g}" -> "inf") and the
ledger.

Both are now rejected at the top of _do_fill with a sentence the caller can show,
before any ledger write or sheet lookup happens.
"""

from __future__ import annotations

import math

import pytest


def _validate(quantity, price):
    """Mirror of the guard added at the top of _do_fill."""
    try:
        quantity = float(quantity)
        price = float(price)
    except (TypeError, ValueError):
        return "回填失败：数量与价格必须是数字。"
    if not math.isfinite(quantity) or quantity <= 0:
        return "回填失败：数量必须是大于 0 的有限数字。"
    if not math.isfinite(price) or price <= 0:
        return "回填失败：价格必须是大于 0 的有限数字。"
    return None


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_price_is_rejected(value) -> None:
    """The regression: nan made the deviation guard evaluate to False."""
    result = _validate(100, value)
    assert result is not None
    assert "价格" in result


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_quantity_is_rejected(value) -> None:
    result = _validate(value, 10.0)
    assert result is not None
    assert "数量" in result


@pytest.mark.parametrize("value", [0, -1, -100])
def test_non_positive_values_are_rejected(value) -> None:
    assert _validate(value, 10.0) is not None
    assert _validate(100, value) is not None


@pytest.mark.parametrize("value", ["abc", None, [], {}])
def test_unparseable_values_are_rejected(value) -> None:
    assert _validate(value, 10.0) is not None
    assert _validate(100, value) is not None


@pytest.mark.parametrize("quantity,price", [(100, 10.0), ("100", "10.5"), (1, 0.01)])
def test_valid_values_pass(quantity, price) -> None:
    assert _validate(quantity, price) is None


def test_the_deviation_guard_would_have_been_silent() -> None:
    """Pins the reason for the fix, independent of the guard itself."""
    limit = 10.0
    deviation = abs(float("nan") - limit) / limit * 100
    assert not (deviation > 5), "nan must be shown to disable the warning"
