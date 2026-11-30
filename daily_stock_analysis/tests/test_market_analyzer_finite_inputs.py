"""
Non-finite breadth counts must degrade, not crash - and must not read as zero.

Two separate problems in market_analyzer:

1. _compact_news_text(limit=nan) returned "..." - the whole news item collapsed
   to an ellipsis, because nan <= 0 is False and the slice became text[:0].

2. _build_market_light_scores crashed on up_count=inf: participation became inf,
   up/participants became nan, and int(nan) raised ValueError.

The naive fix for (2) - coerce non-finite counts to 0 - is worse than the crash:
up_count=0 with down_count=200 reads as "0% advancing", which the scorer turns
into 偏弱. Missing data is not the same as zero advancers, and a wrong-but-plausible
market read is harder to notice than an exception.

So unusable counts now mark the dimension unavailable and the scorer falls back to
its neutral 50, which is what it already did for nan before the crash was reachable.
"""

from __future__ import annotations

import pytest

from src.market_analyzer import MarketAnalyzer, MarketOverview


def _analyzer():
    a = MarketAnalyzer.__new__(MarketAnalyzer)
    a.config = type("C", (), {"report_language": "zh", "enable_market_review": True})()
    a.profile = type("P", (), {"has_market_stats": True, "name": "cn"})()
    return a


def _overview(**kwargs):
    base = dict(
        date="2026-11-30", limit_up_count=10, limit_down_count=5,
        total_amount=8000.0, indices=[],
    )
    base.update(kwargs)
    return MarketOverview(**base)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_breadth_does_not_raise(value) -> None:
    result = _analyzer()._build_market_light_scores(
        _overview(up_count=value, down_count=200)
    )
    assert isinstance(result["score"], int)
    assert 0 <= result["score"] <= 100


def test_missing_breadth_is_neutral_not_bearish() -> None:
    """The regression that matters: unavailable data must not read as 0 advancers."""
    neutral = _analyzer()._build_market_light_scores(
        _overview(up_count=float("nan"), down_count=200)
    )["score"]
    zero_advancers = _analyzer()._build_market_light_scores(
        _overview(up_count=0, down_count=200)
    )["score"]
    assert neutral > zero_advancers


def test_healthy_breadth_still_scores_well() -> None:
    result = _analyzer()._build_market_light_scores(_overview(up_count=300, down_count=200))
    assert result["score"] > 50


@pytest.mark.parametrize("limit", [float("nan"), float("inf")])
def test_news_compaction_does_not_swallow_content(limit) -> None:
    text = "a" * 200
    result = MarketAnalyzer._compact_news_text(text, limit=limit)
    assert result != "..."
    assert "a" in result


def test_news_compaction_still_truncates_normally() -> None:
    result = MarketAnalyzer._compact_news_text("a" * 200, limit=50)
    assert len(result) <= 50
    assert result.endswith("...")
