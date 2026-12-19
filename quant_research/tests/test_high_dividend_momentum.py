# -*- coding: utf-8 -*-
"""Satellite B（真高股息 + 中期动量）PIT 引擎离线单元测试"""
from __future__ import annotations

import pandas as pd

from quant_research.backtest.high_dividend_momentum import (
    HighDivConfig,
    dividend_tax_rate,
    is_main_board,
    latest_pit_ni_ocf,
    run_high_dividend_backtest,
    select_candidates_pit,
    stamp_duty_rate,
)


def test_main_board_and_stamp_duty_rules():
    assert is_main_board("600519.SH") is True
    assert is_main_board("000001.SZ") is True
    assert is_main_board("688981.SH") is False  # 科创板排除
    assert is_main_board("300750.SZ") is False  # 创业板排除
    assert is_main_board("832566.BJ") is False  # 北交所排除
    assert stamp_duty_rate("20230825") == 0.001
    assert stamp_duty_rate("20230828") == 0.0005
    assert dividend_tax_rate(1) == 0.20
    assert dividend_tax_rate(6) == 0.10
    assert dividend_tax_rate(13) == 0.0


def test_pit_financials_never_leak_future_ann_date():
    pit = {
        "600001.SH": [
            ("20230420", "20221231", 100.0, 120.0),
            ("20240425", "20231231", 200.0, 50.0),
        ]
    }
    # 2024-03-31 时 2023 年报尚未披露，只能读到 2022 年报 (100, 120)
    assert latest_pit_ni_ocf(pit, "600001.SH", "20240331") == (100.0, 120.0)
    # 2024-04-30 时可读到 2023 年报 (200, 50)
    assert latest_pit_ni_ocf(pit, "600001.SH", "20240430") == (200.0, 50.0)


def test_true_dividend_filter_rejects_fake_cashflow_and_borrow_to_pay():
    db = pd.DataFrame({
        "ts_code": ["600001.SH", "600002.SH", "600003.SH", "688001.SH"],
        "close": [10.0, 10.0, 10.0, 10.0],
        "dv_ttm": [6.0, 8.0, 9.0, 7.0],
        "pe_ttm": [8.0, 8.0, 8.0, 8.0],
        "total_mv": [1_000_000.0, 1_000_000.0, 1_000_000.0, 1_000_000.0],  # 100 亿元
    })
    # 600001: NI=10亿, OCF=12亿, 股息6亿 (真高股息，通过)
    # 600002: NI=10亿, OCF=5亿 (OCF/NI=0.5 < 1，纸面利润被拒)
    # 600003: NI=6亿, OCF=8亿, 股息9亿 (派息率 1.5 > 1，借债分红被拒)
    pit = {
        "600001.SH": [("20240401", "20231231", 10e8, 12e8)],
        "600002.SH": [("20240401", "20231231", 10e8, 5e8)],
        "600003.SH": [("20240401", "20231231", 6e8, 8e8)],
        "688001.SH": [("20240401", "20231231", 10e8, 12e8)],
    }
    cfg = HighDivConfig(top_k=2, momentum_months=0, require_true_cash_div=True)
    cands = select_candidates_pit(
        "20240430", db, {}, {}, pit, {}, {"600001.SH": "甲", "600002.SH": "乙", "600003.SH": "丙"}, cfg
    )
    assert [c["ts_code"] for c in cands] == ["600001.SH"]


def test_backtest_enforces_100_lot_huatai_fee_and_cash_months():
    # 构造 3 个月合成行情验证整手、华泰最低 ¥5 佣金、印花税与 4 月空仓
    mp = [
        {"ym": "202403", "signal_date": "20240229", "exec_date": "20240301"},
        {"ym": "202404", "signal_date": "20240329", "exec_date": "20240401"},
        {"ym": "202405", "signal_date": "20240430", "exec_date": "20240506"},
    ]
    db = pd.DataFrame({
        "ts_code": ["600001.SH"],
        "close": [10.0],
        "dv_ttm": [6.0],
        "pe_ttm": [8.0],
        "total_mv": [1_000_000.0],
    })
    daily_map = {
        "20240229": pd.DataFrame({"ts_code": ["600001.SH"], "open": [10.0], "close": [10.0], "pct_chg": [0.0]}),
        "20240301": pd.DataFrame({"ts_code": ["600001.SH"], "open": [10.0], "close": [10.2], "pct_chg": [2.0]}),
        "20240329": pd.DataFrame({"ts_code": ["600001.SH"], "open": [10.5], "close": [10.5], "pct_chg": [1.0]}),
        "20240401": pd.DataFrame({"ts_code": ["600001.SH"], "open": [11.0], "close": [11.0], "pct_chg": [1.0]}),
        "20240430": pd.DataFrame({"ts_code": ["600001.SH"], "open": [11.0], "close": [11.0], "pct_chg": [0.0]}),
        "20240506": pd.DataFrame({"ts_code": ["600001.SH"], "open": [11.2], "close": [11.5], "pct_chg": [1.0]}),
    }
    adj_map = {k: pd.DataFrame({"ts_code": ["600001.SH"], "adj_factor": [1.0]}) for k in daily_map}
    snap = {
        "last_trade_date": "20240506",
        "month_pairs": mp,
        "stock_basic": pd.DataFrame({"ts_code": ["600001.SH"], "name": ["高息样本"]}),
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "daily_basic": {"20240229": db, "20240329": db, "20240430": db},
        "daily": daily_map,
        "adj_factor": adj_map,
        "income_annual": pd.DataFrame({
            "ts_code": ["600001.SH"], "ann_date": ["20230401"], "f_ann_date": ["20230401"],
            "end_date": ["20221231"], "n_income_attr_p": [10e8],
        }),
        "cashflow_annual": pd.DataFrame({
            "ts_code": ["600001.SH"], "ann_date": ["20230401"], "f_ann_date": ["20230401"],
            "end_date": ["20221231"], "n_cashflow_act": [12e8],
        }),
    }
    cfg = HighDivConfig(top_k=1, initial_capital=13000.0, momentum_months=0, cash_months=(4,))
    res = run_high_dividend_backtest(snap, cfg, start_ym="202403")
    # 3月买、4月财报空仓卖、5月再买 → 3 笔成交
    assert res.total_trades == 3
    assert res.months_in_cash == 1
    assert all(t["shares"] % 100 == 0 for t in res.trade_log)
    assert all(t["comm"] >= 5.0 for t in res.trade_log)
    assert res.total_stamp_duty > 0.0


def test_walk_forward_bootstrap_and_regime_helpers():
    import importlib.util
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "run_v6_walk_forward_audit.py"
    spec = importlib.util.spec_from_file_location("wf_audit_test", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    idx = pd.date_range("2022-01-31", periods=36, freq="ME")
    strat = pd.Series([0.025, 0.015, 0.03] * 12, index=idx)
    bench = pd.Series([0.005, 0.004, 0.006] * 12, index=idx)
    hs300 = pd.Series([-0.04, 0.005, 0.04] * 12, index=idx)

    boot = mod.block_bootstrap_ci(strat, bench, n_boot=300, block_len=3, seed=7)
    assert boot["prob_positive_cagr"] == 1.0
    assert boot["prob_beat_512890"] == 1.0
    assert boot["cagr_ci95_pct"][0] > 0.0

    reg = mod.regime_breakdown(strat, hs300)
    assert reg["bear_months(HS300<-2%)"]["months"] == 12
    assert reg["flat_months(-2%~+2%)"]["months"] == 12
    assert reg["bull_months(HS300>+2%)"]["months"] == 12


def test_max_per_industry_cap_prevents_same_sector_duplication():
    mp = [{"ym": "202403", "signal_date": "20240229", "exec_date": "20240301"}]
    db = pd.DataFrame({
        "ts_code": ["600001.SH", "600002.SH", "600003.SH"],
        "close": [10.0, 10.0, 10.0],
        "dv_ttm": [8.0, 7.5, 6.0],  # 前两名同属银行，第三名属电力
        "pe_ttm": [6.0, 6.0, 10.0],
        "total_mv": [1_000_000.0, 1_000_000.0, 1_000_000.0],
    })
    daily_map = {
        "20240229": pd.DataFrame({"ts_code": ["600001.SH", "600002.SH", "600003.SH"], "open": [10.0]*3, "close": [10.0]*3, "pct_chg": [0.0]*3, "amount": [100000.0]*3}),
        "20240301": pd.DataFrame({"ts_code": ["600001.SH", "600002.SH", "600003.SH"], "open": [10.0]*3, "close": [10.0]*3, "pct_chg": [0.0]*3, "amount": [100000.0]*3}),
    }
    adj_map = {k: pd.DataFrame({"ts_code": ["600001.SH", "600002.SH", "600003.SH"], "adj_factor": [1.0]*3}) for k in daily_map}
    snap = {
        "last_trade_date": "20240301",
        "month_pairs": mp,
        "stock_basic": pd.DataFrame({
            "ts_code": ["600001.SH", "600002.SH", "600003.SH"],
            "name": ["银行A", "银行B", "电力C"],
            "industry": ["银行", "银行", "电力"],
        }),
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "daily_basic": {"20240229": db},
        "daily": daily_map,
        "adj_factor": adj_map,
        "income_annual": pd.DataFrame({
            "ts_code": ["600001.SH", "600002.SH", "600003.SH"],
            "ann_date": ["20230401"]*3, "f_ann_date": ["20230401"]*3,
            "end_date": ["20221231"]*3, "n_income_attr_p": [10e8]*3,
        }),
        "cashflow_annual": pd.DataFrame({
            "ts_code": ["600001.SH", "600002.SH", "600003.SH"],
            "ann_date": ["20230401"]*3, "f_ann_date": ["20230401"]*3,
            "end_date": ["20221231"]*3, "n_cashflow_act": [12e8]*3,
        }),
    }
    cfg = HighDivConfig(top_k=2, initial_capital=13000.0, momentum_months=0, max_per_industry=1)
    res = run_high_dividend_backtest(snap, cfg, start_ym="202403")
    bought = [t["symbol"] for t in res.trade_log if t["side"] == "BUY"]
    # 必须跳过同属银行的第 2 名 600002.SH，选入不同行业的 600003.SH
    assert bought == ["600001.SH", "600003.SH"]


def test_zero_lookahead_open_limit_and_exclude_symbols():
    mp = [{"ym": "202403", "signal_date": "20240229", "exec_date": "20240301"}]
    db = pd.DataFrame({
        "ts_code": ["600001.SH", "600002.SH", "600003.SH"],
        "close": [10.0, 10.0, 10.0],
        "dv_ttm": [8.0, 7.5, 6.0],
        "pe_ttm": [6.0, 6.0, 10.0],
        "total_mv": [1_000_000.0, 1_000_000.0, 1_000_000.0],
    })
    # 600001: 开盘平开(10.0)但尾盘涨停(pct_chg=10.0) -> 09:30 开盘应能买入（无收盘前视）
    # 600002: 开盘一字涨停(open=11.0 vs prev_close=10.0) -> 09:30 买不到应跳过
    daily_map = {
        "20240229": pd.DataFrame({"ts_code": ["600001.SH", "600002.SH", "600003.SH"], "open": [10.0]*3, "close": [10.0]*3, "pct_chg": [0.0]*3, "amount": [100000.0]*3}),
        "20240301": pd.DataFrame({"ts_code": ["600001.SH", "600002.SH", "600003.SH"], "open": [10.0, 11.0, 10.0], "close": [11.0, 11.0, 10.0], "pct_chg": [10.0, 10.0, 0.0], "amount": [100000.0]*3}),
    }
    adj_map = {k: pd.DataFrame({"ts_code": ["600001.SH", "600002.SH", "600003.SH"], "adj_factor": [1.0]*3}) for k in daily_map}
    snap = {
        "last_trade_date": "20240301",
        "month_pairs": mp,
        "stock_basic": pd.DataFrame({
            "ts_code": ["600001.SH", "600002.SH", "600003.SH"],
            "name": ["股A", "股B", "股C"],
            "industry": ["银行", "电力", "水运"],
        }),
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "daily_basic": {"20240229": db},
        "daily": daily_map,
        "adj_factor": adj_map,
        "income_annual": pd.DataFrame({
            "ts_code": ["600001.SH", "600002.SH", "600003.SH"],
            "ann_date": ["20230401"]*3, "f_ann_date": ["20230401"]*3,
            "end_date": ["20221231"]*3, "n_income_attr_p": [10e8]*3,
        }),
        "cashflow_annual": pd.DataFrame({
            "ts_code": ["600001.SH", "600002.SH", "600003.SH"],
            "ann_date": ["20230401"]*3, "f_ann_date": ["20230401"]*3,
            "end_date": ["20221231"]*3, "n_cashflow_act": [12e8]*3,
        }),
    }
    res1 = run_high_dividend_backtest(snap, HighDivConfig(top_k=2, initial_capital=13000.0, momentum_months=0), start_ym="202403")
    bought1 = [t["symbol"] for t in res1.trade_log if t["side"] == "BUY"]
    assert bought1 == ["600001.SH"]

    res2 = run_high_dividend_backtest(
        snap,
        HighDivConfig(top_k=2, initial_capital=13000.0, momentum_months=0, exclude_symbols=("600001.SH",)),
        start_ym="202403",
    )
    bought2 = [t["symbol"] for t in res2.trade_log if t["side"] == "BUY"]
    assert bought2 == ["600003.SH"]


def test_build_v6_intake_verdicts_emits_valid_schema_and_shadow_cap():
    import importlib.util
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "build_v6_intake_verdicts.py"
    spec = importlib.util.spec_from_file_location("build_v6_intake_verdicts_test", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    verdicts = mod.build_v6_verdicts(
        cmp_doc={"dsr_n_trials": 17, "strategies": {}},
        wf_doc={"walk_forward_oos_2020_2026": {}, "block_bootstrap_95ci_2019_2026": {}},
        stress_doc={"b1_stress_tests": {}, "c3_stress_tests": {}},
        data_as_of="2026-12-04",
    )
    by_id = {v["strategy_id"]: v for v in verdicts}
    assert set(by_id.keys()) == {
        "etf_cross_asset_r2_momentum",
        "high_dividend_momentum_9m",
        "etf_momentum",
        "cb_ytm_floor",
    }
    for v in verdicts:
        assert v["schema_version"] == "strategy_intake_verdict_v1"
        assert v["data_as_of"] == "2026-12-04"
    assert by_id["etf_cross_asset_r2_momentum"]["verdict"] == "promote"
    assert by_id["etf_cross_asset_r2_momentum"]["promotion_cap"] == "shadow"
    assert by_id["high_dividend_momentum_9m"]["verdict"] == "promote"
    assert by_id["high_dividend_momentum_9m"]["promotion_cap"] == "shadow"
    assert by_id["etf_momentum"]["verdict"] == "reject"
    assert by_id["cb_ytm_floor"]["verdict"] == "reject"

    # 传入 risk_spectrum_doc 时增量生成 R1 与 R5-E 影子晋级裁决，跳过 FAIL 策略
    rs_verdicts = mod.build_v6_verdicts(
        cmp_doc={"dsr_n_trials": 17, "strategies": {}},
        wf_doc={"walk_forward_oos_2020_2026": {}, "block_bootstrap_95ci_2019_2026": {}},
        stress_doc={"b1_stress_tests": {}, "c3_stress_tests": {}},
        data_as_of="2026-12-07",
        risk_spectrum_doc={
            "n_trials_dsr": 28,
            "results": [
                {"key": "R1_固收+迷你全天候", "verdict": "PASS", "cagr_pct": 8.56, "mdd_pct": -8.63},
                {"key": "R4_纯进攻高波ETF", "verdict": "FAIL", "cagr_pct": 21.62, "mdd_pct": -41.02},
                {"key": "R5_E_C3Top1", "verdict": "PASS", "cagr_pct": 17.35, "mdd_pct": -35.24},
            ],
        },
    )
    rs_ids = {v["strategy_id"]: v for v in rs_verdicts}
    assert "conservative_all_weather_r1" in rs_ids
    assert "high_dividend_momentum_9m_top1" in rs_ids
    assert rs_ids["conservative_all_weather_r1"]["promotion_cap"] == "shadow"
    assert rs_ids["high_dividend_momentum_9m_top1"]["promotion_cap"] == "shadow"


def test_export_satellite_b_signal_preserves_selected_beyond_top10_under_industry_cap():
    import importlib.util
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "export_satellite_b_signal.py"
    spec = importlib.util.spec_from_file_location("export_satellite_b_signal_test", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # 构造 12 只股票：前 10 名全部为银行，第 11 名为电力、第 12 名为交运
    codes = [f"6000{i:02d}.SH" for i in range(1, 13)]
    industries = ["银行"] * 10 + ["电力", "交运"]
    dvs = [9.0 - 0.1 * i for i in range(12)]
    db = pd.DataFrame({
        "ts_code": codes,
        "close": [10.0] * 12,
        "dv_ttm": dvs,
        "pe_ttm": [6.0] * 12,
        "total_mv": [1_000_000.0] * 12,
    })
    dl = pd.DataFrame({"ts_code": codes, "open": [10.0] * 12, "close": [10.0] * 12, "amount": [100000.0] * 12})
    af = pd.DataFrame({"ts_code": codes, "adj_factor": [1.0] * 12})
    snap = {
        "month_pairs": [{"ym": "202701", "signal_date": "20261231", "exec_date": "20270104"}],
        "stock_basic": pd.DataFrame({"ts_code": codes, "name": [f"股{i}" for i in range(1, 13)], "industry": industries}),
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "daily_basic": {"20261231": db},
        "daily": {"20261231": dl},
        "adj_factor": {"20261231": af},
        "income_annual": pd.DataFrame({
            "ts_code": codes, "ann_date": ["20260401"] * 12, "f_ann_date": ["20260401"] * 12,
            "end_date": ["20251231"] * 12, "n_income_attr_p": [10e8] * 12,
        }),
        "cashflow_annual": pd.DataFrame({
            "ts_code": codes, "ann_date": ["20260401"] * 12, "f_ann_date": ["20260401"] * 12,
            "end_date": ["20251231"] * 12, "n_cashflow_act": [12e8] * 12,
        }),
    }
    cfg = HighDivConfig(top_k=2, momentum_months=0, max_per_industry=1)
    sig = mod.generate_satellite_b_signal(snap, cfg)
    assert sig["selected"] == ["600001.SH", "600011.SH"]
    assert [r["symbol"] for r in sig["selected_details"]] == ["600001.SH", "600011.SH"]
    assert len(sig["top_candidates"]) == 12


def test_export_satellite_b_signal_live_2027_01_04_rollover_and_pagination():
    """验证 2027-01-04 跨年首日 --live 准确锁定 20261231 信号日、202701 调仓月，并完整翻页保留第 2 页深市股票。"""
    import importlib.util
    from datetime import date
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "export_satellite_b_signal.py"
    spec = importlib.util.spec_from_file_location("export_satellite_b_live_test", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # 构造 2026-01..2026-12 每月 2 个交易日 + 2027-01-04（元旦 01-01~01-03 休市）
    open_dates = []
    for m in range(1, 13):
        open_dates.append(f"2026{m:02d}15")
        open_dates.append(f"2026{m:02d}28" if m != 12 else "20261231")
    open_dates.append("20270104")

    cf_calls: list[tuple[str, int, int]] = []
    inc_periods: list[str] = []

    class _FakePro:
        def trade_cal(self, **kw):
            return pd.DataFrame({"cal_date": open_dates})

        def daily_basic(self, **kw):
            if kw.get("offset", 0) > 0:
                return pd.DataFrame()
            assert kw["trade_date"] == "20261231"
            return pd.DataFrame({
                "ts_code": ["601838.SH", "000888.SZ"],
                "close": [18.0, 12.0],
                "dv_ttm": [6.5, 8.2],
                "pe_ttm": [6.5, 7.0],
                "pb": [0.9, 1.0],
                "total_mv": [1_000_000.0, 1_200_000.0],
                "turnover_rate": [1.0, 1.2],
            })

        def daily(self, **kw):
            if kw.get("offset", 0) > 0:
                return pd.DataFrame()
            td = kw["trade_date"]
            if td == "20261231":
                return pd.DataFrame({
                    "ts_code": ["601838.SH", "000888.SZ"],
                    "open": [18.0, 12.0],
                    "close": [18.0, 12.0],
                    "amount": [200000.0, 220000.0],
                })
            # 9M 前收盘价较低，确保两只股票 9M 动量均为正
            return pd.DataFrame({"ts_code": ["601838.SH", "000888.SZ"], "close": [15.0, 9.0]})

        def adj_factor(self, **kw):
            if kw.get("offset", 0) > 0:
                return pd.DataFrame()
            return pd.DataFrame({"ts_code": ["601838.SH", "000888.SZ"], "adj_factor": [1.0, 1.0]})

        def stock_basic(self, **kw):
            if kw.get("offset", 0) > 0:
                return pd.DataFrame()
            return pd.DataFrame({
                "ts_code": ["601838.SH", "000888.SZ"],
                "name": ["沪银行样本", "深高息样本"],
                "industry": ["银行", "水运"],
                "list_date": ["20180101", "20180101"],
            })

        def namechange(self, **kw):
            return pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"])

        def income_vip(self, **kw):
            if kw.get("offset", 0) > 0:
                return pd.DataFrame()
            inc_periods.append(kw["period"])
            if kw["period"] != "20251231":
                return pd.DataFrame()
            return pd.DataFrame({
                "ts_code": ["601838.SH", "000888.SZ"],
                "ann_date": ["20260420", "20260420"],
                "f_ann_date": ["20260420", "20260420"],
                "end_date": ["20251231", "20251231"],
                "n_income_attr_p": [15e8, 16e8],
            })

        def cashflow_vip(self, **kw):
            limit = int(kw["limit"])
            offset = int(kw["offset"])
            cf_calls.append((kw["period"], limit, offset))
            if kw["period"] != "20251231":
                return pd.DataFrame()
            # 模拟 page 0 返回满页 limit 行（仅含沪市 601838.SH 与占位行），深市 000888.SZ 落在 page 1！
            if offset == 0:
                filler = [f"699{i:03d}.SH" for i in range(limit - 1)]
                codes = ["601838.SH", *filler]
                return pd.DataFrame({
                    "ts_code": codes,
                    "ann_date": ["20260420"] * limit,
                    "f_ann_date": ["20260420"] * limit,
                    "end_date": ["20251231"] * limit,
                    "n_cashflow_act": [18e8] * limit,
                })
            if offset == limit:
                return pd.DataFrame({
                    "ts_code": ["000888.SZ"],
                    "ann_date": ["20260420"],
                    "f_ann_date": ["20260420"],
                    "end_date": ["20251231"],
                    "n_cashflow_act": [20e8],
                })
            return pd.DataFrame()

    cfg = HighDivConfig(top_k=2, momentum_months=9, require_true_cash_div=True, require_pos_momentum=True)
    sig = mod.generate_satellite_b_signal_live(
        cfg, current_holds=["601838.SH"], as_of=date(2027, 1, 4), pro=_FakePro()
    )
    assert sig["rebalance_ym"] == "202701"
    assert sig["signal_date"] == "2026-12-31"
    assert sig["exec_date"] == "2027-01-04"
    assert inc_periods == ["20241231", "20251231"]
    assert ("20251231", 5000, 0) in cf_calls and ("20251231", 5000, 5000) in cf_calls
    # 位于 page 1 的深市股票 000888.SZ 必须被分页完整召回并入选 Top-2！
    assert set(sig["selected"]) == {"601838.SH", "000888.SZ"}
