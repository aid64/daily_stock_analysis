"""
Four agents parsed the LLM confidence with a bare float().

Each of intel / risk / technical / decision converted the model-supplied score
directly:

  intel      float(parsed.get("confidence", 0.5))
  risk       float(parsed.get("risk_score", 50)) / 100.0
  technical  float(parsed.get("confidence", 0.5))
  decision   min(1.0, float(score) / 100.0)

Measured, inf and nan pass the first three unchanged. The decision agent is the
interesting one: `min(1.0, inf / 100)` does not produce inf, it produces exactly
1.0 - so a corrupt score arrives as maximum confidence, which reads as a strong
recommendation rather than as a broken input.

Downstream these confidences are used as weights. A single inf makes the weighted
sum inf; a single nan makes it nan; and a spurious 1.0 quietly outranks every
honest opinion in the blend.

All five sites (including the key_levels dict) now go through _finite_confidence,
which falls back to the same default the code already used for a missing field.
"""

from __future__ import annotations

import math

import pytest

from src.agent.agents.decision_agent import _finite_confidence


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_confidence_falls_back(value) -> None:
    """The regression: inf passed through and poisoned the weighted sum."""
    assert _finite_confidence(value, 0.5) == 0.5


@pytest.mark.parametrize("value,expected", [(0.8, 0.8), ("0.65", 0.65), (50, 50.0), (0, 0.0)])
def test_valid_confidence_is_kept(value, expected) -> None:
    assert _finite_confidence(value, 0.5) == expected


@pytest.mark.parametrize("value", [None, "", "abc", [], {}])
def test_unparseable_confidence_falls_back(value) -> None:
    assert _finite_confidence(value, 0.5) == 0.5


def test_risk_score_division_stays_finite() -> None:
    """risk divides by 100 after parsing - the division cannot rescue inf."""
    for raw in [float("inf"), float("nan")]:
        confidence = _finite_confidence(raw, 50.0) / 100.0
        assert math.isfinite(confidence)


def test_decision_min_clamp_hides_the_problem_without_the_guard() -> None:
    """min(1.0, inf/100) is 1.0 - a corrupt score becomes maximum confidence."""
    assert min(1.0, float("inf") / 100.0) == 1.0
    assert min(1.0, float("nan") / 100.0) == 1.0


def test_key_levels_filter_rejects_non_finite() -> None:
    levels = {"ma5": 10.0, "ma10": float("inf"), "ma20": float("nan"), "ma60": 12.5}
    kept = {k: float(v) for k, v in levels.items() if isinstance(v, (int, float)) and math.isfinite(v)}
    assert kept == {"ma5": 10.0, "ma60": 12.5}


def test_weighted_sum_is_finite_for_any_accepted_confidence() -> None:
    """Sweep over what the helper returns, not over raw LLM output."""
    raw_values = [0.8, float("inf"), 0.6, float("nan"), "abc"]
    confidences = [_finite_confidence(v, 0.5) for v in raw_values]
    total = sum(confidences)
    assert math.isfinite(total)
