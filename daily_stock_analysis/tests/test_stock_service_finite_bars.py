"""
Two problems in one dict literal: inf leaked, and a real 0 was reported missing.

stock_service converted a daily bar row for the API response:

    "open":   float(row.get("open", 0)),
    "volume": float(row.get("volume", 0)) if row.get("volume") else None,

1. The bare float() calls put inf and nan straight into the response. A data
   source glitch becomes a price the client renders.

2. `if row.get("volume")` is a truthiness test, so a genuine volume of 0 - a
   halted stock, a day with no trades - was reported as null. Zero volume is a
   real observation; "no volume field" is a different thing, and the API said the
   second when it meant the first.

Both now route through _finite_or_none / _finite_or_zero, and the truthiness test
is gone: 0.0 stays 0.0, only None and non-finite become null.
"""

from __future__ import annotations

import pytest

from src.services.stock_service import _finite_or_none, _finite_or_zero


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_finite_or_none_rejects_non_finite(value) -> None:
    assert _finite_or_none(value) is None


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_finite_or_zero_falls_back_to_zero(value) -> None:
    assert _finite_or_zero(value) == 0.0


def test_a_real_zero_is_preserved_not_treated_as_missing() -> None:
    """The regression: 0 volume was returned as null."""
    assert _finite_or_none(0) == 0.0
    assert _finite_or_none(0.0) == 0.0
    assert _finite_or_zero(0) == 0.0


@pytest.mark.parametrize("value,expected", [(10.5, 10.5), ("3.25", 3.25), (7, 7.0)])
def test_valid_values_pass_through(value, expected) -> None:
    assert _finite_or_none(value) == expected
    assert _finite_or_zero(value) == expected


@pytest.mark.parametrize("value", [None, "", "abc"])
def test_missing_values_stay_missing(value) -> None:
    assert _finite_or_none(value) is None
    assert _finite_or_zero(value) == 0.0
