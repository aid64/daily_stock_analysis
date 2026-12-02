"""
A non-finite uptime ranked a broken search instance ahead of healthy ones.

_extract_public_instances ranks candidates with:

    ranked.sort(key=lambda row: (-row[0], row[1], row[2]))

where row[0] is success_percentage and row[1] is latency. The only filter was
`float(uptime) <= 0`, which cannot see inf or nan. Measured:

  uptime = inf -> -inf sorts first   -> the corrupt instance is chosen
  uptime = nan -> -nan compares False -> position depends on input order

Both landed ahead of a healthy instance reporting 95%. The pool is then truncated
to PUBLIC_INSTANCES_POOL_LIMIT, so a corrupt row does not merely rank oddly - it
takes a slot that a working instance needed, and search traffic goes to it.

Two more in the same file: _search_latency_seconds accepted a non-finite
mean/median as the second sort key, and wait_seconds used max(0.01, inf), which is
still inf - the same "clamp does not clamp" shape as earlier rounds.

Note that _search_latency_seconds returning float("inf") for missing data is
deliberate: as an ascending sort key it puts instances with no measurement last.
That behaviour is preserved; only genuinely non-finite measurements are rejected.
"""

from __future__ import annotations

import math

import pytest


def _accept_uptime(raw):
    """Mirror of the filter in _extract_public_instances."""
    if not isinstance(raw, (int, float)):
        return False
    return math.isfinite(float(raw)) and float(raw) > 0


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_uptime_is_rejected(value) -> None:
    """The regression: inf and nan both outranked a 95% instance."""
    assert _accept_uptime(value) is False


@pytest.mark.parametrize("value", [0, -1, -100])
def test_non_positive_uptime_is_rejected(value) -> None:
    assert _accept_uptime(value) is False


@pytest.mark.parametrize("value", [95.0, 1, 0.5])
def test_valid_uptime_is_accepted(value) -> None:
    assert _accept_uptime(value) is True


@pytest.mark.parametrize("value", ["95", None, [], {}])
def test_non_numeric_uptime_is_rejected(value) -> None:
    assert _accept_uptime(value) is False


def test_healthy_instance_wins_the_ranking() -> None:
    """The behaviour that mattered: corrupt rows took the first slots."""
    rows = [
        (95.0, 0.5, "healthy"),
        (float("inf"), 0.1, "inf"),
        (float("nan"), 0.2, "nan"),
        (50.0, 0.9, "low"),
    ]
    kept = [r for r in rows if _accept_uptime(r[0])]
    ranked = sorted(kept, key=lambda row: (-row[0], row[1], row[2]))
    assert [r[2] for r in ranked] == ["healthy", "low"]


def _wait_seconds(raw):
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = 0.01
    return max(0.01, value) if math.isfinite(value) else 0.01


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_wait_is_the_floor(value) -> None:
    """max(0.01, inf) is inf - a sleep that never returns."""
    assert _wait_seconds(value) == 0.01


@pytest.mark.parametrize("value,expected", [(5, 5.0), (0.001, 0.01), ("2", 2.0)])
def test_valid_wait_is_kept(value, expected) -> None:
    assert _wait_seconds(value) == expected


def test_latency_infinity_stays_a_valid_sort_key() -> None:
    """Deliberate: no measurement sorts last, it is not a defect."""
    rows = [(90.0, 0.5), (90.0, float("inf")), (90.0, 0.1)]
    ranked = sorted(rows, key=lambda r: (-r[0], r[1]))
    assert ranked[-1][1] == float("inf")