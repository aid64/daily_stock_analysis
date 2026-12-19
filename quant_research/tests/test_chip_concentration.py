# -*- coding: utf-8 -*-
"""股东户数筹码集中度 PIT 回测引擎离线单元测试（零网络）"""
from __future__ import annotations

import pandas as pd

from quant_research.backtest.chip_concentration import (
    ChipConcentrationConfig,
    compute_pit_holder_change_pct,
    prepare_pit_holder_lookup,
    run_chip_concentration_backtest,
    select_chip_candidates_pit,
)


def test_pit_holder_change_blocks_future_ann_date_and_restatement_leak():
    holder_df = pd.DataFrame([
        # 600100: 2024Q1 (10000户, 20240425披露) → 2024Q2 (8000户, 20240828披露, -20%)
        #         另有 2024Q2 更正公告 (9800户, 20241015披露) 与 2024Q3 (6000户, 20241030披露)
        {"ts_code": "600100.SH", "ann_date": "20240425", "end_date": "20240331", "holder_num": 10000},
        {"ts_code": "600100.SH", "ann_date": "20240828", "end_date": "20240630", "holder_num": 8000},
        {"ts_code": "600100.SH", "ann_date": "20241015", "end_date": "20240630", "holder_num": 9800},
        {"ts_code": "600100.SH", "ann_date": "20241030", "end_date": "20240930", "holder_num": 6000},
        # 旬度非季末自愿披露（quarterly_only=True 时必须忽略，不污染法定季报环比）
        {"ts_code": "600100.SH", "ann_date": "20240912", "end_date": "20240910", "holder_num": 5000},
        # 300001 创业板：主板过滤器必须排除
        {"ts_code": "300001.SZ", "ann_date": "20240425", "end_date": "20240331", "holder_num": 10000},
        {"ts_code": "300001.SZ", "ann_date": "20240828", "end_date": "20240630", "holder_num": 7000},
    ])
    lookup = prepare_pit_holder_lookup(holder_df)
    assert "300001.SZ" not in lookup

    # 1) 2024-08-20：中报尚未披露，仅 1 个季度可见 → None（绝不偷看 08-28 中报）
    assert compute_pit_holder_change_pct(lookup["600100.SH"], "20240820") is None

    # 2) 2024-09-30：可见 0331(10000) 与 0630 原始值(8000)，10-15 更正与 09-10 旬度均不可干扰 → -20.0%
    res_sep = compute_pit_holder_change_pct(lookup["600100.SH"], "20240930")
    assert res_sep is not None
    assert round(res_sep[0], 2) == -20.0
    assert (res_sep[1], res_sep[2]) == ("20240630", "20240331")

    # 3) 2024-10-20：10-15 更正已生效(9800)，三季报(10-30)尚未披露 → -2.0%
    res_oct20 = compute_pit_holder_change_pct(lookup["600100.SH"], "20241020")
    assert res_oct20 is not None and round(res_oct20[0], 2) == -2.0

    # 4) 2024-10-31：三季报(6000)披露完毕，对比更正后的 0630(9800) → -38.78%
    res_oct31 = compute_pit_holder_change_pct(lookup["600100.SH"], "20241031")
    assert res_oct31 is not None and round(res_oct31[0], 2) == -38.78
    assert (res_oct31[1], res_oct31[2]) == ("20240930", "20240630")


def test_chip_backtest_enforces_huatai_min_fee_and_open_limit_up_gate():
    holder_lookup = prepare_pit_holder_lookup(pd.DataFrame([
        {"ts_code": "600100.SH", "ann_date": "20231025", "end_date": "20230930", "holder_num": 20000},
        {"ts_code": "600100.SH", "ann_date": "20240120", "end_date": "20231231", "holder_num": 15000},  # -25%
        {"ts_code": "600200.SH", "ann_date": "20231025", "end_date": "20230930", "holder_num": 20000},
        {"ts_code": "600200.SH", "ann_date": "20240120", "end_date": "20231231", "holder_num": 12000},  # -40%（但次日开盘涨停）
    ]))
    quality_lookup = {
        "600100.SH": [("20231025", 14.0, 5e8)],
        "600200.SH": [("20231025", 15.0, 5e8)],
    }
    db_df = pd.DataFrame([
        {"ts_code": "600100.SH", "close": 10.0, "pe_ttm": 12.0, "total_mv": 500000.0},
        {"ts_code": "600200.SH", "close": 10.0, "pe_ttm": 12.0, "total_mv": 500000.0},
    ])
    cands = select_chip_candidates_pit(
        "20240131", db_df, {"600100.SH": 11.0, "600200.SH": 11.0}, {"600100.SH": 10.0, "600200.SH": 10.0},
        holder_lookup, quality_lookup, {}, {"600100.SH": "甲", "600200.SH": "乙"},
        {"600100.SH": "机械", "600200.SH": "化工"},
        ChipConcentrationConfig(require_quality=True, min_daily_amount_wan=0.0),
    )
    assert [c["ts_code"] for c in cands] == ["600200.SH", "600100.SH"]

    div_snap = {
        "month_pairs": [
            {"ym": "202401", "signal_date": "20240131", "exec_date": "20240201"},
            {"ym": "202402", "signal_date": "20240229", "exec_date": "20240301"},
        ],
        "stock_basic": pd.DataFrame([
            {"ts_code": "600100.SH", "name": "甲", "industry": "机械"},
            {"ts_code": "600200.SH", "name": "乙", "industry": "化工"},
        ]),
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "daily_basic": {"20240131": db_df, "20240229": db_df},
        "daily": {
            "20240131": pd.DataFrame([
                {"ts_code": "600100.SH", "open": 10.0, "close": 10.0, "amount": 800000.0},
                {"ts_code": "600200.SH", "open": 10.0, "close": 10.0, "amount": 800000.0},
            ]),
            "20240201": pd.DataFrame([
                {"ts_code": "600100.SH", "open": 10.1, "close": 10.5, "amount": 800000.0},
                {"ts_code": "600200.SH", "open": 11.0, "close": 11.0, "amount": 800000.0},  # +10% 一字涨停，必须跳过
            ]),
            "20240229": pd.DataFrame([
                {"ts_code": "600100.SH", "open": 10.8, "close": 11.0, "amount": 800000.0},
                {"ts_code": "600200.SH", "open": 11.2, "close": 11.2, "amount": 800000.0},
            ]),
            "20240301": pd.DataFrame([
                {"ts_code": "600100.SH", "open": 11.0, "close": 11.2, "amount": 800000.0},
                {"ts_code": "600200.SH", "open": 11.2, "close": 11.2, "amount": 800000.0},
            ]),
        },
        "adj_factor": {
            d: pd.DataFrame([{"ts_code": "600100.SH", "adj_factor": 1.0}, {"ts_code": "600200.SH", "adj_factor": 1.0}])
            for d in ("20240131", "20240201", "20240229", "20240301")
        },
    }
    res = run_chip_concentration_backtest(
        div_snap, holder_lookup, quality_lookup,
        ChipConcentrationConfig(top_k=2, require_quality=True),
        start_ym="202401",
    )
    buys = [t for t in res.trade_log if t["side"] == "BUY"]
    assert [b["symbol"] for b in buys] == ["600100.SH"]
    assert res.exit_attribution.get("limit_up_or_gap_skipped") == 1
    assert all(b["shares"] % 100 == 0 and b["fee"] >= 5.0 for b in buys)
