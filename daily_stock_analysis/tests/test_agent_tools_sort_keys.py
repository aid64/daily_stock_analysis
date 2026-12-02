"""
An inf market value became the largest holding, and was then sent to the LLM.

Three payload compactors sorted with a bare float() as the key:

    positions = sorted(positions, key=lambda item: float((item or {}).get(...)), reverse=True)

Measured with market_value_base:

  inf -> sorted to first place, ahead of every real holding
  nan -> order depends on input order (the comparator is not a total order)

The inf case matters more than a wrong sort order: these helpers exist to shrink
a payload for the LLM, and the first N entries are what the model reads. So a
corrupt row did not merely rank oddly - it took a slot in the context window and
was presented as the largest position in the account.

The nan case is subtler: with a non-total comparator Python still returns a list,
but which list depends on the input sequence, so the same data can produce
different prompts on different runs.

All three keys now go through _finite_sort_key, which maps non-finite to 0.0 -
the same "no value" meaning the surrounding code already uses.
"""

from __future__ import annotations

import math

import pytest

from src.agent.tools.data_tools import _finite_sort_key


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_sort_key_is_zero(value) -> None:
    """The regression: inf sorted above every real holding."""
    assert _finite_sort_key(value) == 0.0


@pytest.mark.parametrize("value,expected", [(1000, 1000.0), ("5000", 5000.0), (0, 0.0)])
def test_valid_sort_keys_are_kept(value, expected) -> None:
    assert _finite_sort_key(value) == expected


@pytest.mark.parametrize("value", [None, "", "abc"])
def test_missing_sort_keys_are_zero(value) -> None:
    assert _finite_sort_key(value) == 0.0


def test_inf_no_longer_wins_the_ranking() -> None:
    """The behaviour that mattered: a corrupt row took the first slot."""
    positions = [
        {"symbol": "A", "market_value_base": 1000.0},
        {"symbol": "B", "market_value_base": float("inf")},
        {"symbol": "C", "market_value_base": 5000.0},
    ]
    ranked = sorted(
        positions,
        key=lambda item: _finite_sort_key(item.get("market_value_base")),
        reverse=True,
    )
    assert [p["symbol"] for p in ranked] == ["C", "A", "B"]


def test_nan_no_longer_makes_the_order_input_dependent() -> None:
    base = [
        {"symbol": "A", "v": 1000.0},
        {"symbol": "B", "v": float("nan")},
        {"symbol": "C", "v": 5000.0},
    ]
    key = lambda item: _finite_sort_key(item.get("v"))
    first = [p["symbol"] for p in sorted(base, key=key, reverse=True)]
    second = [p["symbol"] for p in sorted(list(reversed(base)), key=key, reverse=True)]
    assert first == second == ["C", "A", "B"]


def test_result_is_always_finite() -> None:
    for raw in [float("inf"), float("nan"), -1e308, 1e308, "abc", None]:
        assert math.isfinite(_finite_sort_key(raw))
