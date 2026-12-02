"""
The clamp turned inf and nan into 1.0 - maximum confidence.

_safe_confidence normalised agent confidence with:

    value = float(confidence)
    return round(max(0.0, min(1.0, value)), 2)

Measured:

  inf  -> 1.0
  nan  -> 1.0
  -inf -> 0.0

min(1.0, inf) is 1.0 and min(1.0, nan) is also 1.0, because nan < 1.0 is False so
min returns its first argument. The clamp written to keep the value in range is
exactly what converts an unreadable confidence into the most persuasive possible
one. -inf reaching 0.0 is luck, not design.

This is the third place in the codebase where a min/max clamp launders a
non-finite value into a plausible one (after decision_agent and the timeout
clamps). Non-finite means "no confidence", so it now maps to 0.0 before the clamp.
"""

from __future__ import annotations

import math

import pytest

from src.agent.disagreement import _safe_confidence


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_confidence_is_zero(value) -> None:
    """The regression: inf and nan both became 1.0, the maximum."""
    assert _safe_confidence(value) == 0.0


@pytest.mark.parametrize("value,expected", [(0.8, 0.8), (0.0, 0.0), (1.0, 1.0), (0.65, 0.65)])
def test_valid_confidence_is_kept(value, expected) -> None:
    assert _safe_confidence(value) == expected


@pytest.mark.parametrize("value,expected", [(1.5, 1.0), (99, 1.0), (-0.5, 0.0), (-99, 0.0)])
def test_out_of_range_confidence_is_clamped(value, expected) -> None:
    """The clamp is still correct for finite out-of-range values."""
    assert _safe_confidence(value) == expected


@pytest.mark.parametrize("value", ["abc", None, [], {}])
def test_unparseable_confidence_is_zero(value) -> None:
    assert _safe_confidence(value) == 0.0


def test_the_clamp_alone_produced_the_maximum() -> None:
    """Pins the reason for the fix, independent of the guard."""
    assert max(0.0, min(1.0, float("inf"))) == 1.0
    assert max(0.0, min(1.0, float("nan"))) == 1.0


def test_result_is_always_finite_and_in_range() -> None:
    for raw in [float("inf"), float("nan"), -1e308, 1e308, "abc", 0.5]:
        result = _safe_confidence(raw)
        assert math.isfinite(result)
        assert 0.0 <= result <= 1.0