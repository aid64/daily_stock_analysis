# -*- coding: utf-8 -*-
"""离线单元测试：R1 保守固收+ / R4 纯进攻 ETF / R5 四大主板激进个股流派（零前视、主板权限、PIT、Leave-Top-K）。"""
from __future__ import annotations

import pandas as pd
import pytest

from quant_research.backtest.risk_spectrum import (
    AGGRESSIVE_OFFENSIVE_ETF_POOL,
    AggressiveStockConfig,
    ConservativeAllWeatherConfig,
    build_r4_aggressive_etf_config,
    compute_leave_top_k_symbols,
    run_aggressive_stock_backtest,
    run_conservative_all_weather_backtest,
)


def _make_etf_df(dates: pd.DatetimeIndex, prices: list[float]) -> pd.DataFrame:
    return pd.DataFrame({
        "date": dates,
        "open": prices,
        "high": prices,
        "low": prices,
        "close": prices,
    })


def test_r1_all_weather_threshold_rebalance_and_min_commission() -> None:
    # 构造 4 个月日线：城投债平稳，黄金大涨触发 >8% 偏离再平衡
    dates = pd.bdate_range("2024-01-02", periods=90)
    n = len(dates)
    bond = [10.0] * n
    div = [1.2] * n
    # 第 2 个月后黄金翻倍以触发 >8% 偏离
    gold = [5.0 if i < 25 else 10.0 for i in range(n)]
    feeds = {
        "511220.SH": _make_etf_df(dates, bond),
        "512890.SH": _make_etf_df(dates, div),
        "518880.SH": _make_etf_df(dates, gold),
    }
    cfg = ConservativeAllWeatherConfig(
        initial_capital=13000.0,
        drift_threshold=0.08,
        min_trade_yuan=1000.0,
        min_commission=5.0,
    )
    res = run_conservative_all_weather_backtest(feeds, cfg, start_date="2024-01-01")
    # 初始建仓 3 笔 + 黄金暴涨触发至少 1 笔卖出再平衡
    assert res.total_trades >= 4
    assert res.total_commission >= res.total_trades * 5.0 - 1e-6
    assert any(t["side"] == "SELL" and t["symbol"] == "518880.SH" for t in res.trade_log)
    assert res.final_value > 13000.0


def test_r4_aggressive_etf_config_uses_pure_offensive_pool() -> None:
    cfg = build_r4_aggressive_etf_config(initial_capital=13000.0)
    assert cfg.symbols == AGGRESSIVE_OFFENSIVE_ETF_POOL
    assert cfg.vol_adjust is False
    assert cfg.ma_filter_days == 20
    assert cfg.lookback == 20
    assert "518880.SH" not in cfg.symbols
    assert "512890.SH" not in cfg.symbols


def _make_synthetic_r5_snapshots() -> tuple[dict, dict]:
    # 7 个月预热 + 2 个实测月（201901, 201902）
    warmup_dates = [
        "20180131", "20180228", "20180330", "20180427",
        "20180531", "20180629", "20180731", "20180831", "20180928",
    ]
    month_pairs = [
        {"ym": "201811", "signal_date": "20181031", "exec_date": "20181101"},
        {"ym": "201812", "signal_date": "20181130", "exec_date": "20181203"},
        {"ym": "201901", "signal_date": "20181228", "exec_date": "20190102"},
        {"ym": "201902", "signal_date": "20190131", "exec_date": "20190201"},
    ]
    # 4 只候选股：
    # 600001.SH：主板合格（bank），公告日 <= signal_date
    # 600002.SH：主板同行业（bank），测试 max_per_industry=1
    # 688001.SH：科创板，必须被主板权限拦截
    # 600003.SH：公告日 20190115（晚于 20181228），测试 PIT 零前视！
    stock_basic = pd.DataFrame([
        {"ts_code": "600001.SH", "name": "主板甲", "industry": "银行", "list_date": "20100101", "delist_date": None, "market": "主板"},
        {"ts_code": "600002.SH", "name": "主板乙", "industry": "银行", "list_date": "20100101", "delist_date": None, "market": "主板"},
        {"ts_code": "688001.SH", "name": "科创丙", "industry": "半导体", "list_date": "20100101", "delist_date": None, "market": "科创板"},
        {"ts_code": "600003.SH", "name": "未来丁", "industry": "化工", "list_date": "20100101", "delist_date": None, "market": "主板"},
    ])
    all_sig_dates = warmup_dates + [mp["signal_date"] for mp in month_pairs]
    warmup_daily, warmup_adj = {}, {}
    daily_map, adj_map, db_map = {}, {}, {}

    for step, td in enumerate(all_sig_dates):
        px = 10.0 + step * 0.5  # 稳步上涨，具备正 6M-1M 动量与贴近 52W 高点
        dl = pd.DataFrame([
            {"ts_code": c, "open": px, "high": px, "low": px, "close": px, "pct_chg": 0.5, "vol": 1e6, "amount": 100000.0}
            for c in ("600001.SH", "600002.SH", "688001.SH", "600003.SH")
        ])
        af = pd.DataFrame([{"ts_code": c, "adj_factor": 1.0} for c in ("600001.SH", "600002.SH", "688001.SH", "600003.SH")])
        if td in warmup_dates:
            warmup_daily[td] = dl
            warmup_adj[td] = af
        else:
            daily_map[td] = dl
            adj_map[td] = af
            db_map[td] = pd.DataFrame([
                {"ts_code": c, "close": px, "dv_ttm": 2.0, "pe_ttm": 15.0, "pb": 1.5, "total_mv": 1000000.0, "turnover_rate": 2.0}
                for c in ("600001.SH", "600002.SH", "688001.SH", "600003.SH")
            ])

    for mp in month_pairs:
        ed = mp["exec_date"]
        # 600003.SH 在 20190201 开盘跳空 +8%（用于 R5_B 跳空拒追校验）
        daily_map[ed] = pd.DataFrame([
            {"ts_code": "600001.SH", "open": 16.0, "high": 16.2, "low": 15.8, "close": 16.1, "pct_chg": 1.0, "vol": 1e6, "amount": 100000.0},
            {"ts_code": "600002.SH", "open": 16.0, "high": 16.2, "low": 15.8, "close": 16.1, "pct_chg": 1.0, "vol": 1e6, "amount": 100000.0},
            {"ts_code": "688001.SH", "open": 16.0, "high": 16.2, "low": 15.8, "close": 16.1, "pct_chg": 1.0, "vol": 1e6, "amount": 100000.0},
            {"ts_code": "600003.SH", "open": 17.5, "high": 17.8, "low": 17.2, "close": 17.6, "pct_chg": 9.4, "vol": 1e6, "amount": 100000.0},
        ])
        adj_map[ed] = pd.DataFrame([{"ts_code": c, "adj_factor": 1.0} for c in ("600001.SH", "600002.SH", "688001.SH", "600003.SH")])

    income_annual = pd.DataFrame([
        {"ts_code": "600001.SH", "ann_date": "20180401", "f_ann_date": "20180401", "end_date": "20171231", "n_income_attr_p": 1e9},
        {"ts_code": "600002.SH", "ann_date": "20180401", "f_ann_date": "20180401", "end_date": "20171231", "n_income_attr_p": 1e9},
        {"ts_code": "688001.SH", "ann_date": "20180401", "f_ann_date": "20180401", "end_date": "20171231", "n_income_attr_p": 1e9},
        {"ts_code": "600003.SH", "ann_date": "20190115", "f_ann_date": "20190115", "end_date": "20181231", "n_income_attr_p": 1e9},
    ])
    cashflow_annual = pd.DataFrame([
        {"ts_code": "600001.SH", "ann_date": "20180401", "f_ann_date": "20180401", "end_date": "20171231", "n_cashflow_act": 1.2e9},
        {"ts_code": "600002.SH", "ann_date": "20180401", "f_ann_date": "20180401", "end_date": "20171231", "n_cashflow_act": 1.2e9},
        {"ts_code": "688001.SH", "ann_date": "20180401", "f_ann_date": "20180401", "end_date": "20171231", "n_cashflow_act": 1.2e9},
        {"ts_code": "600003.SH", "ann_date": "20190115", "f_ann_date": "20190115", "end_date": "20181231", "n_cashflow_act": 1.2e9},
    ])
    fina_q = pd.DataFrame([
        {"ts_code": "600001.SH", "ann_date": "20181020", "end_date": "20180930", "roe": 12.0, "netprofit_yoy": 35.0, "q_profit_yoy": 40.0, "q_profit_qoq": 10.0, "ocfps": 1.5},
        {"ts_code": "600002.SH", "ann_date": "20181020", "end_date": "20180930", "roe": 11.0, "netprofit_yoy": 32.0, "q_profit_yoy": 35.0, "q_profit_qoq": 8.0, "ocfps": 1.4},
        {"ts_code": "688001.SH", "ann_date": "20181020", "end_date": "20180930", "roe": 20.0, "netprofit_yoy": 80.0, "q_profit_yoy": 80.0, "q_profit_qoq": 20.0, "ocfps": 2.0},
        {"ts_code": "600003.SH", "ann_date": "20190115", "end_date": "20181231", "roe": 18.0, "netprofit_yoy": 60.0, "q_profit_yoy": 60.0, "q_profit_qoq": 15.0, "ocfps": 1.8},
    ])
    forecast_df = pd.DataFrame([
        {"ts_code": "600003.SH", "ann_date": "20190120", "end_date": "20181231", "type": "预增", "p_change_min": 80.0, "p_change_max": 100.0},
    ])

    div_snap = {
        "month_pairs": month_pairs,
        "daily_basic": db_map,
        "daily": daily_map,
        "adj_factor": adj_map,
        "stock_basic": stock_basic,
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "income_annual": income_annual,
        "cashflow_annual": cashflow_annual,
        "last_trade_date": "20190201",
    }
    r5_supp = {
        "fina_indicator_quarterly": fina_q,
        "forecast_all": forecast_df,
        "warmup_2018_dates": warmup_dates,
        "warmup_2018_daily": warmup_daily,
        "warmup_2018_adj": warmup_adj,
    }
    return div_snap, r5_supp


def test_r5_a_enforces_pit_mainboard_and_industry_cap() -> None:
    div_snap, r5_supp = _make_synthetic_r5_snapshots()
    cfg = AggressiveStockConfig(paradigm="R5_A", top_k=2, max_per_industry=1)
    res = run_aggressive_stock_backtest(div_snap, r5_supp, cfg, start_ym="201901")

    jan_buys = [t["symbol"] for t in res.trade_log if t["date"] == "20190102" and t["side"] == "BUY"]
    # 科创板 688001 不可买；600003 公告日 20190115 不可在 20181228 提前看见；同行业银行 600001/600002 至多买 1 只！
    assert "688001.SH" not in jan_buys
    assert "600003.SH" not in jan_buys
    assert len(jan_buys) == 1
    assert jan_buys[0] in ("600001.SH", "600002.SH")


def test_r5_b_pead_blocks_excessive_open_gap() -> None:
    div_snap, r5_supp = _make_synthetic_r5_snapshots()
    cfg = AggressiveStockConfig(paradigm="R5_B", top_k=2)
    res = run_aggressive_stock_backtest(div_snap, r5_supp, cfg, start_ym="201901")
    # 600003.SH 20190120 预告预增，但 20190201 开盘相对 20190131(16.0) 跳空 +9.375% >= 7.0%，必须拒追
    feb_buys = [t["symbol"] for t in res.trade_log if t["date"] == "20190201" and t["side"] == "BUY"]
    assert "600003.SH" not in feb_buys


def test_compute_leave_top_k_symbols_ranks_realized_pnl() -> None:
    log = [
        {"symbol": "600001.SH", "side": "BUY", "shares": 100, "price": 10.0, "comm": 5.0, "stamp": 0.0},
        {"symbol": "600001.SH", "side": "SELL", "shares": 100, "price": 20.0, "comm": 5.0, "stamp": 1.0},
        {"symbol": "600002.SH", "side": "BUY", "shares": 100, "price": 10.0, "comm": 5.0, "stamp": 0.0},
        {"symbol": "600002.SH", "side": "SELL", "shares": 100, "price": 12.0, "comm": 5.0, "stamp": 0.6},
        {"symbol": "600003.SH", "side": "BUY", "shares": 100, "price": 10.0, "comm": 5.0, "stamp": 0.0},
        {"symbol": "600003.SH", "side": "SELL", "shares": 100, "price": 8.0, "comm": 5.0, "stamp": 0.4},
    ]
    assert compute_leave_top_k_symbols(log, k=3) == ("600001.SH", "600002.SH")


def test_r1_slippage_and_capital_scaling_invariants() -> None:
    dates = pd.bdate_range("2024-01-02", periods=90)
    n = len(dates)
    feeds = {
        "511220.SH": _make_etf_df(dates, [10.0 + i * 0.005 for i in range(n)]),
        "512890.SH": _make_etf_df(dates, [1.2 + i * 0.002 for i in range(n)]),
        "518880.SH": _make_etf_df(dates, [5.0 if i < 25 else 8.5 for i in range(n)]),
    }
    base = run_conservative_all_weather_backtest(
        feeds, ConservativeAllWeatherConfig(initial_capital=13000.0, slippage_bps=10.0), start_date="2024-01-01"
    )
    high_slip = run_conservative_all_weather_backtest(
        feeds, ConservativeAllWeatherConfig(initial_capital=13000.0, slippage_bps=30.0), start_date="2024-01-01"
    )
    scaled = run_conservative_all_weather_backtest(
        feeds, ConservativeAllWeatherConfig(initial_capital=50000.0, slippage_bps=10.0), start_date="2024-01-01"
    )
    assert high_slip.final_value < base.final_value
    # 50k 资金下华泰最低 ¥5 佣金磨损率应显著低于 13k
    assert (scaled.total_commission / 50000.0) < (base.total_commission / 13000.0)
