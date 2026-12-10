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


def test_fetch_live_etf_quotes_tencent_parses_iopv_and_premium(monkeypatch):
    mod = _load_mod("run_v6_daily_1430")
    fields = [""] * 85
    fields[0] = "1"
    fields[1] = "纳指ETF"
    fields[2] = "513100"
    fields[3] = "2.142"
    fields[77] = "16.17"
    fields[78] = "1.8439"
    sample_body = ('v_sh513100="' + "~".join(fields) + '";\n').encode("gbk")

    class _FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return sample_body

    monkeypatch.setattr(mod.urllib.request, "urlopen", lambda req, timeout=8.0: _FakeResp())
    quotes = mod.fetch_live_etf_quotes_tencent(("513100.SH",))
    assert "513100.SH" in quotes
    assert quotes["513100.SH"]["price"] == 2.142
    assert quotes["513100.SH"]["iopv"] == 1.8439
    assert quotes["513100.SH"]["premium_pct"] == 16.17


def test_render_card_shows_blocked_high_premium_and_intraday_iopv():
    mod = _load_mod("render_v6_action_card")
    signal = {
        "data_as_of": "2026-12-03",
        "capital": 13000.0,
        "mode": "INVEST",
        "action_type": "BUY_NEW",
        "blocked_high_premium": [
            {"symbol": "513100.SH", "name": "纳指ETF国泰", "premium_pct": 16.17}
        ],
        "qdii_substitutions": [
            {
                "blocked_symbol": "513100.SH",
                "substitute_symbol": "513520.SH",
                "substitute_name": "日经ETF",
                "substitute_premium_pct": 2.63,
            }
        ],
        "ranked_scores": [
            {"symbol": "159985.SZ", "name": "豆粕ETF", "score": 0.62, "premium_pct": 4.88}
        ],
        "actionable_orders": [
            {
                "symbol": "159985.SZ",
                "name": "豆粕ETF",
                "score": 0.62,
                "already_held": False,
                "is_qdii": False,
                "price_source": "intraday_live",
                "live_iopv": 2.11,
                "qdii_premium_pct": 4.88,
                "ref_price": 2.213,
                "suggested_shares": 5800,
                "estimated_notional": 12835.4,
                "estimated_fee_huatai": 5.0,
            }
        ],
    }
    md = mod.render_action_card_markdown(signal)
    assert "已自动拦截高溢价标的" in md
    assert "513100.SH" in md and "+16.17%" in md
    assert "跨境高溢价自动替补" in md and "513520.SH" in md and "+2.63%" in md
    assert "盘中实时价" in md and "IOPV `2.1100`" in md and "+4.88%" in md


def test_is_cn_trading_day_uses_real_calendar_and_2027_cache(tmp_path, monkeypatch):
    import json
    from datetime import date

    mod = _load_mod("run_v6_daily_1430")
    # 2026-10-01 周四（国庆法定节假日）必须判 False，2026-12-07 周一必须判 True
    assert mod._is_cn_trading_day(date(2026, 10, 1)) is False
    assert mod._is_cn_trading_day(date(2026, 12, 7)) is True
    assert mod._is_cn_trading_day(date(2026, 12, 5)) is False

    # 2027-01-01 周五（元旦）与合成节假日 2027-01-05 周二超出本地 XSHG 日历，必须走被 patch 的 _TRADE_CAL_CACHE
    # 同时清空 TUSHARE_TOKEN 模拟干净 CI 环境（无本地缓存也无联网兜底）
    cal_cache = tmp_path / "sse_trade_cal_cache.json"
    cal_cache.write_text(
        json.dumps({"2027": {"20270101": 0, "20270104": 1, "20270105": 0}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(mod, "_TRADE_CAL_CACHE", cal_cache)
    monkeypatch.setattr(mod, "_load_tushare_token_from_env", lambda: "")
    assert mod._is_cn_trading_day(date(2027, 1, 1)) is False
    assert mod._is_cn_trading_day(date(2027, 1, 4)) is True
    assert mod._is_cn_trading_day(date(2027, 1, 5)) is False


def test_postclose_catchup_boundary_and_missing_premium_card_rendering():
    from datetime import datetime

    run_mod = _load_mod("run_v6_daily_1430")
    assert run_mod._is_postclose_catchup(datetime(2026, 12, 10, 14, 25)) is False
    assert run_mod._is_postclose_catchup(datetime(2026, 12, 10, 14, 59)) is False
    assert run_mod._is_postclose_catchup(datetime(2026, 12, 10, 15, 0)) is True
    assert run_mod._is_postclose_catchup(datetime(2026, 12, 10, 20, 19)) is True

    card_mod = _load_mod("render_v6_action_card")
    md = card_mod.render_action_card_markdown({
        "data_as_of": "2026-12-09",
        "capital": 13000.0,
        "mode": "DEFENSIVE_CASH_OR_REVERSE_REPO",
        "action_type": "STAY_DEFENSIVE",
        "blocked_missing_premium": [
            {"symbol": "513100.SH", "name": "纳指ETF国泰", "raw_score": 0.91, "reason": "missing_live_iopv"}
        ],
        "actionable_orders": [],
        "ranked_scores": [],
    })
    assert "缺实时 IOPV 跨境标的（fail-closed）" in md
    assert "513100.SH" in md


def test_run_v6_daily_1430_no_proxy_and_direct_fallback(monkeypatch):
    import os

    run_mod = _load_mod("run_v6_daily_1430")
    monkeypatch.setenv("NO_PROXY", "localhost,127.0.0.1")
    run_mod._ensure_cn_api_no_proxy()
    np_val = os.environ["NO_PROXY"]
    assert "localhost" in np_val
    assert "api.waditu.com" in np_val
    assert "qt.gtimg.cn" in np_val

    class _FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"direct-ok"

    class _FakeOpener:
        def open(self, req, timeout=8.0):
            return _FakeResp()

    monkeypatch.setattr(run_mod.urllib.request, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(OSError("proxy down")))
    monkeypatch.setattr(run_mod.urllib.request, "getproxies", lambda: {"https": "http://127.0.0.1:7897"})
    monkeypatch.setattr(run_mod.urllib.request, "build_opener", lambda *a, **kw: _FakeOpener())
    assert run_mod._urlopen_with_direct_fallback(run_mod.urllib.request.Request("https://qt.gtimg.cn/q=sh510300")) == b"direct-ok"
