"""
Shadow metrics must render, not raise, and must not print nan.

render_weekly indexed week fields directly (w["sheets"] and friends). The report
comes from collect_shadow_metrics output, which may be an older revision or a
hand-edited file; a missing key raised KeyError: "sheets". Both call sites - the
notification digest and the bot /对比 command - have no exception handling around
it, so one incomplete shadow report stopped the whole notification.

fmt_pct only checked isinstance(int, float), so a non-finite float rendered as
"nan%" or "inf%". Those values come from upstream division and were shown verbatim
to the user.
"""

from __future__ import annotations

import pytest

from src.services.shadow_metrics_service import fmt_pct, render_weekly

FULL_WEEK = {
    "sheets": 3, "legs": 10, "filled_legs": 8, "partial_legs": 1,
    "cancelled_legs": 1, "unmatched_legs": 0,
    "execution_rate": 0.8, "avg_slippage_pct": 0.001,
}


@pytest.mark.parametrize("report", [
    {},
    {"totals": {}, "weeks": {}},
    {"totals": {}, "weeks": {"2026-W48": {}}},
    {"totals": {}, "weeks": {"2026-W48": {"sheets": 1}}},
])
def test_render_weekly_survives_incomplete_reports(report) -> None:
    out = render_weekly(report)
    assert isinstance(out, str) and out


def test_render_weekly_renders_a_full_week() -> None:
    out = render_weekly({"totals": {"execution_rate": 0.9}, "weeks": {"2026-W48": FULL_WEEK}})
    assert "2026-W48" in out
    assert "单 3" in out
    assert "80.0%" in out


def test_missing_keys_render_as_zero_not_crash() -> None:
    out = render_weekly({"totals": {}, "weeks": {"2026-W48": {}}})
    assert "单 0" in out


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_fmt_pct_hides_non_finite(value) -> None:
    assert fmt_pct(value) == "—"


@pytest.mark.parametrize("value,expected", [
    (None, "—"),
    ("abc", "—"),
    (0.5, "50.0%"),
    (0, "0.0%"),
    (1, "100.0%"),
    (-0.25, "-25.0%"),
])
def test_fmt_pct_existing_behaviour(value, expected) -> None:
    assert fmt_pct(value) == expected
