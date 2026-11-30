"""
A bad context budget must fall back, not crash the prompt build.

build_llm_context passes max_chars down to _join_bounded_context_sections, which
compared it with len(combined) and converted it with int(). Measured:

  max_chars = nan    -> ValueError: cannot convert float NaN to integer
  max_chars = "abc"  -> TypeError: '<=' not supported between int and str

Both abort prompt assembly. The budget comes from configuration, so a bad value
should degrade to the default the way every other config read in this codebase
does.
"""

from __future__ import annotations

import pytest

from src.services.screening.context import build_llm_context


@pytest.mark.parametrize("value", [float("nan"), float("inf"), "abc", None])
def test_invalid_budget_falls_back_instead_of_raising(value) -> None:
    result = build_llm_context(base_context="hello", max_chars=value)
    assert isinstance(result, str)
    assert "hello" in result


@pytest.mark.parametrize("value", [0, -5])
def test_non_positive_budget_yields_a_trimmed_or_empty_result(value) -> None:
    result = build_llm_context(base_context="hello", max_chars=value)
    assert isinstance(result, str)
    assert len(result) == 0 or "context_trimmed" in result or len(result) <= 1


def test_normal_budget_still_returns_the_context() -> None:
    result = build_llm_context(base_context="hello", max_chars=1000)
    assert "hello" in result


def test_budget_is_still_enforced_for_long_input() -> None:
    long_text = "x" * 5000
    result = build_llm_context(base_context=long_text, max_chars=200)
    assert len(result) <= 200
