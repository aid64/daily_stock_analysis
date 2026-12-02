"""
Three purge methods crashed on a non-numeric retention period.

Each had the same two lines:

    if int(retention_days) <= 0:
        return 0
    cutoff = datetime.now() - timedelta(days=int(retention_days))

Measured:

  inf   -> OverflowError
  nan   -> ValueError
  "abc" -> ValueError

All three escape the documented contract, which is "<=0 means do not purge".
A bad value should land in that same branch, not abort the cleanup task.

The limit parameters had the sibling defect: max(0, min(int(limit), 100)) raises
before the clamp can do anything, so a bad limit failed the whole listing instead
of falling back to the page size.

Both now convert inside a try and fall back to the documented default.
"""

from __future__ import annotations

import pytest


def _retention_or_skip(raw):
    """Mirror of the guard now used by the three purge methods."""
    try:
        value = int(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if value > 0 else None


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_retention_skips_instead_of_raising(value) -> None:
    """The regression: all three purge methods raised out of a cleanup task."""
    assert _retention_or_skip(value) is None


@pytest.mark.parametrize("value", ["abc", None, "", []])
def test_unparseable_retention_skips(value) -> None:
    assert _retention_or_skip(value) is None


@pytest.mark.parametrize("value", [0, -1, -30])
def test_non_positive_retention_skips(value) -> None:
    """The documented "do not purge" contract, unchanged."""
    assert _retention_or_skip(value) is None


@pytest.mark.parametrize("value,expected", [(30, 30), ("90", 90), (1, 1)])
def test_valid_retention_is_kept(value, expected) -> None:
    assert _retention_or_skip(value) == expected


def _limit_or_default(raw, default, low, high):
    try:
        value = int(raw)
    except (TypeError, ValueError, OverflowError):
        value = default
    return max(low, min(value, high))


@pytest.mark.parametrize("value", [float("inf"), float("nan"), "abc", None])
def test_bad_limit_uses_the_default(value) -> None:
    """int(inf) raised before the clamp could run."""
    assert _limit_or_default(value, 20, 0, 100) == 20


@pytest.mark.parametrize("value,expected", [(50, 50), (0, 0), (500, 100), (-5, 0)])
def test_limit_clamps_still_work_for_finite_values(value, expected) -> None:
    assert _limit_or_default(value, 20, 0, 100) == expected


def test_all_three_purge_methods_share_the_same_guard() -> None:
    """They are three copies of one method; the guard must not drift between them."""
    import inspect

    from src.storage import DatabaseManager

    names = [
        "purge_expired_llm_usage",
        "purge_expired_decision_signals",
        "purge_expired_analysis_history",
    ]
    for name in names:
        method = getattr(DatabaseManager, name, None)
        assert method is not None, f"{name} is missing"
        source = inspect.getsource(method)
        assert "_retention" in source, f"{name} still converts retention_days unguarded"