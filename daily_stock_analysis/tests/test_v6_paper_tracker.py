# -*- coding: utf-8 -*-
"""v6.0 四赛道前向纸面验证台账单元测试（整手、华泰最低 ¥5、印花税、幂等性、成绩单渲染）"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "v6_paper_tracker.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("v6_paper_tracker_test", _SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_step_paper_ledger_builds_all_4_sleeves_and_is_idempotent(tmp_path):
    mod = _load_mod()
    ledger = mod.init_ledger(initial_capital=13000.0, start_date="2026-12-04")
    b1_sig = {"selected": ["159985.SZ"], "blocked_high_premium": [{"symbol": "513100.SH", "premium_pct": 16.0}]}
    c_sig = {"rebalance_ym": "202612", "selected": ["601088.SH", "600919.SH"]}
    quotes = {
        "159985.SZ": 2.20,
        "512890.SH": 1.245,
        "510300.SH": 4.08,
        "601088.SH": 40.0,
        "600919.SH": 9.0,
    }

    r1 = mod.step_paper_ledger(ledger, b1_sig, c_sig, quotes, trade_date="2026-12-04")
    assert len(ledger["marks"]) == 1
    assert set(r1["nav"].keys()) == {
        "B1_跨资产ETF_VolAdj",
        "C_主板真高股息9M_Top2",
        "BENCH_红利低波512890",
        "BENCH_沪深300_510300",
    }
    # 全部建仓必须遵守 100 股整手且华泰佣金 >= ¥5
    for name, sl in ledger["sleeves"].items():
        assert len(sl["positions"]) >= 1, f"{name} should have built positions"
        for pos in sl["positions"].values():
            assert pos["shares"] % 100 == 0
        assert sl["total_fees"] >= 5.0

    # 同一天重复执行必须幂等（不重复交易、marks 仍为 1 条）
    trades_before = {k: len(v["trades"]) for k, v in ledger["sleeves"].items()}
    mod.step_paper_ledger(ledger, b1_sig, c_sig, quotes, trade_date="2026-12-04")
    assert len(ledger["marks"]) == 1
    assert {k: len(v["trades"]) for k, v in ledger["sleeves"].items()} == trades_before

    # 次日切换 B1 标的触发真实卖出+买入；C 赛道同月不重复换仓
    quotes_day2 = dict(quotes, **{"512480.SH": 0.82, "159985.SZ": 2.30})
    b1_sig_day2 = {"selected": ["512480.SH"]}
    mod.step_paper_ledger(ledger, b1_sig_day2, c_sig, quotes_day2, trade_date="2026-12-07")
    assert len(ledger["marks"]) == 2
    assert "512480.SH" in ledger["sleeves"]["B1_跨资产ETF_VolAdj"]["positions"]
    assert "159985.SZ" not in ledger["sleeves"]["B1_跨资产ETF_VolAdj"]["positions"]
    # C 赛道仍在 202612，不触发额外交易
    assert len(ledger["sleeves"]["C_主板真高股息9M_Top2"]["trades"]) == trades_before["C_主板真高股息9M_Top2"]

    # 验证持久化与成绩单渲染
    p = tmp_path / "v6_paper_ledger.json"
    mod.save_ledger(p, ledger)
    reloaded = mod.load_ledger(p)
    md = mod.render_scorecard_markdown(reloaded)
    assert "B1_跨资产ETF_VolAdj" in md
    assert "C_主板真高股息9M_Top2" in md
    assert "BENCH_红利低波512890" in md


def test_apply_cash_dividend_tiered_china_tax():
    mod = _load_mod()
    sl = {
        "cash": 1000.0,
        "total_fees": 0.0,
        "positions": {"601838.SH": {"shares": 300, "hold_days": 15}},
        "trades": [],
    }
    # 持股 <=30 天按 20% 扣红利税：毛分红 300 * 1.0 = 300，税 60，净入账 240
    rec1 = mod.apply_cash_dividend(sl, "601838.SH", 1.0, "2026-12-20", is_stock=True)
    assert rec1 is not None and rec1["fee"] == 60.0 and rec1["net_cash"] == 240.0
    assert sl["cash"] == 1240.0

    # 持股 180 天按 10% 扣税
    sl["positions"]["601838.SH"]["hold_days"] = 180
    rec2 = mod.apply_cash_dividend(sl, "601838.SH", 1.0, "2027-06-20", is_stock=True)
    assert rec2 is not None and rec2["fee"] == 30.0 and rec2["net_cash"] == 270.0

    # 持股 >365 天免税
    sl["positions"]["601838.SH"]["hold_days"] = 400
    rec3 = mod.apply_cash_dividend(sl, "601838.SH", 1.0, "2028-06-20", is_stock=True)
    assert rec3 is not None and rec3["fee"] == 0.0 and rec3["net_cash"] == 300.0

    # 自然日口径校验：仅 22 个交易日（hold_days=22）但自然日已满 35 天应按 10% 而非 20% 扣税
    sl["positions"]["601838.SH"] = {"shares": 300, "hold_days": 22, "entry_date": "2026-12-01"}
    rec4 = mod.apply_cash_dividend(sl, "601838.SH", 1.0, "2027-01-05", is_stock=True)
    assert rec4 is not None and rec4["fee"] == 30.0 and rec4["net_cash"] == 270.0


def test_monthly_c_rebalance_retries_if_quotes_missing_on_first_day():
    mod = _load_mod()
    ledger = mod.init_ledger(initial_capital=13000.0, start_date="2026-12-04")
    c_sig = {"rebalance_ym": "202612", "selected": ["601838.SH", "601083.SH"]}
    # 首日行情缺失：不得把 last_rebalance_ym 标成 202612 跳过整月
    mod.step_paper_ledger(ledger, None, c_sig, {}, trade_date="2026-12-04")
    assert ledger["sleeves"]["C_主板真高股息9M_Top2"]["last_rebalance_ym"] == ""
    assert not ledger["sleeves"]["C_主板真高股息9M_Top2"]["positions"]

    # 次日行情恢复：自动补完成建仓并记录 last_rebalance_ym
    mod.step_paper_ledger(
        ledger,
        None,
        c_sig,
        {"601838.SH": 20.0, "601083.SH": 13.5, "512890.SH": 1.25, "510300.SH": 4.1},
        trade_date="2026-12-07",
    )
    assert ledger["sleeves"]["C_主板真高股息9M_Top2"]["last_rebalance_ym"] == "202612"
    assert set(ledger["sleeves"]["C_主板真高股息9M_Top2"]["positions"].keys()) == {"601838.SH", "601083.SH"}
