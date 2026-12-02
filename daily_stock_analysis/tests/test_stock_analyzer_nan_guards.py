"""
pandas NaN went through float() and became result.current_price = nan.

The analyser read the latest bar with:

    result.current_price = float(latest["close"])
    result.ma5 = float(latest["MA5"])
    ...

Measured:

  float(np.nan) -> nan      (no exception)
  float(np.inf) -> inf      (no exception)

And once current_price is nan, both `p > 0` and `p < 0` are False. Every downstream
judgement that asks whether the price is above or below something - trend, bias,
stop level - silently answers "neither", which the rest of the code reads as a
neutral observation rather than a missing input.

This file already had one fillna for RSI (`rsi.fillna(50)`), so the author knew the
columns could contain NaN. The close/MA block was simply not covered.

Now goes through _finite_or_none, which returns None for anything not finite.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from src.stock_analyzer import _finite_or_none


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf, float("nan"), float("inf")])
def test_non_finite_becomes_none(value) -> None:
    """The regression: nan propagated into current_price without raising."""
    assert _finite_or_none(value) is None


@pytest.mark.parametrize("value,expected", [(10.5, 10.5), (np.float64(12.25), 12.25), (0, 0.0), (-1.5, -1.5)])
def test_finite_values_are_kept(value, expected) -> None:
    assert _finite_or_none(value) == expected


@pytest.mark.parametrize("value", [None, "abc", [], {}])
def test_unparseable_becomes_none(value) -> None:
    assert _finite_or_none(value) is None


def test_numeric_string_is_parsed() -> None:
    assert _finite_or_none("10.5") == 10.5


def test_nan_price_would_have_disabled_every_comparison() -> None:
    """Pins the consequence, independent of the guard."""
    price = float("nan")
    assert not (price > 0)
    assert not (price < 0)
    assert not (price == 0)


def test_guarded_price_always_supports_comparisons() -> None:
    """With the guard, a non-finite bar is None - an explicit absence."""
    for raw in [np.nan, np.inf, 10.5]:
        value = _finite_or_none(raw)
        if value is not None:
            assert math.isfinite(value)
            assert (value > 0) or (value < 0) or (value == 0)


def test_result_is_always_finite_or_none() -> None:
    for raw in [np.nan, np.inf, -np.inf, 1e308, "abc", None, 0]:
        value = _finite_or_none(raw)
        assert value is None or math.isfinite(value)