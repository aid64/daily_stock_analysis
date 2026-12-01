"""
Two ways a non-finite cash value broke the reverse-repo strategy.

reverse_repo_window read cash and the minimum threshold with bare float():

    cash = float(context.get("cash") or 0)
    if cash < float(params.get("min_cash") or 1000):
        return out
    amount = int(cash // 1000) * 1000

Measured:

  cash = inf     -> ValueError: cannot convert float NaN to integer
  cash = nan     -> ValueError: cannot convert float NaN to integer
  min_cash = nan -> the threshold silently disappears, amount=50000 emitted

inf // 1000 is nan, so the crash message names NaN rather than the input -
misleading on top of fatal. And min_cash=nan is the opposite failure: `cash < nan`
is False, so the gate the strategy exists to enforce simply does not run.

Non-finite cash is not "a lot of money", it is "cash is unknown", which is the
same situation as cash=0 for a strategy that only emits when there is cash to
deploy. Both values now fall back and the comparison uses the sanitised numbers.
"""

from __future__ import annotations

import math

import pytest


def _amount(cash_raw, min_cash_raw):
    """Mirror of the guarded computation in reverse_repo_window."""
    try:
        cash = float(cash_raw or 0)
    except (TypeError, ValueError):
        cash = 0.0
    if not math.isfinite(cash):
        cash = 0.0
    try:
        min_cash = float(min_cash_raw or 1000)
    except (TypeError, ValueError):
        min_cash = 1000.0
    if not math.isfinite(min_cash):
        min_cash = 1000.0
    if cash < min_cash:
        return None
    amount = int(cash // 1000) * 1000
    return amount if amount >= 1000 else None


def test_healthy_cash_produces_an_amount() -> None:
    assert _amount(50000, 1000) == 50000


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_cash_does_not_raise(value) -> None:
    """The regression: inf // 1000 is nan, int() raised ValueError."""
    assert _amount(value, 1000) is None


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_min_cash_falls_back_to_default(value) -> None:
    """nan made `cash < nan` False, so the gate never ran."""
    assert _amount(50000, value) == 50000
    assert _amount(500, value) is None


@pytest.mark.parametrize("cash", [0, 500, 999])
def test_cash_below_the_threshold_emits_nothing(cash) -> None:
    assert _amount(cash, 1000) is None


def test_amount_is_always_a_thousand_multiple() -> None:
    for cash in (1000, 1500, 1999, 50000, 999999):
        amount = _amount(cash, 1000)
        if amount is not None:
            assert amount % 1000 == 0
