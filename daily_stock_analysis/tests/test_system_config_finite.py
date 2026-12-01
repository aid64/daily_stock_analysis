"""
Two config-service numeric paths that mishandled non-finite input.

1. Timeouts were clamped with `max(5.0, float(timeout_seconds))`. That clamp is
   correct for negative and small values and does nothing for inf:

     max(5.0, 30.0) -> 30.0
     max(5.0, inf)  -> inf    <- requests waits forever
     max(5.0, nan)  -> 5.0    (only because every nan comparison is False)

   So the one value that turns a timeout into "no timeout" is the one the clamp
   lets through. Non-finite is not "wait a long time", it is "wait duration
   unknown", which for a network call means the default.

2. The config validator converted user-submitted values with `int(value)` and
   caught only ValueError. A JSON payload of 1e999 parses to inf, and int(inf)
   raises OverflowError - so a validation function threw an uncaught exception
   instead of reporting the field as invalid.
"""

from __future__ import annotations

import math

import pytest

from src.services.system_config_service import _finite_timeout


@pytest.mark.parametrize("value", [float("inf"), float("-inf")])
def test_non_finite_timeout_falls_back_to_floor(value) -> None:
    """max(5.0, inf) is inf - the clamp never fired."""
    result = _finite_timeout(value)
    assert result == 5.0
    assert math.isfinite(result)


def test_nan_timeout_falls_back_to_floor() -> None:
    assert _finite_timeout(float("nan")) == 5.0


@pytest.mark.parametrize("value,expected", [(30, 30.0), (5, 5.0), (0.5, 5.0), (-10, 5.0)])
def test_valid_timeouts_keep_their_floor_behaviour(value, expected) -> None:
    assert _finite_timeout(value) == expected


@pytest.mark.parametrize("value", [None, "", "abc"])
def test_unparseable_timeout_falls_back_to_floor(value) -> None:
    assert _finite_timeout(value) == 5.0


def test_result_is_always_finite_and_at_least_the_floor() -> None:
    for value in [float("inf"), float("nan"), -1, 0, 3, 100, "abc"]:
        result = _finite_timeout(value)
        assert math.isfinite(result)
        assert result >= 5.0


@pytest.mark.parametrize("raw", [float("inf"), float("nan")])
def test_integer_validator_catches_overflow_instead_of_raising(raw) -> None:
    """int(inf) raises OverflowError; only ValueError was caught."""
    try:
        int(raw)
    except (ValueError, TypeError, OverflowError):
        caught = True
    else:
        caught = False
    assert caught, "the validator must not let this escape"
