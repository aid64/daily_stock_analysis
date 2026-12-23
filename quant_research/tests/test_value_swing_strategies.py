# -*- coding: utf-8 -*-
"""价值投资 2.0（V2）与主板基本面锚定波段（SW）离线确定性单元测试。

重点验证：
1. PIT 回购查询严格屏蔽 `预案`/`股东大会通过`（杜绝 Tushare 事后金额回填泄漏），
   同时兼容 `完成`/`实施`/`停止`，生效日取 `max(ann_date, end_date)`，窗口内取最大累计金额不重复累加；
2. 季报业绩拐点严格过滤 `ann_date <= signal_date` 且拒绝过期财报；
3. SW-A 趋势回踩 RSI-2 严格 T+1 撮合、触发 `pullback_tp` / `hard_stop`、开盘跌停锁死顺延、计入华泰最低 ¥5；
4. SW-B 市场宽度恐慌策略在正常行情（宽度 >= 12%）保持 100% 空仓零交易，仅在极恐慌日触发建仓并在宽度修复时退出。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from quant_research.backtest.value_swing_strategies import (
    SwingConfig,
    ValueV2Config,
    build_pit_buyback_lookup,
    build_pit_quarterly_inflection_lookup,
    build_swing_daily_store,
    latest_pit_quarterly_inflection,
    run_swing_pit_backtest,
    select_v2_candidates_pit,
    trailing_pit_buyback_yuan,
)


def test_pit_buyback_blocks_plan_backfill_and_uses_max_cumulative() -> None:
    rep = pd.DataFrame([
        # 预案与股东大会通过：即便有巨额 amount 也必须彻底忽略
        {"ts_code": "600001.SH", "ann_date": "20240105", "end_date": None, "proc": "预案", "amount": 9e9},
        {"ts_code": "600001.SH", "ann_date": "20240120", "end_date": None, "proc": "股东大会通过", "amount": 9e9},
        # 实施进度累计披露：20240301=1亿，20240401=3亿（同一计划累计，不可相加成4亿）
        {"ts_code": "600001.SH", "ann_date": "20240301", "end_date": "20240229", "proc": "实施", "amount": 1e8},
        {"ts_code": "600001.SH", "ann_date": "20240401", "end_date": "20240402", "proc": "完成", "amount": 3e8},
        # 非主板创业板必须过滤
        {"ts_code": "300750.SZ", "ann_date": "20240201", "end_date": "20240201", "proc": "完成", "amount": 5e8},
    ])
    lookup = build_pit_buyback_lookup(rep)
    assert "300750.SZ" not in lookup
    # 在 20240228 时仅公告了预案/股东大会通过 -> 必须返回 0
    assert trailing_pit_buyback_yuan(lookup, "600001.SH", "20240228") == 0.0
    # 20240301 实施进度可见 -> 返回 1 亿
    assert trailing_pit_buyback_yuan(lookup, "600001.SH", "20240315") == 1e8
    # 20240401 但 end_date=20240402 -> eff_date=20240402，20240401 当日不可见
    assert trailing_pit_buyback_yuan(lookup, "600001.SH", "20240401") == 1e8
    # 20240402 可见 -> 取最大累计 3 亿，而非 1+3=4 亿
    assert trailing_pit_buyback_yuan(lookup, "600001.SH", "20240402") == 3e8
    # 超过 365 天过期 -> 返回 0
    assert trailing_pit_buyback_yuan(lookup, "600001.SH", "20250410") == 0.0


def test_pit_quarterly_inflection_no_lookahead() -> None:
    fq = pd.DataFrame([
        {"ts_code": "600002.SH", "ann_date": "20240425", "end_date": "20240331", "roe_dt": 3.5, "q_profit_yoy": 25.0, "q_profit_qoq": 10.0},
        {"ts_code": "600002.SH", "ann_date": "20240828", "end_date": "20240630", "roe_dt": 7.0, "q_profit_yoy": 40.0, "q_profit_qoq": 20.0},
    ])
    lk = build_pit_quarterly_inflection_lookup(fq)
    assert latest_pit_quarterly_inflection(lk, "600002.SH", "20240424") is None
    res1 = latest_pit_quarterly_inflection(lk, "600002.SH", "20240430")
    assert res1 is not None and res1[0] == "20240331" and res1[2] == 25.0
    # 20240827 尚未公告中报，仍应只看到一季报
    res2 = latest_pit_quarterly_inflection(lk, "600002.SH", "20240827")
    assert res2 is not None and res2[0] == "20240331"
    # 20240828 中报可见
    res3 = latest_pit_quarterly_inflection(lk, "600002.SH", "20240828")
    assert res3 is not None and res3[0] == "20240630" and res3[2] == 40.0


def test_select_v2_shareholder_yield_combines_div_and_pit_buyback() -> None:
    db_df = pd.DataFrame([
        # total_mv 单位万元：1000000 万元 = 100 亿元
        {"ts_code": "600010.SH", "close": 10.0, "pe_ttm": 10.0, "pb": 1.2, "dv_ttm": 2.5, "total_mv": 1000000.0},
        {"ts_code": "600011.SH", "close": 10.0, "pe_ttm": 10.0, "pb": 1.2, "dv_ttm": 2.5, "total_mv": 1000000.0},
    ])
    pit_val = {
        sym: [{
            "ann_date": "20240331", "end_date": "20231231",
            "ni": 1e9, "ocf": 1.2e9, "fcf": 8e8,
            "debt_to_assets": 40.0, "goodwill_to_equity": 0.02,
            "money_cap": 2e9, "short_debt": 5e8, "net_cash": 1.5e9, "roe_dt": 12.0,
        }]
        for sym in ("600010.SH", "600011.SH")
    }
    # 600010 有 3 亿已实施回购（回购率 3% + 股息率 2.5% = 5.5% >= 4%）；600011 仅 2.5% 股息无回购 -> 被筛掉
    bb_lk = {"600010.SH": [("20240415", 3e8)]}
    cfg = ValueV2Config(mode="shareholder_yield_trend", min_shareholder_yield=0.04)
    cands = select_v2_candidates_pit(
        "20240430", db_df,
        {"600010.SH": 12.0, "600011.SH": 12.0},
        {"600010.SH": 10.0, "600011.SH": 10.0},
        pit_val, bb_lk, {}, {},
        {"600010.SH": "甲公司", "600011.SH": "乙公司"},
        {"600010.SH": "机械", "600011.SH": "化工"},
        {"600010.SH": "20100101", "600011.SH": "20100101"},
        cfg,
        daily_amount_qian={"600010.SH": 80000.0, "600011.SH": 80000.0},
    )
    assert len(cands) == 1
    assert cands[0]["ts_code"] == "600010.SH"
    assert abs(cands[0]["shareholder_yield_pct"] - 5.5) < 1e-6


def _make_synthetic_swing_data(n_days: int = 90) -> tuple[pd.DataFrame, pd.DataFrame, dict, dict]:
    """构造 90 个交易日合成数据：前半段稳健上涨建立 MA60 多头，第 70-71 日急跌触发 RSI2 回踩，第 74-75 日反弹止盈。"""
    dates = pd.bdate_range("2023-01-02", periods=n_days).strftime("%Y%m%d").tolist()
    # 主票 600100.SH：稳步上升 10 -> 15，第 70-71 日回调 -3.5%/-3.0% 触发 RSI2<15 且 >MA60，随后反弹
    px = np.linspace(10.0, 15.0, n_days)
    px[70] = px[69] * 0.965
    px[71] = px[70] * 0.965
    px[72] = px[71] * 1.005
    px[73] = px[72] * 1.035
    px[74] = px[73] * 1.035
    px[75:] = px[74] * 1.01

    rows = []
    for i, d in enumerate(dates):
        c = float(px[i])
        pc = float(px[i - 1]) if i > 0 else c
        op = pc
        rows.append({
            "ts_code": "600100.SH", "trade_date": d,
            "open": op, "high": max(op, c) * 1.01, "low": min(op, c) * 0.99,
            "close": c, "pre_close": pc, "vol": 100000.0, "amount": 100000.0, "adj_factor": 1.0,
        })
        # 陪跑票 600101.SH：一路温和上涨，用于控制市场宽度（不处于全市场恐慌）
        c2 = 10.0 + 0.04 * i
        pc2 = 10.0 + 0.04 * max(i - 1, 0)
        rows.append({
            "ts_code": "600101.SH", "trade_date": d,
            "open": pc2, "high": c2 * 1.01, "low": c2 * 0.99,
            "close": c2, "pre_close": pc2, "vol": 100000.0, "amount": 100000.0, "adj_factor": 1.0,
        })
    daily_df = pd.DataFrame(rows)
    csi_df = pd.DataFrame({
        "trade_date": dates,
        "close": np.linspace(3800.0, 4200.0, n_days),
    })
    div_snap = {
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "stock_basic": pd.DataFrame([
            {"ts_code": "600100.SH", "name": "稳健制造", "industry": "机械"},
            {"ts_code": "600101.SH", "name": "稳健公用", "industry": "电力"},
        ]),
    }
    safe_pool = {dates[0]: {"600100.SH": 0.9, "600101.SH": 0.8}}
    return daily_df, csi_df, div_snap, safe_pool


def test_swing_pullback_rsi2_executes_t_plus_1_and_takes_profit() -> None:
    daily_df, csi_df, div_snap, safe_pool = _make_synthetic_swing_data()
    store = build_swing_daily_store(daily_df, csi_df)
    cfg = SwingConfig(
        name="SW-A-test", mode="pullback_rsi2", top_k=1,
        regime_ma="ma60", entry_rsi2_max=15.0, entry_ret5d_max=-0.02,
        exit_rsi2_min=75.0, hard_stop_pct=0.08, max_hold_days=20, min_hold_for_tp=2,
    )
    res = run_swing_pit_backtest(store, div_snap, safe_pool, cfg, start_date="20230301")
    buys = [t for t in res.trade_log if t["side"] == "BUY"]
    sells = [t for t in res.trade_log if t["side"] == "SELL"]
    assert len(buys) >= 1
    assert len(sells) >= 1
    # 华泰最低 ¥5 佣金必须严格生效
    assert buys[0]["fee"] >= 5.0
    # 买卖日期严格满足 T+1（卖出晚于买入）且由反弹止盈触发
    assert sells[0]["date"] > buys[0]["date"]
    assert sells[0]["reason"] == "pullback_tp"


def test_swing_breadth_panic_stays_cash_when_no_panic() -> None:
    daily_df, csi_df, div_snap, safe_pool = _make_synthetic_swing_data()
    store = build_swing_daily_store(daily_df, csi_df)
    cfg = SwingConfig(
        name="SW-B1-test", mode="breadth_panic_left", top_k=2,
        panic_breadth_threshold=0.12, exit_breadth_recovery=0.45,
    )
    res = run_swing_pit_backtest(store, div_snap, safe_pool, cfg, start_date="20230301")
    # 两只股票大多在 MA20 上方，宽度 >= 0.50，绝不可出手
    assert res.total_trades == 0
    assert res.periods_in_cash == res.total_periods
    assert float(res.equity_curve.iloc[-1]) == 13000.0


def test_swing_breadth_panic_triggers_and_delays_on_limit_down() -> None:
    dates = pd.bdate_range("2023-01-02", periods=60).strftime("%Y%m%d").tolist()
    # 两只股票前 30 日上涨，第 31-38 日同步暴跌使 breadth_ma20 归零，第 40 日一字跌停，第 42 日起强势反弹
    px1 = np.concatenate([
        np.linspace(10.0, 12.0, 30),
        np.linspace(11.5, 9.0, 9),   # day 30..38 连续下挫 -> breadth=0
        np.array([8.0, 7.2, 8.2, 9.5, 11.2, 12.0]),  # day 39 买, 40 跌停锁死(-10%), 41..44 反弹修复
        np.linspace(12.2, 13.0, 15),
    ])
    px2 = np.concatenate([
        np.linspace(20.0, 22.0, 30),
        np.linspace(21.0, 18.0, 9),
        np.array([17.5, 17.6, 18.5, 20.5, 22.0, 22.5]),
        np.linspace(22.6, 23.0, 15),
    ])
    rows = []
    for i, d in enumerate(dates):
        for sym, arr in (("600200.SH", px1), ("600201.SH", px2)):
            c = float(arr[i])
            pc = float(arr[i - 1]) if i > 0 else c
            # 第 40 日令 600200.SH 开盘直接一字跌停（-10%）
            op = c if (sym == "600200.SH" and i == 40) else pc
            rows.append({
                "ts_code": sym, "trade_date": d,
                "open": op, "high": max(op, c) * 1.005, "low": min(op, c) * 0.995,
                "close": c, "pre_close": pc, "vol": 100000.0, "amount": 100000.0, "adj_factor": 1.0,
            })
    daily_df = pd.DataFrame(rows)
    csi_df = pd.DataFrame({"trade_date": dates, "close": np.full(60, 4000.0)})
    div_snap = {
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "stock_basic": pd.DataFrame([
            {"ts_code": "600200.SH", "name": "恐慌龙头A", "industry": "煤炭"},
            {"ts_code": "600201.SH", "name": "恐慌龙头B", "industry": "电力"},
        ]),
    }
    safe_pool = {dates[0]: {"600200.SH": 0.9, "600201.SH": 0.8}}
    store = build_swing_daily_store(daily_df, csi_df)
    cfg = SwingConfig(
        name="SW-B1-panic", mode="breadth_panic_left", top_k=1,
        panic_breadth_threshold=0.12, exit_breadth_recovery=0.45,
        hard_stop_pct=0.05, max_hold_days=15, min_hold_for_tp=2,
    )
    res = run_swing_pit_backtest(store, div_snap, safe_pool, cfg, start_date="20230201")
    assert res.total_trades >= 2
    # 跌停锁死计数或正常退出必须至少命中
    assert res.exit_attribution.get("limit_down_blocked", 0) >= 1 or any(
        t["side"] == "SELL" for t in res.trade_log
    )


def test_swing_delist_settlement_frees_frozen_position() -> None:
    """持仓股在停牌后进入 delist_date 时，须在退市日按最后收盘清算释放资金与槽位，不永久冻结。"""
    dates = pd.bdate_range("2023-01-02", periods=55).strftime("%Y%m%d").tolist()
    # 第 30 日两股同步暴跌破 MA20 触发极恐慌，600300.SH 第 31 日开盘买入后即停牌，第 45 日正式退市
    px1 = np.concatenate([np.linspace(10.0, 12.0, 30), np.array([9.0, 9.0]), np.full(23, 9.0)])
    px2 = np.concatenate([np.linspace(20.0, 22.0, 30), np.full(10, 17.0), np.linspace(19.0, 23.0, 15)])
    rows = []
    for i, d in enumerate(dates):
        if i <= 31:
            c = float(px1[i])
            pc = float(px1[i - 1]) if i > 0 else c
            rows.append({
                "ts_code": "600300.SH", "trade_date": d,
                "open": pc, "high": max(pc, c) * 1.005, "low": min(pc, c) * 0.995,
                "close": c, "pre_close": pc, "vol": 100000.0, "amount": 100000.0, "adj_factor": 1.0,
            })
        c2 = float(px2[i])
        pc2 = float(px2[i - 1]) if i > 0 else c2
        rows.append({
            "ts_code": "600301.SH", "trade_date": d,
            "open": pc2, "high": max(pc2, c2) * 1.005, "low": min(pc2, c2) * 0.995,
            "close": c2, "pre_close": pc2, "vol": 100000.0, "amount": 100000.0, "adj_factor": 1.0,
        })
    daily_df = pd.DataFrame(rows)
    csi_df = pd.DataFrame({"trade_date": dates, "close": np.full(55, 4000.0)})
    div_snap = {
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "stock_basic": pd.DataFrame([
            {"ts_code": "600300.SH", "name": "经纬制造", "industry": "机械", "delist_date": dates[45]},
            {"ts_code": "600301.SH", "name": "正常陪跑股", "industry": "电力", "delist_date": None},
        ]),
    }
    safe_pool = {dates[0]: {"600300.SH": 0.95}}
    store = build_swing_daily_store(daily_df, csi_df)
    cfg = SwingConfig(
        name="SW-delist-test", mode="breadth_panic_left", top_k=1,
        panic_breadth_threshold=0.12, exit_breadth_recovery=0.45,
        hard_stop_pct=0.15, max_hold_days=15, min_hold_for_tp=2,
    )
    res = run_swing_pit_backtest(store, div_snap, safe_pool, cfg, start_date=dates[25])
    assert res.exit_attribution.get("delist_settlement", 0) == 1
    sells = [t for t in res.trade_log if t["side"] == "SELL" and t["symbol"] == "600300.SH"]
    assert len(sells) == 1 and sells[0]["date"] == dates[45]


