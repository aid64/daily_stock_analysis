"""
The screening ranker crashed while building its prompt, before any LLM call.

Three external parameters went through bare int():

  max_chars   -> max(int(max_chars) - len(base_min) - 80, 0)
  budget      -> max(int(budget) - len(marker) - 1, 0)
  max_tokens  -> if max_tokens is not None and int(max_tokens) > 0

Measured on all three:

  inf -> OverflowError
  nan -> ValueError
  "abc" -> ValueError

This happens in _build_bounded_ranking_prompt and _call_llm, which run before the
network call. A bad budget therefore did not degrade the ranking - it prevented the
prompt from being built at all, so the screening produced nothing.

All ten sites now go through _safe_int, which returns 0 for anything non-finite.
Zero is the correct fallback here: the surrounding code already treats a zero
budget as "no room, trim this section", which is what the existing max(..., 0)
clamps were written for.
"""

from __future__ import annotations

import math

import pytest

from src.services.screening.ranker import _safe_int


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_budget_is_zero(value) -> None:
    """The regression: prompt construction raised before the LLM call."""
    assert _safe_int(value) == 0


@pytest.mark.parametrize("value,expected", [(8000, 8000), (0, 0), ("4000", 4000), (2000.0, 2000)])
def test_valid_budget_is_kept(value, expected) -> None:
    assert _safe_int(value) == expected


@pytest.mark.parametrize("value", [None, "abc", [], {}])
def test_unparseable_budget_is_zero(value) -> None:
    assert _safe_int(value) == 0


def test_custom_default_is_used() -> None:
    assert _safe_int(float("inf"), default=1000) == 1000
    assert _safe_int(None, default=1000) == 1000


def test_budget_arithmetic_stays_valid() -> None:
    """The max(..., 0) clamps downstream must still receive a usable int."""
    for raw in [8000, float("inf"), float("nan"), "abc", None]:
        budget = max(_safe_int(raw) - 100 - 80, 0)
        assert isinstance(budget, int)
        assert budget >= 0


def test_max_tokens_check_is_safe() -> None:
    """`int(max_tokens) > 0` was the guard before the LLM call."""
    for raw in [float("inf"), float("nan"), "abc"]:
        assert not (_safe_int(raw) > 0)
    assert _safe_int(2000) > 0


def test_zero_means_trim_not_unlimited() -> None:
    """Pins why 0 is the right fallback: the caller reads it as "no room"."""
    assert max(_safe_int(float("inf")) - 500, 0) == 0
