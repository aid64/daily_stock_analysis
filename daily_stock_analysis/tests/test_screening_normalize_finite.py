"""
safe_float is the numeric entry point for the whole screening subsystem.

It guarded with math.isnan(parsed) and stopped there. That is half a check:
inf != inf is False, so inf walked through. Measured, all five returned inf:

  "inf", "Infinity", "-inf", "1e999" (float() overflow), float("inf")

safe_int then called int() on the result, which raised
OverflowError: cannot convert float infinity to integer.

hotspot.py alone calls these 60+ times - for scores, rankings, amount, turnover,
net inflow - so one inf in a provider payload could either poison a sort (inf
sorts above every real score) or crash the whole screening run.

math.isfinite covers nan, inf and -inf in one predicate; self-comparison and
isnan each cover only part of it.
"""

from __future__ import annotations

import pytest

from src.services.screening.normalize import safe_float, safe_int


@pytest.mark.parametrize(
    "raw",
    ["inf", "Infinity", "-inf", "infinity", "1e999", "+inf", "INF"],
)
def test_safe_float_rejects_infinity_text(raw) -> None:
    assert safe_float(raw) is None


@pytest.mark.parametrize("raw", [float("inf"), float("-inf"), float("nan")])
def test_safe_float_rejects_non_finite_objects(raw) -> None:
    assert safe_float(raw) is None


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("1.5", 1.5),
        ("2.5%", 2.5),
        ("1,234.5", 1234.5),
        ("-3.25", -3.25),
        (7, 7.0),
    ],
)
def test_safe_float_keeps_valid_values(raw, expected) -> None:
    assert safe_float(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", None, "abc", "-", "--"])
def test_safe_float_keeps_missing_markers(raw) -> None:
    assert safe_float(raw) is None


def test_safe_float_default_is_honoured() -> None:
    assert safe_float("inf", default=0.0) == 0.0
    assert safe_float("abc", default=-1.0) == -1.0


@pytest.mark.parametrize("raw", ["inf", "1e999", float("inf")])
def test_safe_int_does_not_raise_on_infinity(raw) -> None:
    """The regression: int(inf) raised OverflowError out of safe_int."""
    assert safe_int(raw) is None


@pytest.mark.parametrize("raw,expected", [("5", 5), ("5.7", 5), (7, 7), ("-3", -3)])
def test_safe_int_keeps_valid_values(raw, expected) -> None:
    assert safe_int(raw) == expected


def test_safe_int_default_is_honoured() -> None:
    assert safe_int("inf", default=0) == 0
