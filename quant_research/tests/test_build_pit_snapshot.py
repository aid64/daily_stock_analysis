# -*- coding: utf-8 -*-
"""PIT 装配的截面完整性报告测试（全合成，无网络）。"""

from __future__ import annotations

import pandas as pd

from scripts import build_pit_snapshot


def _pit(days: list[tuple[str, int]]) -> pd.DataFrame:
    rows = []
    for day, n in days:
        for i in range(n):
            rows.append({"as_of": pd.Timestamp(day), "symbol": f"11{i:04d}.SH"})
    return pd.DataFrame(rows)


def test_partial_dates_flags_interior_short_cross_section():
    pit = _pit([
        ("2026-10-20", 30), ("2026-10-21", 30), ("2026-10-22", 30),
        ("2026-10-23", 2),                      # 增量中断的残缺日
        ("2026-10-26", 30), ("2026-10-27", 30), ("2026-10-28", 30),
    ])
    partial = build_pit_snapshot._partial_dates(pit)
    assert list(partial) == ["2026-10-23"]
    assert partial["2026-10-23"]["symbols"] == 2


def test_partial_dates_ignores_uniformly_small_universe():
    """早期市场标的少不是残缺：邻域中位数同样低，不应误报。"""
    pit = _pit([
        ("2019-01-02", 2), ("2019-01-03", 2), ("2019-01-04", 2),
        ("2019-01-07", 2), ("2019-01-08", 2),
    ])
    assert build_pit_snapshot._partial_dates(pit) == {}


def test_partial_dates_handles_short_or_empty_input():
    assert build_pit_snapshot._partial_dates(pd.DataFrame()) == {}
    assert build_pit_snapshot._partial_dates(_pit([("2026-10-20", 3)])) == {}
