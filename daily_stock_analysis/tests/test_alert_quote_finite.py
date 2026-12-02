"""
The alert trigger read its number through a helper that passed inf and nan.

_read_quote_float is the value source for two alert paths - the event monitor and
alert_service - and it ended with a bare float():

  inf -> returned as-is, and `inf >= threshold` is always True
  nan -> returned as-is, and `nan >= threshold` is always False

So one corrupt quote either fires the alert on every poll, or silences it forever.
Both directions of wrong, from the same missing check, and neither is visible:
an alert that always fires looks like a sensitive threshold, and an alert that
never fires looks like a quiet market.

The price check had the same hole one call site over: `inf <= 0` is False, so an
infinite price passed the sanity check and then satisfied `current_price >=
rule.price` unconditionally.

Both now require a finite value; _read_quote_float keeps scanning the remaining
field names before giving up, which is what its loop was already for.
"""

from __future__ import annotations

import math

import pytest

from src.agent.events import _read_quote_float


class _Quote:
    pass


def _quote(**fields):
    quote = _Quote()
    for key, value in fields.items():
        setattr(quote, key, value)
    return quote


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_quote_field_is_not_returned(value) -> None:
    """The regression: inf fired the alert every poll, nan never fired it."""
    assert _read_quote_float(_quote(change_percent=value), "change_percent") is None


@pytest.mark.parametrize("value", ["inf", "-inf", "nan", "Infinity"])
def test_non_finite_string_is_not_returned(value) -> None:
    assert _read_quote_float(_quote(change_percent=value), "change_percent") is None


def test_a_later_field_is_still_used_when_the_first_is_bad() -> None:
    """The loop is supposed to keep scanning - a bad field must not end it."""
    quote = _quote(change_percent=float("inf"), pct_chg=3.5)
    assert _read_quote_float(quote, "change_percent", "pct_chg") == 3.5


@pytest.mark.parametrize("value,expected", [(3.5, 3.5), ("3.5%", 3.5), ("1,234", 1234.0)])
def test_valid_values_are_returned(value, expected) -> None:
    assert _read_quote_float(_quote(change_percent=value), "change_percent") == expected


def test_missing_field_returns_none() -> None:
    assert _read_quote_float(_quote(), "change_percent") is None
    assert _read_quote_float(None, "change_percent") is None


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_the_trigger_comparisons_alone_would_have_been_wrong(value) -> None:
    """Pins both directions: inf always fires, nan never fires."""
    threshold = 3.0
    if math.isinf(value):
        assert value >= threshold
    else:
        assert not (value >= threshold)
