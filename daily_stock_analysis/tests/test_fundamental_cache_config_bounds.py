"""
A bad fundamental cache TTL must not take down the whole context build.

DataFetcherManager._build_offshore_fundamental_context and the CN path both did:

    cache_ttl = int(config.fundamental_cache_ttl_seconds)
    cache_max_entries = max(0, int(getattr(config, "...", 256)))

with no try around either. Measured:

  ttl = inf -> OverflowError: cannot convert float infinity to integer
  ttl = nan -> ValueError: cannot convert float NaN to integer

The context build then fails outright - not a degraded cache, no context at all.
Note fetch_timeout and stage_timeout in the same block were fine, because float()
accepts inf and the max() clamp kept them harmless. Only the int() calls raised,
which is why the block looked safe on a quick read.

Both now fall back: ttl to 0 (skip the cache, still return data) and max_entries
to its documented default.
"""

from __future__ import annotations

import threading
from unittest.mock import patch

import pytest

import data_provider.base as base


class _Config:
    fundamental_stage_timeout_seconds = 10.0
    fundamental_fetch_timeout_seconds = 10.0
    fundamental_cache_ttl_seconds = 300
    fundamental_cache_max_entries = 256
    fundamental_retry_max = 2
    fundamental_retry_backoff_seconds = 1.0


def _manager():
    manager = base.DataFetcherManager.__new__(base.DataFetcherManager)
    manager._fundamental_cache = {}
    manager._fundamental_cache_lock = threading.Lock()
    manager._fundamental_timeout_slots = threading.BoundedSemaphore(4)
    return manager


def _build(**overrides):
    config = _Config()
    for key, value in overrides.items():
        setattr(config, key, value)
    with patch("src.config.get_config", return_value=config):
        return _manager()._build_offshore_fundamental_context("AAPL", "us")


def test_healthy_config_builds_a_context() -> None:
    assert isinstance(_build(), dict)


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_cache_ttl_does_not_crash(value) -> None:
    """The regression: int() raised and took the whole context with it."""
    result = _build(fundamental_cache_ttl_seconds=value)
    assert isinstance(result, dict)


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_max_entries_does_not_crash(value) -> None:
    result = _build(fundamental_cache_max_entries=value)
    assert isinstance(result, dict)


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_timeouts_still_build(value) -> None:
    """These never raised, but they are in the same block - keep them working."""
    assert isinstance(_build(fundamental_fetch_timeout_seconds=value), dict)
    assert isinstance(_build(fundamental_stage_timeout_seconds=value), dict)


def test_zero_ttl_disables_the_cache_without_failing() -> None:
    assert isinstance(_build(fundamental_cache_ttl_seconds=0), dict)
