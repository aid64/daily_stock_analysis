# -*- coding: utf-8 -*-
"""v6.0 纯个股实验观察轨独立纸面台账与只读摘要单元测试"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "v6_experimental_tracker.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("v6_experimental_tracker_test", _SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_experimental_tracker_value_quarterly_t1_stops_and_anti_lookahead(tmp_path):
    mod = _load_mod()
    ledger = mod.init_experimental_ledger(initial_capital=13000.0, start_date="2026-12-14")
    sig_d1 = {
        "schema_version": "experimental_stock_signal_v1",
        "data_as_of": "2026-12-11",
        "v1_e": {
            "rebalance_quarter": "2026Q4",
            "selected": ["600987.SH", "601019.SH"],
            "selected_details": [
                {"symbol": "600987.SH", "industry": "纺织", "close": 7.5},
                {"symbol": "601019.SH", "industry": "出版业", "close": 11.2},
            ],
        },
        "v1_d": {
            "rebalance_quarter": "2026Q4",
            "selected": ["600742.SH", "002091.SZ"],
            "selected_details": [
                {"symbol": "600742.SH", "industry": "汽车配件", "close": 9.8},
                {"symbol": "002091.SZ", "industry": "商贸代理", "close": 8.4},
            ],
        },
        "t1_a": {
            "regime_open": True,
            "breakout_candidates": [
                {"symbol": "600100.SH", "industry": "机械", "close": 10.0, "atr14_raw": 0.4},
                {"symbol": "600200.SH", "industry": "电子", "close": 12.0, "atr14_raw": 0.5},
            ],
            "atr_ref": {
                "600100.SH": {"prev_close": 10.0, "atr14_raw": 0.4},
                "600200.SH": {"prev_close": 12.0, "atr14_raw": 0.5},
            },
        },
    }
    quotes_d1 = {
        "600987.SH": 7.5, "601019.SH": 11.2,
        "600742.SH": 9.8, "002091.SZ": 8.4,
        "600100.SH": 10.1, "600200.SH": 12.8,
    }
    meta_d1 = {
        "600100.SH": {"pct_chg": 1.0, "suspended": False, "limit_up": False, "limit_down": False},
        # 600200 盘中大涨 +6.67% > 5% 高开/追高红线，T1-A 必须跳过并记入归因
        "600200.SH": {"pct_chg": 6.67, "suspended": False, "limit_up": False, "limit_down": False},
    }

    r1 = mod.step_experimental_ledger(ledger, sig_d1, quotes_d1, "2026-12-14", quote_meta=meta_d1)
    assert r1["same_bar_deferred"] is False
    assert set(ledger["sleeves"]["V1-E_深度净现金_6M动量"]["positions"].keys()) == {"600987.SH", "601019.SH"}
    assert set(ledger["sleeves"]["V1-D_深度净现金_纯左侧"]["positions"].keys()) == {"600742.SH", "002091.SZ"}
    sl_t1 = ledger["sleeves"]["T1-A_20日放量突破_ATR止损"]
    assert list(sl_t1["positions"].keys()) == ["600100.SH"]
    assert sl_t1["attribution_counts"].get("limit_up_or_gap_skipped") == 1

    # Day 2：600100 跌破 -8% 硬止损（10.11 -> 9.1），但当日一字跌停卖不出 → 必须记录 limit_down_blocked 且继续持有
    sig_d2 = dict(sig_d1, data_as_of="2026-12-14", t1_a={"regime_open": False, "breakout_candidates": [], "atr_ref": {"600100.SH": {"prev_close": 10.1, "atr14_raw": 0.4}}})
    quotes_d2 = dict(quotes_d1, **{"600100.SH": 9.09})
    meta_d2 = {"600100.SH": {"pct_chg": -10.0, "suspended": False, "limit_up": False, "limit_down": True}}
    mod.step_experimental_ledger(ledger, sig_d2, quotes_d2, "2026-12-15", quote_meta=meta_d2)
    assert "600100.SH" in sl_t1["positions"]
    assert sl_t1["attribution_counts"].get("limit_down_blocked") == 1

    # Day 3：解封正常开盘卖出，记录 hard_stop 归因；同季度 V1-E 不重复换仓
    sig_d3 = dict(sig_d2, data_as_of="2026-12-15")
    quotes_d3 = dict(quotes_d2, **{"600100.SH": 9.0})
    meta_d3 = {"600100.SH": {"pct_chg": -1.0, "suspended": False, "limit_up": False, "limit_down": False}}
    v1_trades_before = len(ledger["sleeves"]["V1-E_深度净现金_6M动量"]["trades"])
    mod.step_experimental_ledger(ledger, sig_d3, quotes_d3, "2026-12-16", quote_meta=meta_d3)
    assert "600100.SH" not in sl_t1["positions"]
    assert sl_t1["attribution_counts"].get("hard_stop") == 1
    assert len(ledger["sleeves"]["V1-E_深度净现金_6M动量"]["trades"]) == v1_trades_before

    # Day 4：data_as_of == trade_date（盘后补跑同日收盘已入库）→ 必须拦截调仓
    sig_lookahead = dict(sig_d1, data_as_of="2026-12-17")
    r4 = mod.step_experimental_ledger(ledger, sig_lookahead, quotes_d3, "2026-12-17")
    assert r4["same_bar_deferred"] is True
    assert r4["actions"] == {}

    # 验证断网兜底不覆盖既有持仓 last_price
    q_empty: dict[str, float] = {}
    mod._apply_signal_fallback_quotes(q_empty, ledger, sig_d1)
    assert "600987.SH" not in q_empty
    assert "600200.SH" in q_empty

    # 验证 v6_lab_service 只读聚合与渲染（绝不污染核心 forward_gate）
    from src.services.v6_lab_service import load_v6_lab_snapshot, render_v6_lab_text

    exp_led_p = tmp_path / "v6_experimental_ledger.json"
    exp_sig_p = tmp_path / "experimental_stock_latest_signal.json"
    mod.save_experimental_ledger(exp_led_p, ledger)
    exp_sig_p.write_text(json.dumps(sig_d3, ensure_ascii=False), encoding="utf-8")

    snap = load_v6_lab_snapshot(
        paper_ledger_path=tmp_path / "missing_core.json",
        b1_signal_path=tmp_path / "missing_b1.json",
        c_signal_path=tmp_path / "missing_c.json",
        direction_cmp_path=tmp_path / "missing_cmp.json",
        wf_audit_path=tmp_path / "missing_wf.json",
        stress_audit_path=tmp_path / "missing_stress.json",
        risk_spectrum_audit_path=tmp_path / "missing_rs.json",
        event_arbitrage_state_path=tmp_path / "missing_ev.json",
        experimental_ledger_path=exp_led_p,
        experimental_signal_path=exp_sig_p,
        experimental_audit_path=tmp_path / "missing_exp_audit.json",
    )
    assert snap["forward_gate"] is None
    assert snap["experimental_lab"]["isolated_from_core_gate"] is True
    assert snap["experimental_lab"]["trading_days"] == 4
    txt = render_v6_lab_text(snap)
    assert "实验观察轨（纯个股独立对照，不入核心门禁" in txt
    assert "V1-E_深度净现金_6M动量" in txt
    assert "hard_stop=1" in txt


def test_2027_01_04_q1_rollover_rebalances_v1_sleeves_without_lookahead():
    """验证 2027-01-04 跨季首日（data_as_of=2026-12-31）V1-E/V1-D 自动由 2026Q4 换仓至 2027Q1 且零前视。"""
    mod = _load_mod()
    ledger = mod.init_experimental_ledger(initial_capital=13000.0, start_date="2026-12-14")
    sig_q4 = {
        "schema_version": "experimental_stock_signal_v1",
        "data_as_of": "2026-12-11",
        "v1_e": {"rebalance_quarter": "2026Q4", "selected": ["600694.SH", "600861.SH"]},
        "v1_d": {"rebalance_quarter": "2026Q4", "selected": ["600694.SH", "002091.SZ"]},
        "t1_a": {"regime_open": False, "breakout_candidates": [], "atr_ref": {}},
    }
    quotes = {
        "600694.SH": 16.0, "600861.SH": 11.0,
        "002091.SZ": 8.5, "000999.SZ": 10.0, "600321.SH": 9.0,
    }
    mod.step_experimental_ledger(ledger, sig_q4, quotes, "2026-12-14")
    assert ledger["sleeves"]["V1-E_深度净现金_6M动量"]["last_rebalance_quarter"] == "2026Q4"
    assert ledger["sleeves"]["V1-D_深度净现金_纯左侧"]["last_rebalance_quarter"] == "2026Q4"

    sig_q1 = {
        "schema_version": "experimental_stock_signal_v1",
        "data_as_of": "2026-12-31",
        "v1_e": {"rebalance_quarter": "2027Q1", "selected": ["600694.SH", "000999.SZ"]},
        "v1_d": {"rebalance_quarter": "2027Q1", "selected": ["002091.SZ", "600321.SH"]},
        "t1_a": {"regime_open": False, "breakout_candidates": [], "atr_ref": {}},
    }
    r_q1 = mod.step_experimental_ledger(ledger, sig_q1, quotes, "2027-01-04")
    assert r_q1["same_bar_deferred"] is False
    assert ledger["sleeves"]["V1-E_深度净现金_6M动量"]["last_rebalance_quarter"] == "2027Q1"
    assert set(ledger["sleeves"]["V1-E_深度净现金_6M动量"]["positions"].keys()) == {"600694.SH", "000999.SZ"}
    assert ledger["sleeves"]["V1-D_深度净现金_纯左侧"]["last_rebalance_quarter"] == "2027Q1"
    assert set(ledger["sleeves"]["V1-D_深度净现金_纯左侧"]["positions"].keys()) == {"002091.SZ", "600321.SH"}


def test_experimental_tracker_sw_b1_panic_entry_gap_filter_and_breadth_recovery_exit(tmp_path):
    """验证 SW-B1 在常态空仓、极恐慌日(<12%)建仓、拦截高开>4%、宽度修复(>=45%)离场及 /v6验证 温度渲染。"""
    mod = _load_mod()
    ledger = mod.init_experimental_ledger(initial_capital=13000.0, start_date="2026-12-24")
    sl_sw = ledger["sleeves"]["SW-B1_市场宽度极恐慌抄底"]
    assert sl_sw["role"] == "panic_swing_candidate"

    # Day 1：主板宽度 42%（常态），绝不可建仓
    sig_calm = {
        "schema_version": "experimental_stock_signal_v1",
        "data_as_of": "2026-12-23",
        "v1_e": {"rebalance_quarter": "2026Q4", "selected": []},
        "v1_d": {"rebalance_quarter": "2026Q4", "selected": []},
        "t1_a": {"regime_open": False, "breakout_candidates": [], "atr_ref": {}},
        "sw_b1": {
            "breadth_ma20_pct": 42.0,
            "panic_open": False,
            "breadth_recovered": False,
            "safe_pool_size": 180,
            "panic_candidates": [],
            "ma20_ref": {},
        },
    }
    mod.step_experimental_ledger(ledger, sig_calm, {}, "2026-12-24")
    assert sl_sw["positions"] == {} and len(sl_sw["trades"]) == 0

    # Day 2：主板宽度骤降至 9.5%（极恐慌开闸），600501 正常建仓、600502 高开 +4.5% (>4%) 跳过记归因
    sig_panic = dict(
        sig_calm,
        data_as_of="2026-12-24",
        sw_b1={
            "breadth_ma20_pct": 9.5,
            "panic_open": True,
            "breadth_recovered": False,
            "safe_pool_size": 180,
            "panic_candidates": [
                {"symbol": "600501.SH", "name": "稳健A", "industry": "煤炭", "close": 10.0, "ret_10d_pct": -14.0, "ma20_raw": 11.2},
                {"symbol": "600502.SH", "name": "稳健B", "industry": "电力", "close": 12.0, "ret_10d_pct": -12.0, "ma20_raw": 13.0},
            ],
            "ma20_ref": {"600501.SH": {"prev_close": 10.0, "ma20_raw": 11.2}},
        },
    )
    quotes_d2 = {"600501.SH": 10.1, "600502.SH": 12.54}
    meta_d2 = {
        "600501.SH": {"pct_chg": 1.0, "suspended": False, "limit_up": False, "limit_down": False},
        "600502.SH": {"pct_chg": 4.5, "suspended": False, "limit_up": False, "limit_down": False},
    }
    mod.step_experimental_ledger(ledger, sig_panic, quotes_d2, "2026-12-25", quote_meta=meta_d2)
    assert list(sl_sw["positions"].keys()) == ["600501.SH"]
    assert sl_sw["attribution_counts"].get("limit_up_or_gap_skipped") == 1

    # Day 3：主板宽度修复至 48.0% (>=45%) -> 触发 breadth_recovery 卖出止盈
    sig_recov = dict(
        sig_calm,
        data_as_of="2026-12-25",
        sw_b1={
            "breadth_ma20_pct": 48.0,
            "panic_open": False,
            "breadth_recovered": True,
            "safe_pool_size": 180,
            "panic_candidates": [],
            "ma20_ref": {"600501.SH": {"prev_close": 10.8, "ma20_raw": 11.2}},
        },
    )
    mod.step_experimental_ledger(
        ledger, sig_recov, {"600501.SH": 10.9}, "2026-12-28",
        quote_meta={"600501.SH": {"pct_chg": 0.9, "suspended": False, "limit_up": False, "limit_down": False}},
    )
    assert sl_sw["positions"] == {}
    assert sl_sw["attribution_counts"].get("breadth_recovery") == 1

    # 验证 /v6验证 文本摘要输出主板宽度温度与 SW-B1 赛道
    from src.services.v6_lab_service import load_v6_lab_snapshot, render_v6_lab_text

    exp_led_p = tmp_path / "v6_experimental_ledger.json"
    exp_sig_p = tmp_path / "experimental_stock_latest_signal.json"
    mod.save_experimental_ledger(exp_led_p, ledger)
    exp_sig_p.write_text(json.dumps(sig_recov, ensure_ascii=False), encoding="utf-8")
    snap = load_v6_lab_snapshot(
        paper_ledger_path=tmp_path / "missing_core.json",
        b1_signal_path=tmp_path / "missing_b1.json",
        c_signal_path=tmp_path / "missing_c.json",
        direction_cmp_path=tmp_path / "missing_cmp.json",
        wf_audit_path=tmp_path / "missing_wf.json",
        stress_audit_path=tmp_path / "missing_stress.json",
        risk_spectrum_audit_path=tmp_path / "missing_rs.json",
        event_arbitrage_state_path=tmp_path / "missing_ev.json",
        experimental_ledger_path=exp_led_p,
        experimental_signal_path=exp_sig_p,
        experimental_audit_path=tmp_path / "missing_exp_audit.json",
    )
    txt = render_v6_lab_text(snap)
    assert "SW-B1_市场宽度极恐慌抄底" in txt
    assert "breadth_recovery=1" in txt
    assert "主板市场宽度温度" in txt and "48.0%" in txt
