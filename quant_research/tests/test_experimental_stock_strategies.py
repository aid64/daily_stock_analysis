# -*- coding: utf-8 -*-
"""实验观察轨纯个股引擎（V1 价值 / T1 趋势突破+ATR止损 / S1 事件催化短波段）离线单元测试"""
from __future__ import annotations

import numpy as np
import pandas as pd

from quant_research.backtest.experimental_stock_strategies import (
    EventSwingConfig,
    TrendBreakoutConfig,
    ValueConfig,
    build_daily_indicator_store,
    build_event_signal_calendar,
    prepare_pit_value_records,
    run_event_swing_backtest,
    run_trend_breakout_backtest,
    select_value_candidates_pit,
)


def _make_daily_series(
    ts_code: str,
    dates: list[str],
    closes: list[float],
    *,
    opens: list[float] | None = None,
    vols: list[float] | None = None,
    amount_qian: float = 200000.0,
) -> pd.DataFrame:
    n = len(dates)
    c = np.asarray(closes, dtype=np.float64)
    o = np.asarray(opens, dtype=np.float64) if opens is not None else c.copy()
    pre = np.concatenate([[c[0]], c[:-1]])
    v = np.asarray(vols, dtype=np.float64) if vols is not None else np.full(n, 100000.0)
    return pd.DataFrame({
        "ts_code": [ts_code] * n,
        "trade_date": dates,
        "open": o.astype(np.float32),
        "high": (np.maximum(o, c) * 1.01).astype(np.float32),
        "low": (np.minimum(o, c) * 0.99).astype(np.float32),
        "close": c.astype(np.float32),
        "pre_close": pre.astype(np.float32),
        "pct_chg": ((c / pre - 1.0) * 100.0).astype(np.float32),
        "vol": v.astype(np.float32),
        "amount": np.full(n, amount_qian, dtype=np.float32),
        "adj_factor": np.ones(n, dtype=np.float32),
    })


def test_v1_pit_value_blocks_cyclical_negative_fcf_goodwill_and_future_ann_date():
    # 600001: 连续 3 年正 FCF + 低商誉 + 低负债 → 必须入选
    # 600002: 仅最近 1 年正 FCF（前两年负 FCF，典型周期顶峰）→ 必须淘汰
    # 600003: 商誉/净资产 30% > 15% → 必须淘汰
    # 600004: 2023 年报公告日为 20240430 > signal_date 20240331 → 严格 PIT 不得提前可见
    inc_rows, cf_rows, bs_rows, fq_rows = [], [], [], []
    for yr, ann in (("20211231", "20220420"), ("20221231", "20230420"), ("20231231", "20240320")):
        for sym, fcf_capex, gw, custom_ann in (
            ("600001.SH", 2e7, 1e7, ann),
            ("600002.SH", 2e8 if yr != "20231231" else 2e7, 1e7, ann),
            ("600003.SH", 2e7, 4e8, ann),
            ("600004.SH", 2e7, 1e7, "20240430" if yr == "20231231" else ann),
        ):
            inc_rows.append({"ts_code": sym, "ann_date": custom_ann, "f_ann_date": custom_ann, "end_date": yr, "n_income_attr_p": 1e8})
            cf_rows.append({"ts_code": sym, "ann_date": custom_ann, "f_ann_date": custom_ann, "end_date": yr, "n_cashflow_act": 1.2e8, "c_pay_acq_const_fiolta": fcf_capex})
            bs_rows.append({
                "ts_code": sym, "ann_date": custom_ann, "f_ann_date": custom_ann, "end_date": yr,
                "total_assets": 2e9, "total_liab": 8e8, "goodwill": gw,
                "money_cap": 5e8, "st_borr": 1e8, "lt_borr": 1e8, "bond_payable": 0.0,
                "non_cur_liab_due_1y": 0.0, "total_hldr_eqy_exc_min_int": 1e9,
            })
            fq_rows.append({"ts_code": sym, "ann_date": custom_ann, "end_date": yr, "roe": 14.0, "roe_dt": 13.0, "roic": 12.0, "grossprofit_margin": 35.0, "debt_to_assets": 40.0})

    pit = prepare_pit_value_records(
        pd.DataFrame(inc_rows), pd.DataFrame(bs_rows), pd.DataFrame(cf_rows), pd.DataFrame(fq_rows)
    )
    db = pd.DataFrame([
        {"ts_code": s, "pe_ttm": 12.0, "pb": 1.4, "total_mv": 1e6, "close": 10.0}
        for s in ("600001.SH", "600002.SH", "600003.SH", "600004.SH")
    ])
    cands = select_value_candidates_pit(
        "20240331",
        db,
        adj_price_now={},
        adj_price_prev={},
        pit_value=pit,
        st_lookup={},
        name_map={},
        ind_map={s: f"行业{i}" for i, s in enumerate(("600001.SH", "600002.SH", "600003.SH", "600004.SH"))},
        list_date_map={s: "20150101" for s in ("600001.SH", "600002.SH", "600003.SH", "600004.SH")},
        cfg=ValueConfig(mode="fcf_3y", min_years_listed=3),
    )
    assert [c["ts_code"] for c in cands] == ["600001.SH"]


def test_t1_trend_breakout_enforces_open_gap_skip_limit_down_lock_and_stop():
    dates = [d.strftime("%Y%m%d") for d in pd.bdate_range("2024-01-02", periods=80)]
    # 600100: 平盘 10.0 至第 65 天放量突破至 10.6，次日正常开盘 10.65 买入；第 70 天暴跌至 9.2 触发硬止损；
    #         第 71 天开盘一字跌停（-10%）卖不出顺延至第 72 天正常开盘卖出
    closes_a = [10.0] * 65 + [10.6, 10.7, 10.8, 10.5, 9.2, 8.28, 8.30] + [8.30] * 8
    opens_a = list(closes_a)
    opens_a[66] = 10.65          # 突破次日正常开盘（+0.47% < 5%）
    opens_a[70] = 8.28           # 9.2 * 0.90 = 8.28 一字跌停（-10%），当日应禁止卖出
    opens_a[71] = 8.20           # 次日解封正常开盘卖出
    vols_a = [100000.0] * 65 + [220000.0] + [100000.0] * 14

    # 600200: 同期突破但次日一字涨停（+10%），必须被跳过不追
    closes_b = [10.0] * 65 + [10.8, 11.88] + [11.88] * 13
    opens_b = list(closes_b)
    opens_b[66] = 11.88          # +10% 一字涨停，必须跳过
    vols_b = [100000.0] * 65 + [250000.0] + [100000.0] * 14

    daily_df = pd.concat([
        _make_daily_series("600100.SH", dates, closes_a, opens=opens_a, vols=vols_a),
        _make_daily_series("600200.SH", dates, closes_b, opens=opens_b, vols=vols_b),
    ], ignore_index=True)
    csi_df = pd.DataFrame({
        "ts_code": ["000300.SH"] * len(dates),
        "trade_date": dates,
        "close": np.linspace(3500.0, 3900.0, len(dates)),
    })
    store = build_daily_indicator_store(daily_df, csi_df, breakout_windows=(20,))
    div_snap = {
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "stock_basic": pd.DataFrame([
            {"ts_code": "600100.SH", "name": "示例甲", "industry": "机械"},
            {"ts_code": "600200.SH", "name": "示例乙", "industry": "电子"},
        ]),
    }
    q_lookup = {
        "600100.SH": [("20230420", 12.0, 1e8)],
        "600200.SH": [("20230420", 12.0, 1e8)],
    }
    res = run_trend_breakout_backtest(
        store,
        div_snap,
        q_lookup,
        TrendBreakoutConfig(top_k=2, breakout_window=20, regime_ma="ma20", hard_stop_pct=0.08),
        start_date=dates[60],
    )
    buys = [t for t in res.trade_log if t["side"] == "BUY"]
    sells = [t for t in res.trade_log if t["side"] == "SELL"]
    # 600200 开盘涨停必须被跳过，仅买入 600100
    assert [b["symbol"] for b in buys] == ["600100.SH"]
    assert res.exit_attribution.get("limit_up_or_gap_skipped", 0) >= 1
    # 600100 触发硬止损且遇到跌停锁死顺延卖出
    assert len(sells) == 1
    assert sells[0]["reason"] == "hard_stop"
    assert sells[0]["date"] == dates[71]
    assert res.exit_attribution.get("limit_down_blocked", 0) >= 1
    assert all(b["shares"] % 100 == 0 and b["fee"] >= 5.0 for b in buys)


def test_s1_event_calendar_zero_lookahead_and_repurchase_preplan_execution():
    dates = [d.strftime("%Y%m%d") for d in pd.bdate_range("2024-01-02", periods=50)]
    closes = [10.0] * 30 + [10.2, 10.5, 10.8] + [11.0] * 17
    daily_df = _make_daily_series("600300.SH", dates, closes)
    csi_df = pd.DataFrame({
        "ts_code": ["000300.SH"] * len(dates),
        "trade_date": dates,
        "close": np.full(len(dates), 3600.0),
    })
    store = build_daily_indicator_store(daily_df, csi_df, breakout_windows=(20,))
    ann_day = dates[29]
    rp_df = pd.DataFrame([
        {"ts_code": "600300.SH", "ann_date": ann_day, "proc": "预案", "amount": 0.0, "high_limit": 12.5},
        {"ts_code": "600301.SH", "ann_date": ann_day, "proc": "实施", "amount": 5e8, "high_limit": 12.5},
    ])
    cfg = EventSwingConfig(event_mode="repurchase", max_hold_days=5)
    cal = build_event_signal_calendar(dates, pd.DataFrame(), pd.DataFrame(), rp_df, cfg)
    # 严禁使用事后回填 amount 或历史被改写为完成的实施行，只命中带 high_limit 的预案 600300.SH
    assert ann_day in cal and [x[0] for x in cal[ann_day]] == ["600300.SH"]

    div_snap = {
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "stock_basic": pd.DataFrame([{"ts_code": "600300.SH", "name": "示例丙", "industry": "化工"}]),
    }
    res = run_event_swing_backtest(
        store,
        div_snap,
        {"forecast_all": pd.DataFrame()},
        {"holdertrade_in": pd.DataFrame(), "repurchase": rp_df},
        {"600300.SH": [("20230420", 10.0, 1e8)]},
        cfg,
        start_date=dates[25],
    )
    buys = [t for t in res.trade_log if t["side"] == "BUY"]
    sells = [t for t in res.trade_log if t["side"] == "SELL"]
    # 必须严格在 ann_date 之后的下一个交易日（dates[30]）开盘买入，杜绝当日偷看
    assert len(buys) == 1 and buys[0]["date"] == dates[30]
    assert len(sells) == 1 and sells[0]["reason"] == "holding_period_expired"


def test_experimental_signal_quarter_rollover_on_first_day_with_t_minus_1_data():
    """2027-01-04 14:25 跨季首日：signal_date 必须严格锁定 20261231（零前视），但 rebalance_quarter 必须升至 2027Q1。"""
    import importlib.util
    from pathlib import Path

    script_p = Path(__file__).resolve().parents[1] / "scripts" / "export_experimental_stock_signal.py"
    spec = importlib.util.spec_from_file_location("exp_sig_mod", script_p)
    assert spec and spec.loader
    exp_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exp_mod)

    dates = [d.strftime("%Y%m%d") for d in pd.bdate_range("2026-10-01", "2026-12-31")]
    daily_df = _make_daily_series("600100.SH", dates, [10.0] * len(dates))
    csi_df = pd.DataFrame({
        "ts_code": ["000300.SH"] * len(dates),
        "trade_date": dates,
        "close": np.full(len(dates), 3900.0),
    })
    inc_rows, bs_rows, cf_rows, fq_rows = [], [], [], []
    for yr, ann in (("20231231", "20240410"), ("20241231", "20250410"), ("20251231", "20260410")):
        inc_rows.append({"ts_code": "600100.SH", "ann_date": ann, "f_ann_date": ann, "end_date": yr, "n_income_attr_p": 8e8})
        bs_rows.append({
            "ts_code": "600100.SH", "ann_date": ann, "f_ann_date": ann, "end_date": yr,
            "money_cap": 35e8, "trad_asset": 0.0, "st_borr": 0.0, "lt_borr": 0.0,
            "non_cur_liab_due_1y": 0.0, "bond_payable": 0.0, "lease_liab": 0.0,
            "total_liab": 5e8, "total_assets": 50e8, "goodwill": 0.0,
            "total_hldr_eqy_exc_min_int": 45e8,
        })
        cf_rows.append({
            "ts_code": "600100.SH", "ann_date": ann, "f_ann_date": ann, "end_date": yr,
            "n_cashflow_act": 10e8, "c_pay_acq_const_fiolta": 1e8,
        })
        fq_rows.append({
            "ts_code": "600100.SH", "ann_date": ann, "f_ann_date": ann, "end_date": yr,
            "roe": 16.0, "roe_dt": 15.0, "roic": 14.0, "grossprofit_margin": 30.0, "debt_to_assets": 10.0,
        })
    div_snap = {
        "stock_basic": pd.DataFrame([{"ts_code": "600100.SH", "name": "净现金甲", "industry": "制造", "list_date": "20150101"}]),
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "income_annual": pd.DataFrame(inc_rows),
    }
    val_snap = {
        "income_annual": pd.DataFrame(inc_rows),
        "balancesheet_annual": pd.DataFrame(bs_rows),
        "cashflow_annual": pd.DataFrame(cf_rows),
        "fina_quality_annual": pd.DataFrame(fq_rows),
    }
    r5_snap = {"fina_indicator_quarterly": pd.DataFrame()}
    db_df = pd.DataFrame([{
        "ts_code": "600100.SH", "trade_date": "20261231", "close": 10.0,
        "pe_ttm": 8.0, "pb": 1.0, "dv_ttm": 4.0, "total_mv": 600000.0,
    }])

    payload = exp_mod.build_experimental_signal_payload(
        signal_date="20261231",
        rebalance_date="20270104",
        db_df=db_df,
        adj_now={"600100.SH": 11.0},
        adj_prev_6m={"600100.SH": 10.0},
        amt_map={"600100.SH": 150000.0},
        daily_tail_df=daily_df,
        csi300_tail_df=csi_df,
        div_snap=div_snap,
        r5_snap=r5_snap,
        val_snap=val_snap,
        source_tag="tushare_live_incremental",
    )
    assert payload["data_as_of"] == "2026-12-31"
    assert payload["v1_e"]["rebalance_quarter"] == "2027Q1"
    assert payload["v1_d"]["rebalance_quarter"] == "2027Q1"
    assert payload["v1_e"]["selected"] == ["600100.SH"]
    assert "sw_b1" in payload
    assert payload["sw_b1"]["role"] == "panic_swing_candidate"
    assert payload["sw_b1"]["safe_pool_size"] == 1
    assert payload["sw_b1"]["panic_candidates"] == []


def test_experimental_signal_sw_b1_emits_panic_candidates_when_breadth_lt_12pct():
    """验证主板宽度 <12% 时，export_experimental_stock_signal 输出 sw_b1.panic_open=True 与安全池深跌候选。"""
    import importlib.util
    from pathlib import Path

    script_p = Path(__file__).resolve().parents[1] / "scripts" / "export_experimental_stock_signal.py"
    spec = importlib.util.spec_from_file_location("exp_sig_sw_test", script_p)
    assert spec and spec.loader
    exp_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exp_mod)

    dates = [d.strftime("%Y%m%d") for d in pd.bdate_range("2026-10-01", periods=35)]
    # 前 25 日稳步 10->12，最后 10 日暴跌至 8.5 -> 跌破 MA20，全池宽度=0% < 12% 且 ret_10d < 0
    closes = list(np.linspace(10.0, 12.0, 25)) + list(np.linspace(11.5, 8.5, 10))
    daily_df = _make_daily_series("600100.SH", dates, closes)
    csi_df = pd.DataFrame({"ts_code": ["000300.SH"] * len(dates), "trade_date": dates, "close": np.full(len(dates), 3600.0)})
    inc_rows = [{"ts_code": "600100.SH", "ann_date": "20260410", "f_ann_date": "20260410", "end_date": "20251231", "n_income_attr_p": 8e8}]
    bs_rows = [{
        "ts_code": "600100.SH", "ann_date": "20260410", "f_ann_date": "20260410", "end_date": "20251231",
        "money_cap": 35e8, "st_borr": 0.0, "lt_borr": 0.0, "non_cur_liab_due_1y": 0.0,
        "bond_payable": 0.0, "total_liab": 5e8, "total_assets": 50e8, "goodwill": 0.0, "total_hldr_eqy_exc_min_int": 45e8,
    }]
    cf_rows = [{"ts_code": "600100.SH", "ann_date": "20260410", "f_ann_date": "20260410", "end_date": "20251231", "n_cashflow_act": 10e8, "c_pay_acq_const_fiolta": 1e8}]
    fq_rows = [{"ts_code": "600100.SH", "ann_date": "20260410", "f_ann_date": "20260410", "end_date": "20251231", "roe": 16.0, "roe_dt": 15.0, "roic": 14.0, "grossprofit_margin": 30.0, "debt_to_assets": 10.0}]
    div_snap = {
        "stock_basic": pd.DataFrame([{"ts_code": "600100.SH", "name": "稳健制造", "industry": "机械", "list_date": "20150101"}]),
        "namechange": pd.DataFrame(columns=["ts_code", "name", "start_date", "end_date"]),
        "income_annual": pd.DataFrame(inc_rows),
        "cashflow_annual": pd.DataFrame(cf_rows),
    }
    val_snap = {
        "income_annual": pd.DataFrame(inc_rows),
        "balancesheet_annual": pd.DataFrame(bs_rows),
        "cashflow_annual": pd.DataFrame(cf_rows),
        "fina_quality_annual": pd.DataFrame(fq_rows),
    }
    db_df = pd.DataFrame([{
        "ts_code": "600100.SH", "trade_date": dates[-1], "close": 8.5,
        "pe_ttm": 8.0, "pb": 1.0, "dv_ttm": 4.5, "total_mv": 600000.0,
    }])
    payload = exp_mod.build_experimental_signal_payload(
        signal_date=dates[-1],
        rebalance_date=dates[-1],
        db_df=db_df,
        adj_now={"600100.SH": 8.5},
        adj_prev_6m={"600100.SH": 10.0},
        amt_map={"600100.SH": 120000.0},
        daily_tail_df=daily_df,
        csi300_tail_df=csi_df,
        div_snap=div_snap,
        r5_snap={"fina_indicator_quarterly": pd.DataFrame()},
        val_snap=val_snap,
        sw_b1_holds=["600100.SH"],
        source_tag="snapshot_offline",
    )
    sw = payload["sw_b1"]
    assert sw["panic_open"] is True
    assert sw["breadth_ma20_pct"] == 0.0
    assert sw["safe_pool_size"] == 1
    assert len(sw["panic_candidates"]) == 1
    assert sw["panic_candidates"][0]["symbol"] == "600100.SH"
    assert sw["panic_candidates"][0]["ret_10d_pct"] < 0
    assert "600100.SH" in sw["ma20_ref"] and sw["ma20_ref"]["600100.SH"]["ma20_raw"] > 8.5


def test_experimental_refresh_live_data_persists_rolling_tail_cache_and_eliminates_refetch(tmp_path):
    """验证滚动尾部缓存落盘后，次轮零重复拉取、跨年首日 2027-01-04 14:25 仅增量拉 1 日且严格锁定 20261231 零前视。"""
    import importlib.util
    from datetime import date
    from pathlib import Path

    script_p = Path(__file__).resolve().parents[1] / "scripts" / "export_experimental_stock_signal.py"
    spec = importlib.util.spec_from_file_location("exp_tail_cache_test", script_p)
    assert spec and spec.loader
    exp_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exp_mod)

    # 构造 90 个交易日（含 2026-12-30、2026-12-31 与 2027-01-04），基表只覆盖到前 87 日
    base_days = [d.strftime("%Y%m%d") for d in pd.bdate_range("2026-08-25", periods=87)]
    all_open_days = [*base_days, "20261230", "20261231", "20270104"]
    daily_df = _make_daily_series("600100.SH", base_days, [10.0] * len(base_days))
    csi_df = pd.DataFrame({
        "ts_code": ["000300.SH"] * len(base_days),
        "trade_date": base_days,
        "close": np.full(len(base_days), 3900.0),
    })

    daily_calls: list[str] = []

    class _FakePro:
        def __init__(self, cutoff_end: str):
            self.cutoff_end = cutoff_end

        def trade_cal(self, **kw):
            return pd.DataFrame({"cal_date": [d for d in all_open_days if d <= self.cutoff_end]})

        def daily(self, **kw):
            if kw.get("offset", 0) > 0:
                return pd.DataFrame()
            td = kw["trade_date"]
            daily_calls.append(td)
            return pd.DataFrame([{
                "ts_code": "600100.SH", "trade_date": td, "open": 10.0, "high": 10.2, "low": 9.9,
                "close": 10.1, "pre_close": 10.0, "pct_chg": 1.0, "vol": 100000.0, "amount": 200000.0,
            }])

        def adj_factor(self, **kw):
            if kw.get("offset", 0) > 0:
                return pd.DataFrame()
            return pd.DataFrame([{"ts_code": "600100.SH", "trade_date": kw["trade_date"], "adj_factor": 1.0}])

        def index_daily(self, **kw):
            return csi_df

        def daily_basic(self, **kw):
            if kw.get("offset", 0) > 0:
                return pd.DataFrame()
            return pd.DataFrame([{
                "ts_code": "600100.SH", "trade_date": kw["trade_date"], "close": 10.1,
                "pe_ttm": 8.0, "pb": 1.0, "dv_ttm": 4.0, "total_mv": 600000.0,
            }])

    cache_p = tmp_path / "experimental_daily_tail_cache.parquet"
    # 第 1 轮（2026-12-31 14:25）：基表缺 20261230，增量拉取 1 日并原子写缓存
    last_td1, exec_td1, *_ = exp_mod._refresh_live_data(
        {}, daily_df, csi_df,
        pro=_FakePro("20261231"),
        today_override=date(2026, 12, 31),
        hhmm_override=1425,
        tail_cache_path=cache_p,
    )
    assert last_td1 == "20261230" and exec_td1 == "20261231"
    assert daily_calls == ["20261230"]
    assert cache_p.exists() and not cache_p.with_suffix(".parquet.tmp").exists()

    # 第 2 轮同日重跑：命中滚动缓存，pro.daily 零重复调用
    daily_calls.clear()
    exp_mod._refresh_live_data(
        {}, daily_df, csi_df,
        pro=_FakePro("20261231"),
        today_override=date(2026, 12, 31),
        hhmm_override=1425,
        tail_cache_path=cache_p,
    )
    assert daily_calls == []

    # 第 3 轮（2027-01-04 14:25 跨年首日）：只拉 1 日 20261231，exec_td=20270104，last_td=20261231
    daily_calls.clear()
    last_td3, exec_td3, *_ = exp_mod._refresh_live_data(
        {}, daily_df, csi_df,
        pro=_FakePro("20270104"),
        today_override=date(2027, 1, 4),
        hhmm_override=1425,
        tail_cache_path=cache_p,
    )
    assert last_td3 == "20261231" and exec_td3 == "20270104"
    assert daily_calls == ["20261231"]
