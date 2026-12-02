"""
A non-finite index change pushed the market score to maximum.

The breadth and limit dimensions were hardened earlier - they use _finite_count and
explicit availability flags. The index dimension was left with:

    index_changes = [idx.change_pct for idx in overview.indices if idx.change_pct is not None]
    avg_change = sum(index_changes) / len(index_changes)
    index_score = int(max(0, min(100, 50 + avg_change * 12)))

Measured:

  change_pct = inf -> avg inf -> min(100, inf) -> 100
  change_pct = nan -> avg nan -> min(100, nan) -> 100

min(100, nan) is 100 because nan < 100 is False, so min returns its first argument.
A corrupt row therefore scored the index dimension at maximum, and since the total
is a weighted blend (index carries 0.35), one bad number pushed the whole market
reading toward 强势 / risk-on.

The filter now requires a finite number, and a list that becomes empty falls through
to the existing "index unavailable" path, which is what the surrounding code already
does when overview.indices is empty.
"""

from __future__ import annotations

import math

import pytest


class _Index:
    def __init__(self, value):
        self.change_pct = value


def _usable_changes(indices):
    """Mirror of the filter in the market score block."""
    return [
        float(idx.change_pct)
        for idx in indices
        if idx.change_pct is not None
        and isinstance(idx.change_pct, (int, float))
        and math.isfinite(float(idx.change_pct))
    ]


def _index_score(changes):
    if not changes:
        return 50, False
    avg = sum(changes) / len(changes)
    return int(max(0, min(100, 50 + avg * 12))), True


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_change_is_filtered_out(value) -> None:
    """The regression: inf and nan both produced a score of 100."""
    assert _usable_changes([_Index(value)]) == []


def test_a_healthy_index_keeps_its_score() -> None:
    changes = _usable_changes([_Index(1.2), _Index(0.8)])
    score, available = _index_score(changes)
    assert available is True
    assert score == 62


def test_one_bad_index_does_not_poison_the_average() -> None:
    changes = _usable_changes([_Index(1.2), _Index(float("inf")), _Index(0.8)])
    score, _ = _index_score(changes)
    assert score == 62


def test_all_bad_indices_fall_back_to_unavailable() -> None:
    changes = _usable_changes([_Index(float("nan")), _Index(None)])
    score, available = _index_score(changes)
    assert available is False
    assert score == 50


@pytest.mark.parametrize("value", [None, "1.2", [], {}])
def test_non_numeric_change_is_filtered_out(value) -> None:
    assert _usable_changes([_Index(value)]) == []


def test_the_clamp_alone_produced_the_maximum() -> None:
    """Pins the mechanism: min returns its first argument for nan."""
    assert max(0, min(100, 50 + float("inf") * 12)) == 100
    assert max(0, min(100, 50 + float("nan") * 12)) == 100


def test_score_is_always_inside_range() -> None:
    for raw in [1.2, -1.2, 100, -100, float("inf"), float("nan")]:
        changes = _usable_changes([_Index(raw)])
        score, _ = _index_score(changes)
        assert 0 <= score <= 100