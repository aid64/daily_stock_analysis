"""
Market-structure prompt rendering must not leak nan, inf or bools into a prompt.

_item_names formatted any int/float as a signed percentage. isinstance(True, int) is
True in Python, and non-finite floats format happily, so measured:

  change_pct = nan   -> "AI(+nan%)"
  change_pct = inf   -> "AI(+inf%)"
  change_pct = True  -> "AI(+1.00%)"

Those strings go straight into the LLM prompt. A model reading "AI(+nan%)" has no
way to know the value was missing rather than literally nan.

This module had no test file; it is one of six modules under src/ that no test named.
"""

from __future__ import annotations

import pytest

from src.market_structure_prompt import (
    _item_names,
    format_market_structure_prompt_section,
)
from src.schemas.market_structure import MARKET_STRUCTURE_SCHEMA_VERSION as V


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_change_pct_is_dropped(value) -> None:
    assert _item_names([{"name": "AI", "change_pct": value}], limit=5) == ["AI"]


def test_bool_change_pct_is_dropped() -> None:
    # True is an int in Python; formatting it produced "+1.00%".
    assert _item_names([{"name": "AI", "change_pct": True}], limit=5) == ["AI"]
    assert _item_names([{"name": "AI", "change_pct": False}], limit=5) == ["AI"]


def test_real_change_pct_is_rendered() -> None:
    assert _item_names([{"name": "AI", "change_pct": 3.5}], limit=5) == ["AI(+3.50%)"]
    assert _item_names([{"name": "AI", "change_pct": -2}], limit=5) == ["AI(-2.00%)"]


def test_limit_is_respected() -> None:
    items = [{"name": f"t{i}"} for i in range(10)]
    assert len(_item_names(items, limit=5)) == 5


def test_malformed_items_are_skipped() -> None:
    items = [None, "x", {"change_pct": 1.0}, {"name": "  "}, {"name": "ok"}]
    assert _item_names(items, limit=5) == ["ok"]


def _context(**overrides):
    base = {
        "schema_version": V,
        "status": "ok",
        "market_theme_context": {
            "active_themes": [{"name": "AI", "change_pct": float("nan")}],
            "leading_concepts": [],
            "leading_industries": [],
        },
        "stock_market_position": {
            "primary_theme": None, "risk_tags": [], "missing_fields": [],
        },
    }
    base.update(overrides)
    return base


def test_rendered_section_never_contains_nan() -> None:
    out = format_market_structure_prompt_section(_context(), "zh")
    assert "nan" not in out.lower()
    assert "inf" not in out.lower()


@pytest.mark.parametrize("context", [
    None,
    {},
    {"schema_version": "wrong"},
    {"schema_version": V, "status": "not_supported"},
    {"schema_version": V, "status": "ok"},
])
def test_unsupported_contexts_render_empty(context) -> None:
    assert format_market_structure_prompt_section(context, "zh") == ""


@pytest.mark.parametrize("language", ["zh", "en", "ko", "unknown"])
def test_every_language_renders_without_raising(language) -> None:
    out = format_market_structure_prompt_section(_context(), language)
    assert isinstance(out, str)
