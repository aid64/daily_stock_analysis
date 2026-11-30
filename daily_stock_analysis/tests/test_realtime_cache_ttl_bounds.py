"""
A bad REALTIME_CACHE_TTL must not break realtime quote enrichment.

_enrich_realtime_quote did `stale_seconds > int(ttl)` with ttl coming straight
from config - five call sites pass `getattr(config, "realtime_cache_ttl", None)`.
Measured:

  ttl = inf -> OverflowError: cannot convert float infinity to integer
  ttl = nan -> ValueError: cannot convert float NaN to integer

Enrichment is on the realtime quote path, so the failure is not a bad staleness
flag - it is no quote at all for that request.

The zero and negative cases are deliberately kept as-is: ttl=0 means "everything
is stale", which is a meaningful setting (force refetch), not a fault. A test
pins that so a future clamp does not silently turn it into the default.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

import data_provider.base as base


class _Quote:
    price = 10.0


def _manager():
    return base.DataFetcherManager.__new__(base.DataFetcherManager)


def _enrich(ttl, age_seconds: int = 5):
    quote = _Quote()
    quote.provider_timestamp = (
        datetime.now(timezone.utc) - timedelta(seconds=age_seconds)
    ).isoformat()
    return _manager()._enrich_realtime_quote(quote, realtime_cache_ttl=ttl)


def test_healthy_ttl_marks_a_fresh_quote_not_stale() -> None:
    result = _enrich(600)
    assert result.stale_seconds >= 5
    assert result.is_stale is False


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_ttl_falls_back_to_default(value) -> None:
    """The regression: int(inf) raised and the quote was lost entirely."""
    result = _enrich(value)
    assert result.is_stale is False
    assert result.stale_seconds is not None


@pytest.mark.parametrize("value", ["abc", object()])
def test_unparseable_ttl_falls_back_to_default(value) -> None:
    assert _enrich(value).is_stale is False


def test_none_ttl_uses_the_documented_default() -> None:
    assert _enrich(None).is_stale is False


@pytest.mark.parametrize("value", [0, -5])
def test_zero_and_negative_ttl_still_mean_everything_is_stale(value) -> None:
    """Deliberate: ttl<=0 is a "force refetch" setting, not a fault."""
    assert _enrich(value).is_stale is True


def test_old_quote_is_flagged_stale_with_a_small_ttl() -> None:
    result = _enrich(10, age_seconds=600)
    assert result.is_stale is True
