"""
The data layer had five more converters that accepted inf.

Continuing the grep from last round into data_provider/, six helpers were named
like numeric guards and lacked isfinite. Five were real, each in its own dialect:

  akshare_fetcher._safe_float        pd.isna only - catches nan, not inf
  fundamental_adapter._safe_float    no guard
  moneyflow_fetcher._safe_float      `result != result`
  yfinance_fundamental_adapter._safe_float  `result != result`
  tw_institutional_fetcher._to_int   int(float(text)) with `except ValueError`

pd.isna is a third spelling of the half-guard, alongside math.isnan and the self
comparison. All three answer "is this NaN" correctly and "is this finite" not at
all.

_to_int is the only one that raised rather than returned a bad value: float("inf")
succeeds, then int(inf) raises OverflowError, and the except clause only listed
ValueError. Note the function already had an OverflowError on its FIRST int(text)
attempt - the second attempt, in the fallback path, did not. A guard that exists
on one branch of a two-branch function is easy to mistake for a guarded function.
"""

from __future__ import annotations

import pytest

from data_provider.akshare_fetcher import AkshareFetcher
from data_provider.fundamental_adapter import _safe_float as fundamental_safe_float
from data_provider.moneyflow_fetcher import _safe_float as moneyflow_safe_float
from data_provider.tw_institutional_fetcher import _to_int
from data_provider.yfinance_fundamental_adapter import (
    _safe_float as yfinance_safe_float,
)


FLOAT_HELPERS = [
    AkshareFetcher._safe_float,
    fundamental_safe_float,
    moneyflow_safe_float,
    yfinance_safe_float,
]


@pytest.mark.parametrize("helper", FLOAT_HELPERS, ids=lambda h: h.__module__)
@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_float_helpers_reject_non_finite(helper, value) -> None:
    assert helper(value) is None


@pytest.mark.parametrize("helper", FLOAT_HELPERS, ids=lambda h: h.__module__)
@pytest.mark.parametrize("value,expected", [(1.5, 1.5), ("2.5", 2.5), (7, 7.0)])
def test_float_helpers_keep_valid_values(helper, value, expected) -> None:
    assert helper(value) == expected


@pytest.mark.parametrize("helper", FLOAT_HELPERS, ids=lambda h: h.__module__)
def test_float_helpers_keep_missing_markers(helper) -> None:
    assert helper(None) is None


@pytest.mark.parametrize("value", ["inf", "1e999", float("inf"), float("-inf")])
def test_to_int_does_not_raise_on_infinity(value) -> None:
    """The regression: the fallback branch only caught ValueError."""
    assert _to_int(value) is None


@pytest.mark.parametrize("value,expected", [("123", 123), ("-45", -45), ("1,234", 1234)])
def test_to_int_keeps_valid_values(value, expected) -> None:
    assert _to_int(value) == expected


@pytest.mark.parametrize("value", ["", "-", "--", "—", "abc"])
def test_to_int_keeps_missing_markers(value) -> None:
    assert _to_int(value) is None


def test_akshare_safe_int_still_returns_zero_for_bad_input() -> None:
    """Its contract is 0, not None - pinned so the fix does not change it."""
    assert AkshareFetcher._safe_int(float("inf")) == 0
    assert AkshareFetcher._safe_int(float("nan")) == 0
