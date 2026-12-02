"""
parse_env_float let inf and nan through the range clamps.

The clamp pair is:

    if minimum is not None and parsed < minimum: parsed = minimum
    if maximum is not None and parsed > maximum: parsed = maximum

Measured with minimum=1.0, maximum=100.0:

  inf  -> 100.0  (caught by the maximum branch, by accident)
  -inf -> 1.0    (caught by the minimum branch, by accident)
  nan  -> nan    (both comparisons are False, so neither clamp runs)

And with minimum only:

  inf  -> inf
  nan  -> nan

So the behaviour depended on which bounds the caller happened to pass, and nan
escaped every configuration. parse_env_int does not have this problem for the same
inputs - it returns the default - because int("inf") raises and the fallback runs.

The two functions are documented as a pair with the same fallback semantics, so a
value that int() rejects should not survive as a float.
"""

from __future__ import annotations

import math

import pytest

from src.config import parse_env_float, parse_env_int


@pytest.mark.parametrize("raw", ["inf", "-inf", "nan", "Infinity", "1e999"])
def test_non_finite_float_falls_back_with_bounds(raw) -> None:
    """nan escaped both clamps; inf escaped when no maximum was given."""
    result = parse_env_float(raw, 10.0, field_name="T", minimum=1.0, maximum=100.0)
    assert result == 10.0
    assert math.isfinite(result)


@pytest.mark.parametrize("raw", ["inf", "nan"])
def test_non_finite_float_falls_back_without_maximum(raw) -> None:
    """The configuration that let inf through untouched."""
    result = parse_env_float(raw, 10.0, field_name="T", minimum=1.0)
    assert result == 10.0


@pytest.mark.parametrize("raw,expected", [("50", 50.0), ("1", 1.0), ("100", 100.0)])
def test_valid_float_is_kept(raw, expected) -> None:
    assert parse_env_float(raw, 10.0, field_name="T", minimum=1.0, maximum=100.0) == expected


@pytest.mark.parametrize("raw,expected", [("0.5", 1.0), ("500", 100.0)])
def test_finite_out_of_range_is_still_clamped(raw, expected) -> None:
    """The clamps must keep working for finite values - that was never the bug."""
    assert parse_env_float(raw, 10.0, field_name="T", minimum=1.0, maximum=100.0) == expected


def test_int_and_float_agree_on_the_same_input() -> None:
    """They are a documented pair; a value int() rejects must not survive as float."""
    for raw in ["inf", "nan"]:
        as_int = parse_env_int(raw, 10, field_name="T", minimum=1, maximum=100)
        as_float = parse_env_float(raw, 10.0, field_name="T", minimum=1.0, maximum=100.0)
        assert as_int == 10
        assert as_float == 10.0


def test_empty_and_missing_still_use_the_default() -> None:
    assert parse_env_float(None, 10.0, field_name="T") == 10.0
    assert parse_env_float("", 10.0, field_name="T") == 10.0
    assert parse_env_float("   ", 10.0, field_name="T") == 10.0