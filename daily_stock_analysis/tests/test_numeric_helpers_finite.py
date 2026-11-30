"""
Four numeric helpers, four spellings of the same half-guard.

Grepped for functions named safe_float / to_float / parse_float that call float()
but never isfinite. Four of the thirteen hits were real, each wrong in a slightly
different way:

  notification._safe_float        no guard at all on either branch
  buy_watchlist._to_float         `f == f` - catches nan only
  market_hotspot._safe_float      no guard at all
  data_processing._safe_float     no guard at all

All four returned inf for inf and (except the self-comparison one) nan for nan.

The self-comparison case is worth naming: `f if f == f else None` is the idiom
someone writes when they think "check for NaN". It is correct for that purpose and
silently wrong as a finiteness check, because inf == inf is True.
"""

from __future__ import annotations

import pytest

from src.notification import _safe_float as notification_safe_float
from src.services.buy_watchlist_service import _to_float as watchlist_to_float
from src.services.market_hotspot_service import MarketHotspotService
from src.utils.data_processing import _safe_float as data_processing_safe_float


HELPERS = [
    notification_safe_float,
    watchlist_to_float,
    MarketHotspotService._safe_float,
    data_processing_safe_float,
]


@pytest.mark.parametrize("helper", HELPERS, ids=lambda h: h.__qualname__)
@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_objects_are_rejected(helper, value) -> None:
    assert helper(value) is None


@pytest.mark.parametrize("helper", HELPERS, ids=lambda h: h.__qualname__)
@pytest.mark.parametrize("value", ["inf", "-inf", "nan", "Infinity", "1e999"])
def test_non_finite_strings_are_rejected(helper, value) -> None:
    """The string branch is the one that gets forgotten."""
    assert helper(value) is None


@pytest.mark.parametrize("helper", HELPERS, ids=lambda h: h.__qualname__)
@pytest.mark.parametrize("value,expected", [(1.5, 1.5), ("2.5", 2.5), (7, 7.0)])
def test_valid_values_are_kept(helper, value, expected) -> None:
    assert helper(value) == expected


@pytest.mark.parametrize("helper", HELPERS, ids=lambda h: h.__qualname__)
@pytest.mark.parametrize("value", [None, "", "   ", "abc"])
def test_missing_markers_are_kept(helper, value) -> None:
    assert helper(value) is None


def test_percent_and_thousands_syntax_still_works() -> None:
    assert notification_safe_float("3.2%") == 3.2
    assert notification_safe_float("1,234") == 1234.0
