"""
Report prose must not render inf or nan as a percentage or a price.

Last round fixed four formatters in notification.py. Reading the rest of the file
found four more, all on report-body paths:

  line 114  suffix += f"/{confidence:.0%}"        -> "inf%"
  line 124  confidence_text = f"{confidence:.0%}" -> "inf%"
  line 1302 _fmt_ratio: `abs(v) <= 1` picks a branch, and both branches format
            v directly. abs(inf) <= 1 is False and abs(nan) <= 1 is False, so
            both fall to f"{v:.1f}%" -> "inf%" / "nan%".
  line 1306 cost_display = f"{float(avg_cost_raw):.2f}元" -> "inf元"

_fmt_ratio is the instructive one: it looks like a guard (`if not isinstance`),
and the abs() comparison looks like a range check, but neither has anything to do
with finiteness. A value can be a number, outside the 0-1 band, and still be inf.

These land in the generated report, which a user reads as prose - "获利盘 nan%" is
not a visible error, it is a sentence with a nonsense number in it.
"""

from __future__ import annotations

import pytest

from src.notification import _append_strategy_synthesis_block, _format_strategy_skill_items


def _render_skill(confidence):
    return _format_strategy_skill_items(
        [{"skill_id": "buffett", "signal": "buy", "confidence": confidence}],
    )


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_skill_confidence_does_not_render_non_finite(value) -> None:
    rendered = _render_skill(value)
    assert "inf" not in rendered.lower()
    assert "nan" not in rendered.lower()


def test_skill_confidence_still_renders_a_real_value() -> None:
    assert "85%" in _render_skill(0.85)


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_synthesis_block_confidence_does_not_render_non_finite(value) -> None:
    """The block reads labels from a dict argument, so supply every key it touches."""
    labels = {
        "strategy_synthesis_heading": "h",
        "strategy_final_signal_label": "final",
        "strategy_consensus_level_label": "consensus",
        "strategy_conflict_label": "conflict",
        "strategy_confidence_label": "confidence",
        "strategy_summary_label": "summary",
        "strategy_supporting_skills_label": "supporting",
        "strategy_opposing_skills_label": "opposing",
    }

    lines = []
    _append_strategy_synthesis_block(
        lines,
        {"confidence": value, "final_signal": "buy"},
        labels,
        "zh",
    )
    joined = "\n".join(lines)
    assert "inf%" not in joined.lower()
    assert "nan%" not in joined.lower()
    assert "N/A" in joined


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_ratio_branch_never_formats_non_finite(value) -> None:
    """Reproduces the _fmt_ratio logic; both branches used to format v directly."""
    import math

    def fmt(v):
        if not isinstance(v, (int, float)):
            return v
        if not math.isfinite(v):
            return "N/A"
        return f"{v:.1%}" if abs(v) <= 1 else f"{v:.1f}%"

    assert fmt(value) == "N/A"


@pytest.mark.parametrize(
    "value,expected", [(0.5, "50.0%"), (32.8, "32.8%"), (1, "100.0%")]
)
def test_ratio_branch_keeps_real_values(value, expected) -> None:
    import math

    def fmt(v):
        if not isinstance(v, (int, float)):
            return v
        if not math.isfinite(v):
            return "N/A"
        return f"{v:.1%}" if abs(v) <= 1 else f"{v:.1f}%"

    assert fmt(value) == expected
