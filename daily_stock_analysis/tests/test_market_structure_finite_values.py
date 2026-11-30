"""
A nan change_pct was reported as a cooling theme.

_phase_from_change turns a percentage into a phase label:

    if value is None: return "unknown"
    if value >= 3:    return "accelerating"
    if value > 0:     return "warming"
    return "cooling"

None is handled, which makes the function look complete. But nan >= 3 is False
and nan > 0 is False, so nan falls through to "cooling" - a specific, actionable
conclusion drawn from a value that was never read. inf takes the opposite path:
inf >= 3 is True, so it reports "accelerating".

_safe_float, the other half of the same module, let all of them through: it
returned float(value) directly with only a TypeError/ValueError guard, so inf,
-inf, nan and the strings "inf"/"nan" all came back as numbers and reached the
phase logic.

Both fixed. "unknown" is the existing marker for "no value", so no new vocabulary.
"""

from __future__ import annotations

import pytest

from src.services.market_structure_service import MarketStructureService


@pytest.mark.parametrize(
    "raw",
    [float("inf"), float("-inf"), float("nan"), "inf", "nan", "Infinity"],
)
def test_safe_float_rejects_non_finite(raw) -> None:
    assert MarketStructureService._safe_float(raw) is None


@pytest.mark.parametrize(
    "raw,expected",
    [(1.5, 1.5), ("2.5%", 2.5), ("-3.25", -3.25), (7, 7.0)],
)
def test_safe_float_keeps_valid_values(raw, expected) -> None:
    assert MarketStructureService._safe_float(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "abc"])
def test_safe_float_keeps_missing_markers(raw) -> None:
    assert MarketStructureService._safe_float(raw) is None


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_change_reports_unknown(value) -> None:
    """The regression: nan reported "cooling", inf reported "accelerating"."""
    assert MarketStructureService._phase_from_change(value) == "unknown"


@pytest.mark.parametrize(
    "value,expected",
    [
        (5.0, "accelerating"),
        (3.0, "accelerating"),
        (1.0, "warming"),
        (0.0, "cooling"),
        (-5.0, "cooling"),
        (None, "unknown"),
    ],
)
def test_phase_from_change_keeps_its_real_branches(value, expected) -> None:
    assert MarketStructureService._phase_from_change(value) == expected


def test_safe_int_already_rejected_non_finite() -> None:
    """Pinned so a future edit does not drop the OverflowError clause."""
    assert MarketStructureService._safe_int(float("inf")) is None
    assert MarketStructureService._safe_int(float("nan")) is None
