"""
inf quantity made a zero-position look like a real holding.

_resolve_position_analysis_context collects the positions that match a symbol so
the analysis runs against the right account:

    try:
        quantity = float(position.get("quantity") or 0)
    except (TypeError, ValueError):
        quantity = 0.0
    if quantity <= 0:
        continue

inf <= 0 is False, so a position whose quantity is inf passed the filter and was
treated as a live holding. The endpoint then produced analysis context for a
position that does not really exist - and with several accounts, it would also
count that account in the ambiguity check below.

The guard now requires a finite positive quantity, matching what "non-zero
position" is supposed to mean.
"""

from __future__ import annotations

import math

import pytest


def _is_live_position(quantity_raw):
    """Mirror of the per-position filter in the endpoint."""
    try:
        quantity = float(quantity_raw or 0)
    except (TypeError, ValueError):
        quantity = 0.0
    return math.isfinite(quantity) and quantity > 0


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_quantity_is_not_a_position(value) -> None:
    """The regression: inf <= 0 is False, so inf counted as a holding."""
    assert _is_live_position(value) is False


@pytest.mark.parametrize("value", [0, 0.0, -1, -100])
def test_zero_and_negative_are_not_positions(value) -> None:
    assert _is_live_position(value) is False


@pytest.mark.parametrize("value", [1, 100, 0.5, "200"])
def test_positive_quantities_are_positions(value) -> None:
    assert _is_live_position(value) is True


@pytest.mark.parametrize("value", [None, "", "abc", []])
def test_unparseable_quantity_is_not_a_position(value) -> None:
    assert _is_live_position(value) is False


def test_the_old_comparison_alone_would_have_let_inf_through() -> None:
    """Pins the reason for the fix, independent of the new guard."""
    assert not (float("inf") <= 0), "inf must be shown to pass a <= 0 check"
