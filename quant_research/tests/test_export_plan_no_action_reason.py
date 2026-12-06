"""no_action_reason must say why the plan has no targets.

When blocks and manual_review are both empty, the two joined parts were both
empty strings, so the reason came out as a bare suffix - a leading dash with
nothing before it. The real cause in that branch is an empty candidate pool
(no positive weights survived), and naming it matters: the two wrong guesses,
lifecycle block and missing price, send the reader looking in the wrong place.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from run_paper_tracking import export_current_plan  # noqa: E402

DAY = pd.Timestamp("2026-11-26")
DASH = "\u2014\u2014"
EMPTY_POOL = "\u5019\u9009\u6c60\u4e3a\u7a7a"
MISSING_PRICE = "\u65e0\u6709\u6548 T-1 \u6536\u76d8\u4ef7"
STALE = "\u8ba1\u5212\u8fc7\u671f"


def _pit() -> pd.DataFrame:
    return pd.DataFrame([
        {"symbol": "113056.SH", "as_of": DAY, "price": 117.891},
        {"symbol": "113058.SH", "as_of": DAY, "price": 112.001},
    ])


def _plan(tmp_path: Path, picks: dict, key: str = "2026-10-08", pit=None) -> dict:
    out = export_current_plan(pit if pit is not None else _pit(), picks, key,
                              12411.0, out_dir=tmp_path)
    return json.loads(out.read_text(encoding="utf-8"))


def test_empty_pool_explains_itself(tmp_path: Path) -> None:
    plan = _plan(tmp_path, {"113056.SH": 0.0, "113058.SH": 0.0})
    assert plan["targets"] == {}
    reason = plan["no_action_reason"]
    assert reason is not None
    assert reason.startswith(EMPTY_POOL), reason
    assert not reason.startswith(DASH)


def test_healthy_plan_has_no_reason(tmp_path: Path) -> None:
    plan = _plan(tmp_path, {"113056.SH": 0.5, "113058.SH": 0.5})
    assert len(plan["targets"]) == 2
    assert plan["no_action_reason"] is None


def test_missing_price_still_names_the_cause(tmp_path: Path) -> None:
    pit = pd.DataFrame([{"symbol": "113056.SH", "as_of": DAY, "price": 0.0}])
    plan = _plan(tmp_path, {"113056.SH": 1.0}, pit=pit)
    assert MISSING_PRICE in plan["no_action_reason"]
    assert EMPTY_POOL not in plan["no_action_reason"]


def test_stale_plan_reports_the_gap(tmp_path: Path) -> None:
    plan = _plan(tmp_path, {"113056.SH": 1.0}, key="2025-01-01")
    assert STALE in plan["no_action_reason"]


def test_export_plan_publishes_e2_percentile_and_atomic_write(tmp_path: Path) -> None:
    pit = pd.DataFrame([
        {"symbol": "113056.SH", "as_of": pd.Timestamp("2026-11-24"), "price": 110.0},
        {"symbol": "113058.SH", "as_of": pd.Timestamp("2026-11-24"), "price": 110.0},
        {"symbol": "113056.SH", "as_of": pd.Timestamp("2026-11-25"), "price": 120.0},
        {"symbol": "113058.SH", "as_of": pd.Timestamp("2026-11-25"), "price": 120.0},
        {"symbol": "113056.SH", "as_of": DAY, "price": 115.0},
        {"symbol": "113058.SH", "as_of": DAY, "price": 115.0},
    ])
    plan = _plan(tmp_path, {"113056.SH": 0.5, "113058.SH": 0.5}, pit=pit)
    # 3 个交易日中位数依次 110, 120, 115 -> 末日 115 >= {110, 115} = 2/3
    assert abs(plan["e2_percentile"] - 2 / 3) < 1e-5
    assert plan["e2_as_of"] == "2026-11-26"
    assert plan["cross_section_bonds"] == 2
    assert not (tmp_path / "current_plan.json.tmp").exists()
