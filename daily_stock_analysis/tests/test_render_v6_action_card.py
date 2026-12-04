# -*- coding: utf-8 -*-
"""v6.0 跨资产行动卡渲染器与实盘 14:30 编排单测"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"


def _load_mod(name: str):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS_DIR / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_render_invest_card_includes_qdii_and_zhangle_orders():
    mod = _load_mod("render_v6_action_card")
    signal = {
        "data_as_of": "2026-12-03",
        "capital": 13000.0,
        "mode": "INVEST",
        "action_type": "BUY_NEW",
        "ranked_scores": [
            {"symbol": "513100.SH", "name": "纳指ETF国泰", "score": 0.82},
            {"symbol": "518880.SH", "name": "黄金ETF", "score": 0.41},
        ],
        "actionable_orders": [
            {
                "symbol": "513100.SH",
                "name": "纳指ETF国泰",
                "score": 0.82,
                "already_held": False,
                "is_qdii": True,
                "qdii_premium_pct": 1.85,
                "qdii_warning": "下单前核对场内实时溢价率，若溢价 > 5.0% 则跳过不追高",
                "ref_price": 2.174,
                "suggested_shares": 5900,
                "estimated_notional": 12826.6,
                "estimated_fee_huatai": 5.0,
                "zhangle_conditional_orders": {
                    "hard_stop_order": {
                        "type": "价格条件单（下破卖出）",
                        "trigger_price": 2.044,
                        "stop_loss_pct": -5.98,
                        "order_price_mode": "最新价 / 对手价（确保成交）",
                    },
                    "trailing_take_profit_order": {
                        "type": "回落卖出条件单",
                        "activate_price": 2.283,
                        "activate_gain_pct": 5.0,
                        "pullback_pct": 2.0,
                    },
                },
            }
        ],
    }
    assert mod.is_actionable_signal(signal) is True
    md = mod.render_action_card_markdown(signal)
    assert "纳指ETF国泰" in md
    assert "5,900" in md
    assert "溢价 > 5.0%" in md
    assert "+1.85%" in md
    assert "华泰涨乐财富通配套条件单" in md
    assert "2.044" in md


def test_switch_and_hold_unchanged_actionability():
    mod = _load_mod("render_v6_action_card")
    switch_sig = {
        "data_as_of": "2026-12-03",
        "capital": 13000.0,
        "mode": "INVEST",
        "action_type": "SWITCH",
        "sell_symbols": ["518880.SH"],
        "actionable_orders": [
            {
                "symbol": "159985.SZ",
                "name": "豆粕ETF",
                "score": 0.55,
                "already_held": False,
                "ref_price": 2.258,
                "suggested_shares": 5700,
                "estimated_notional": 12870.6,
                "estimated_fee_huatai": 5.0,
            }
        ],
    }
    assert mod.is_actionable_signal(switch_sig) is True
    md = mod.render_action_card_markdown(switch_sig)
    assert "先卖出清仓" in md and "518880.SH" in md

    hold_sig = {
        "data_as_of": "2026-12-03",
        "capital": 13000.0,
        "mode": "INVEST",
        "action_type": "HOLD_UNCHANGED",
        "actionable_orders": [
            {"symbol": "159985.SZ", "name": "豆粕ETF", "score": 0.55, "already_held": True, "ref_price": 2.258}
        ],
    }
    assert mod.is_actionable_signal(hold_sig) is False
    md_hold = mod.render_action_card_markdown(hold_sig)
    assert "继续持有" in md_hold


def test_render_defensive_card():
    mod = _load_mod("render_v6_action_card")
    sig = {
        "data_as_of": "2026-12-03",
        "capital": 13000.0,
        "mode": "DEFENSIVE_CASH_OR_REVERSE_REPO",
        "action_type": "STAY_DEFENSIVE",
        "actionable_orders": [],
        "ranked_scores": [],
    }
    assert mod.is_actionable_signal(sig) is False
    md = mod.render_action_card_markdown(sig)
    assert "空仓防守" in md
    assert "204001" in md


def test_normalize_cn_etf_symbol():
    mod = _load_mod("run_v6_daily_1430")
    assert mod._normalize_cn_etf_symbol("513100") == "513100.SH"
    assert mod._normalize_cn_etf_symbol("159985") == "159985.SZ"
    assert mod._normalize_cn_etf_symbol("159985.SZ") == "159985.SZ"
