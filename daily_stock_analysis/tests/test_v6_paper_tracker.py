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
    b1_sig = {
        "selected": ["159985.SZ"],
        "blocked_high_premium": [{"symbol": "513100.SH", "premium_pct": 16.0}],
        "r4_aggressive_signal": {"selected": ["159915.SZ"]},
    }
    c_sig = {"rebalance_ym": "202612", "selected": ["601088.SH", "600919.SH"]}
    quotes = {
        "159985.SZ": 2.20,
        "159915.SZ": 2.37,
        "511220.SH": 10.36,
        "518880.SH": 7.43,
        "512890.SH": 1.245,
        "510300.SH": 4.08,
        "601088.SH": 40.0,
        "600919.SH": 9.0,
    }

    r1 = mod.step_paper_ledger(ledger, b1_sig, c_sig, quotes, trade_date="2026-12-04")
    assert len(ledger["marks"]) == 1
    assert set(r1["nav"].keys()) == {
        "R1_保守固收+_债红金",
        "B1_跨资产ETF_VolAdj",
        "C_主板真高股息9M_Top2",
        "E_真13k双仓_B1+C低价",
        "R4_激进进攻ETF(对照)",
        "R5_激进高息单吊_Top1",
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
    assert "R1_保守固收+_债红金" in md
    assert "B1_跨资产ETF_VolAdj" in md
    assert "C_主板真高股息9M_Top2" in md
    assert "R4_激进进攻ETF(对照)" in md
    assert "R5_激进高息单吊_Top1" in md
    assert "BENCH_红利低波512890" in md


def test_r1_all_weather_threshold_rebalance_only_on_drift():
    mod = _load_mod()
    ledger = mod.init_ledger(initial_capital=13000.0, start_date="2026-12-04")
    q_init = {"511220.SH": 10.0, "512890.SH": 1.25, "518880.SH": 7.0, "510300.SH": 4.0}
    mod.step_paper_ledger(ledger, None, None, q_init, trade_date="2026-12-04")
    r1_sl = ledger["sleeves"]["R1_保守固收+_债红金"]
    assert set(r1_sl["positions"].keys()) == {"511220.SH", "512890.SH", "518880.SH"}
    t_init = len(r1_sl["trades"])

    # 次月微小波动（未超 8% 偏离）：不触发再平衡
    q_flat = {"511220.SH": 10.05, "512890.SH": 1.26, "518880.SH": 7.1, "510300.SH": 4.0}
    mod.step_paper_ledger(ledger, None, None, q_flat, trade_date="2027-01-04")
    assert len(r1_sl["trades"]) == t_init

    # 下一月黄金翻倍（显著超 8% 偏离且超 ¥1,000）：触发卖出黄金补买债/红利
    q_surge = {"511220.SH": 10.05, "512890.SH": 1.26, "518880.SH": 14.0, "510300.SH": 4.0}
    mod.step_paper_ledger(ledger, None, None, q_surge, trade_date="2027-02-01")
    assert len(r1_sl["trades"]) > t_init
    assert any(t["side"] == "SELL" and t["symbol"] == "518880.SH" for t in r1_sl["trades"])


def test_limit_threshold_pct_handles_20pct_star_chinext_etfs():
    mod = _load_mod()
    assert mod._limit_threshold_pct("588000.SH", "科创50ETF") == 19.8
    assert mod._limit_threshold_pct("159915.SZ", "创业板ETF") == 19.8
    assert mod._limit_threshold_pct("512480.SH", "半导体ETF") == 9.8
    assert mod._limit_threshold_pct("601838.SH", "成都银行") == 9.8
    assert mod._limit_threshold_pct("600001.SH", "*ST示例") == 4.8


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


def test_etf_cash_dividend_is_tax_free_and_e_sleeve_filters_high_price_stocks():
    mod = _load_mod()
    # 1) ETF 现金分红免红利个税（is_stock=False）
    etf_sl = {
        "cash": 100.0,
        "total_fees": 0.0,
        "positions": {"510300.SH": {"shares": 3100, "hold_days": 5, "entry_date": "2026-12-04"}},
        "trades": [],
    }
    rec = mod.apply_cash_dividend(etf_sl, "510300.SH", 0.05, "2026-12-10", is_stock=False)
    assert rec is not None and rec["fee"] == 0.0 and rec["net_cash"] == 155.0
    assert etf_sl["cash"] == 255.0

    # 2) E_真13k双仓_B1+C低价：自动过滤 >28 元个股并遵守单行业<=1
    c_sig = {
        "rebalance_ym": "202612",
        "selected": ["601088.SH", "601838.SH"],
        "top_candidates": [
            {"symbol": "601088.SH", "close": 40.0, "industry": "煤炭"},  # >28元应跳过
            {"symbol": "601838.SH", "close": 20.89, "industry": "银行"},
            {"symbol": "000001.SZ", "close": 12.22, "industry": "银行"},  # 同行业银行应跳过
            {"symbol": "601083.SH", "close": 13.55, "industry": "水运"},
        ],
    }
    picked = mod.select_low_price_c_targets(c_sig, max_price=28.0, top_k=2)
    assert picked == ["601838.SH", "601083.SH"]

    ledger = mod.init_ledger(initial_capital=13000.0, start_date="2026-12-04")
    quotes = {
        "159985.SZ": 2.20, "512890.SH": 1.245, "510300.SH": 4.08,
        "601088.SH": 40.0, "601838.SH": 20.89, "601083.SH": 13.55,
    }
    mod.step_paper_ledger(ledger, {"selected": ["159985.SZ"]}, c_sig, quotes, trade_date="2026-12-04")
    sl_e = ledger["sleeves"]["E_真13k双仓_B1+C低价"]
    assert "159985.SZ" in sl_e["sub_b1"]["positions"]
    assert set(sl_e["sub_c"]["positions"].keys()) == {"601838.SH", "601083.SH"}
    assert "601088.SH" not in sl_e["sub_c"]["positions"]

    # 3) 除息日与调仓卖出同日发生时，必须先登记税后现金分红再卖出
    cash_before = sl_e["sub_c"]["cash"]
    mod.step_paper_ledger(
        ledger,
        {"selected": ["159985.SZ"]},
        {"rebalance_ym": "202701", "selected": [], "top_candidates": []},
        quotes,
        trade_date="2027-01-04",
        dividends={"601838.SH": 1.0, "510300.SH": 0.05},
    )
    div_recs = [t for t in sl_e["sub_c"]["trades"] if t["side"] == "DIVIDEND"]
    assert len(div_recs) == 1 and div_recs[0]["symbol"] == "601838.SH"
    assert sl_e["sub_c"]["cash"] > cash_before
    # 基准 510300 也收到了免税 ETF 分红
    bench_div = [t for t in ledger["sleeves"]["BENCH_沪深300_510300"]["trades"] if t["side"] == "DIVIDEND"]
    assert len(bench_div) == 1 and bench_div[0]["fee"] == 0.0


def test_v6_lab_exposes_satellite_a_events(tmp_path):
    """v6_lab_service 必须只读聚合卫星 A 硬事件状态并在文本渲染中体现主板权限统计。"""
    import json
    from src.services.v6_lab_service import load_v6_lab_snapshot, render_v6_lab_text

    state_file = tmp_path / "event_arbitrage_state.json"
    state_file.write_text(
        json.dumps(
            {
                "seen": {"600491:a": "20261206", "688496:b": "20261206"},
                "last_scan_at": "2026-12-06 10:30:00",
                "recent_events": [
                    {
                        "fingerprint": "600491:a",
                        "code": "600491",
                        "name": "ST龙元",
                        "title": "关于以3.10元/股要约收购的公告",
                        "notice_date": "20261206",
                        "url": "https://example.com/1",
                        "keyword": "要约收购",
                        "signal_class": "arbitrage",
                        "spread_pct": 8.77,
                        "main_board_eligible": True,
                    },
                    {
                        "fingerprint": "688496:b",
                        "code": "688496",
                        "name": "科创样例",
                        "title": "关于现金选择权的公告",
                        "notice_date": "20261205",
                        "url": "https://example.com/2",
                        "keyword": "现金选择权",
                        "signal_class": "unknown",
                        "spread_pct": None,
                        "main_board_eligible": False,
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    missing = tmp_path / "missing.json"
    snap = load_v6_lab_snapshot(
        paper_ledger_path=missing,
        b1_signal_path=missing,
        c_signal_path=missing,
        direction_cmp_path=missing,
        wf_audit_path=missing,
        stress_audit_path=missing,
        event_arbitrage_state_path=state_file,
    )
    sat = snap["satellite_a_events"]
    assert sat["state_available"] is True
    assert sat["seen_count"] == 2
    assert sat["total_recent"] == 2
    assert sat["main_board_count"] == 1
    assert sat["arbitrage_count"] == 1
    text = render_v6_lab_text(snap)
    assert "卫星 A 硬事件雷达" in text
    assert "主板可参与 1 条" in text
    assert "ST龙元(600491/主板/要约收购 +8.8%)" in text


def test_v6_lab_exposes_marks_series_and_recent_trades(tmp_path):
    """v6_lab_service 必须输出含合成双引擎的逐日收益序列 marks_series 及倒序虚拟成交流水 recent_trades。"""
    import json
    from src.services.v6_lab_service import load_v6_lab_snapshot

    ledger_file = tmp_path / "v6_paper_ledger.json"
    ledger_file.write_text(
        json.dumps(
            {
                "start_date": "2026-12-04",
                "initial_capital": 13000.0,
                "sleeves": {
                    "B1_跨资产ETF_VolAdj": {
                        "cash": 200.0,
                        "positions": {"159985.SZ": {"shares": 5800}},
                        "trades": [{"date": "2026-12-04", "side": "BUY", "symbol": "159985.SZ", "shares": 5800, "price": 2.2, "fee": 5.0}],
                        "total_fees": 5.0,
                        "equity_peak": 13260.0,
                    },
                    "C_主板真高股息9M_Top2": {
                        "cash": 1000.0,
                        "positions": {"601838.SH": {"shares": 300}},
                        "trades": [{"date": "2026-12-07", "side": "DIVIDEND", "symbol": "601838.SH", "shares": 300, "price": 0.5, "fee": 30.0}],
                        "total_fees": 30.0,
                        "equity_peak": 13130.0,
                    },
                },
                "marks": [
                    {"date": "2026-12-04", "nav": {"B1_跨资产ETF_VolAdj": 13000.0, "C_主板真高股息9M_Top2": 13000.0}},
                    {"date": "2026-12-07", "nav": {"B1_跨资产ETF_VolAdj": 13260.0, "C_主板真高股息9M_Top2": 13130.0}},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    missing = tmp_path / "missing.json"
    snap = load_v6_lab_snapshot(
        paper_ledger_path=ledger_file,
        b1_signal_path=missing,
        c_signal_path=missing,
        direction_cmp_path=missing,
        wf_audit_path=missing,
        stress_audit_path=missing,
        event_arbitrage_state_path=missing,
    )
    paper = snap["paper_tracking"]
    series = paper["marks_series"]
    assert len(series) == 2
    assert series[1]["date"] == "2026-12-07"
    assert series[1]["returns_pct"]["B1_跨资产ETF_VolAdj"] == 2.0
    assert series[1]["returns_pct"]["C_主板真高股息9M_Top2"] == 1.0
    assert series[1]["returns_pct"]["D_50_50_双引擎(合成)"] == 1.5
    trades = paper["recent_trades"]
    assert len(trades) == 2
    assert trades[0]["date"] == "2026-12-07" and trades[0]["side"] == "DIVIDEND"
    assert trades[1]["date"] == "2026-12-04" and trades[1]["side"] == "BUY"


def test_v6_forward_gate_states():
    """验证前向晋级与风控熔断门禁的三种确定性裁决：OBSERVING / KILL_ALERT / READY_FOR_REVIEW。"""
    from src.services.v6_lab_service import evaluate_v6_forward_gate, render_v6_lab_text

    # 1) 观察期安全状态
    obs = evaluate_v6_forward_gate({
        "trading_days": 10,
        "sleeves": [
            {"name": "E_真13k双仓_B1+C低价", "return_pct": 1.2, "excess_vs_div_pct": 0.5, "drawdown_pct": -1.5},
            {"name": "B1_跨资产ETF_VolAdj", "return_pct": 1.5, "excess_vs_div_pct": 0.8, "drawdown_pct": -2.1},
        ],
    })
    assert obs["status"] == "OBSERVING"
    assert obs["breached_sleeves"] == []
    assert obs["worst_tracked_drawdown_pct"] == -2.1

    # 2) 回撤触及 -20% 熔断红线
    kill_dd = evaluate_v6_forward_gate({
        "trading_days": 15,
        "sleeves": [
            {"name": "E_真13k双仓_B1+C低价", "return_pct": -12.0, "excess_vs_div_pct": -4.0, "drawdown_pct": -12.5},
            {"name": "B1_跨资产ETF_VolAdj", "return_pct": -21.0, "excess_vs_div_pct": -9.0, "drawdown_pct": -21.0},
        ],
    })
    assert kill_dd["status"] == "KILL_ALERT"
    assert len(kill_dd["breached_sleeves"]) == 1
    assert kill_dd["breached_sleeves"][0]["name"] == "B1_跨资产ETF_VolAdj"

    # 3) 满 60 交易日但跑输基准 > 10pp 触发淘汰红线
    kill_lag = evaluate_v6_forward_gate({
        "trading_days": 65,
        "sleeves": [
            {"name": "E_真13k双仓_B1+C低价", "return_pct": -2.0, "excess_vs_div_pct": -11.5, "drawdown_pct": -8.0},
        ],
    })
    assert kill_lag["status"] == "KILL_ALERT"

    # 4) 满 60 交易日、跑赢基准且回撤安全 -> READY_FOR_REVIEW
    ready = evaluate_v6_forward_gate({
        "trading_days": 60,
        "sleeves": [
            {"name": "E_真13k双仓_B1+C低价", "return_pct": 8.4, "excess_vs_div_pct": 3.2, "drawdown_pct": -4.5},
            {"name": "B1_跨资产ETF_VolAdj", "return_pct": 9.1, "excess_vs_div_pct": 3.9, "drawdown_pct": -6.0},
        ],
    })
    assert ready["status"] == "READY_FOR_REVIEW"
    rendered = render_v6_lab_text({"paper_tracking": {"start_date": "2026-12-04", "latest_date": "2027-03-10", "trading_days": 60, "initial_capital": 13000, "sleeves": []}, "forward_gate": ready})
    assert "晋级门禁 [满观察期 · 可评审晋级]" in rendered


def test_paper_tracker_blocks_limit_up_limit_down_and_suspended():
    """前向纸面撮合必须拦截涨停买入、跌停卖出与停牌标的，防止虚高于实盘成交。"""
    mod = _load_mod()
    ledger = mod.init_ledger(initial_capital=13000.0, start_date="2026-12-04")
    quotes = {"510300.SH": 4.0, "518880.SH": 6.0, "512890.SH": 1.25}

    # 1) 目标 510300 涨停 -> 不可买入
    mod.step_paper_ledger(
        ledger,
        {"selected": ["510300.SH"]},
        None,
        quotes,
        trade_date="2026-12-04",
        quote_meta={"510300.SH": {"limit_up": True, "limit_down": False, "suspended": False}},
    )
    assert "510300.SH" not in ledger["sleeves"]["B1_跨资产ETF_VolAdj"]["positions"]

    # 2) 次日正常买入 510300
    mod.step_paper_ledger(
        ledger,
        {"selected": ["510300.SH"]},
        None,
        quotes,
        trade_date="2026-12-05",
        quote_meta={"510300.SH": {"limit_up": False, "limit_down": False, "suspended": False}},
    )
    assert "510300.SH" in ledger["sleeves"]["B1_跨资产ETF_VolAdj"]["positions"]

    # 3) 第三日信号切换为 518880，但持仓 510300 跌停 -> 不可卖出，保留原持仓；且若 518880 停牌亦不可买入
    mod.step_paper_ledger(
        ledger,
        {"selected": ["518880.SH"]},
        None,
        quotes,
        trade_date="2026-12-08",
        quote_meta={
            "510300.SH": {"limit_up": False, "limit_down": True, "suspended": False},
            "518880.SH": {"limit_up": False, "limit_down": False, "suspended": True},
        },
    )
    assert "510300.SH" in ledger["sleeves"]["B1_跨资产ETF_VolAdj"]["positions"]
    assert "518880.SH" not in ledger["sleeves"]["B1_跨资产ETF_VolAdj"]["positions"]


def test_action_card_and_v6_lab_render_intraday_crash_block():
    """行动卡与 /v6验证 文本必须透出 blocked_intraday_crash 盘中急跌拦截信息。"""
    import importlib.util
    from src.services.v6_lab_service import render_v6_lab_text

    card_p = Path(__file__).resolve().parents[1] / "scripts" / "render_v6_action_card.py"
    spec = importlib.util.spec_from_file_location("render_v6_action_card_test", card_p)
    assert spec and spec.loader
    card_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(card_mod)

    sig = {
        "data_as_of": "2026-12-07",
        "capital": 13000.0,
        "mode": "INVEST",
        "action_type": "BUY_NEW",
        "selected": ["159985.SZ"],
        "blocked_intraday_crash": [
            {"symbol": "512480.SH", "name": "半导体ETF", "intraday_pct": -5.12, "threshold_pct": -4.0}
        ],
        "actionable_orders": [],
    }
    md = card_mod.render_action_card_markdown(sig)
    assert "已自动拦截盘中急跌标的" in md
    assert "512480.SH" in md
    txt = render_v6_lab_text({"b1_signal": sig})
    assert "拦截盘中急跌 1 只" in txt


def test_late_joining_r1_r4_r5_sleeves_build_cleanly_with_r4_price_fallback(tmp_path, monkeypatch):
    """验证已有 2 日 5 赛道旧台账在 Day 3 首次接入 R1/R4/R5 时能无损补齐并消费 r4_aggressive_signal 兜底价。"""
    import json

    mod = _load_mod()
    legacy_ledger = {
        "schema_version": "v6_paper_ledger_v1",
        "start_date": "2026-12-04",
        "initial_capital": 13000.0,
        "sleeves": {
            "B1_跨资产ETF_VolAdj": mod._new_sleeve_state("etf", "B1", 13000.0),
            "C_主板真高股息9M_Top2": {
                **mod._new_sleeve_state("stock", "C", 13000.0),
                "cash": 1000.0,
                "positions": {"601838.SH": {"shares": 300, "avg_cost": 21.3, "last_price": 21.39, "entry_date": "2026-12-04", "hold_days": 1}},
                "last_rebalance_ym": "202612",
            },
            "E_真13k双仓_B1+C低价": mod._new_sleeve_state("hybrid", "E", 13000.0),
            "BENCH_红利低波512890": mod._new_sleeve_state("etf", "div", 13000.0),
            "BENCH_沪深300_510300": mod._new_sleeve_state("etf", "hs300", 13000.0),
        },
        "marks": [
            {"date": "2026-12-04", "nav": {"B1_跨资产ETF_VolAdj": 12982.0, "C_主板真高股息9M_Top2": 12978.0}},
            {"date": "2026-12-07", "nav": {"B1_跨资产ETF_VolAdj": 13132.0, "C_主板真高股息9M_Top2": 13219.0}},
        ],
    }
    ledger_p = tmp_path / "v6_paper_ledger.json"
    b1_p = tmp_path / "b1.json"
    c_p = tmp_path / "c.json"
    ledger_p.write_text(json.dumps(legacy_ledger, ensure_ascii=False), encoding="utf-8")
    b1_p.write_text(
        json.dumps(
            {
                "data_as_of": "2026-12-07",
                "selected": [],
                "actionable_orders": [],
                "r4_aggressive_signal": {
                    "data_as_of": "2026-12-07",
                    "mode": "INVEST",
                    "action_type": "BUY_NEW",
                    "selected": ["588000.SH"],
                    "selected_ref_prices": {"588000.SH": 1.448},
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    c_p.write_text(
        json.dumps(
            {
                "rebalance_ym": "202612",
                "selected": ["601838.SH", "601083.SH"],
                "selected_details": [
                    {"symbol": "601838.SH", "close": 21.39, "industry": "银行"},
                    {"symbol": "601083.SH", "close": 14.44, "industry": "水运"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    # 故意不返回 588000.SH 的腾讯实时价，验证 R4 自动回退到 selected_ref_prices
    monkeypatch.setattr(
        mod,
        "fetch_quote_snapshots_tencent",
        lambda syms, timeout=8.0: {
            "511220.SH": {"price": 10.40, "suspended": False, "limit_up": False, "limit_down": False},
            "512890.SH": {"price": 1.25, "suspended": False, "limit_up": False, "limit_down": False},
            "518880.SH": {"price": 7.43, "suspended": False, "limit_up": False, "limit_down": False},
            "510300.SH": {"price": 4.06, "suspended": False, "limit_up": False, "limit_down": False},
            "601838.SH": {"price": 21.39, "suspended": False, "limit_up": False, "limit_down": False},
            "601083.SH": {"price": 14.44, "suspended": False, "limit_up": False, "limit_down": False},
        },
    )
    monkeypatch.setattr(mod, "fetch_ex_dividends_tushare", lambda syms, d: {})
    rc = mod.main([
        "--ledger", str(ledger_p),
        "--b1-signal", str(b1_p),
        "--c-signal", str(c_p),
        "--trade-date", "2026-12-08",
    ])
    assert rc == 0
    saved = json.loads(ledger_p.read_text(encoding="utf-8"))
    assert len(saved["marks"]) == 3
    assert set(saved["sleeves"]["R1_保守固收+_债红金"]["positions"].keys()) == {"511220.SH", "512890.SH", "518880.SH"}
    assert "588000.SH" in saved["sleeves"]["R4_激进进攻ETF(对照)"]["positions"]
    assert list(saved["sleeves"]["R5_激进高息单吊_Top1"]["positions"].keys()) == ["601838.SH"]
    assert saved["sleeves"]["R5_激进高息单吊_Top1"]["last_rebalance_ym"] == "202612"


def test_r1_drift_status_and_tier_risk_monitors():
    """验证 R1 权重偏离度计算与分档回撤包络监测（R1 -12% / 核心 -20% / R5-E -35% / R4 对照 -40%）。"""
    from src.services.v6_lab_service import (
        evaluate_r1_drift_status,
        evaluate_tier_risk_monitors,
        render_v6_lab_text,
    )

    ledger = {
        "sleeves": {
            "R1_保守固收+_债红金": {
                "cash": 500.0,
                "positions": {
                    "511220.SH": {"shares": 600, "last_price": 10.0},  # 6000
                    "512890.SH": {"shares": 2500, "last_price": 1.2},  # 3000
                    "518880.SH": {"shares": 400, "last_price": 15.0},  # 6000 -> total 15500 -> 38.71% (+13.71% drift!)
                },
            }
        }
    }
    drift = evaluate_r1_drift_status(ledger)
    assert drift is not None
    assert drift["max_drift_symbol"] == "518880.SH"
    assert drift["max_drift_pct"] > 8.0
    assert drift["rebalance_due"] is True

    monitors = evaluate_tier_risk_monitors({
        "sleeves": [
            {"name": "R1_保守固收+_债红金", "drawdown_pct": -9.0},     # 75% of -12% -> WARN
            {"name": "E_真13k双仓_B1+C低价", "drawdown_pct": -4.0},    # 20% of -20% -> OK
            {"name": "R4_激进进攻ETF(对照)", "drawdown_pct": -42.0},   # > -40% -> BREACH (control_only)
            {"name": "R5_激进高息单吊_Top1", "drawdown_pct": -18.0},   # 51.4% of -35% -> OK
        ]
    })
    by_name = {m["name"]: m for m in monitors}
    assert by_name["R1_保守固收+_债红金"]["status"] == "WARN"
    assert by_name["E_真13k双仓_B1+C低价"]["status"] == "OK"
    assert by_name["R4_激进进攻ETF(对照)"]["status"] == "BREACH"
    assert by_name["R4_激进进攻ETF(对照)"]["role"] == "control_only"
    assert by_name["R5_激进高息单吊_Top1"]["status"] == "OK"

    txt = render_v6_lab_text({
        "paper_tracking": {"start_date": "2026-12-04", "latest_date": "2026-12-08", "trading_days": 3, "initial_capital": 13000, "sleeves": []},
        "r1_drift_status": drift,
        "c_signal": {"rebalance_ym": "202612", "selected_details": [{"symbol": "601838.SH", "name": "成都银行", "dv_ttm_pct": 6.75}]},
    })
    assert "R1 固收+ 权重偏离" in txt and "触发再平衡" in txt
    assert "R5-E 激进高息单吊 Top-1" in txt and "成都银行" in txt


def test_render_v6_lab_text_omits_zero_shares_and_dedups_satellite_a_events():
    """合成赛道零份标签不输出 ×0，卫星 A 摘要按 (code, keyword) 去重以展示更多不同标的。"""
    from src.services.v6_lab_service import render_v6_lab_text

    txt = render_v6_lab_text({
        "paper_tracking": {
            "start_date": "2026-12-04",
            "latest_date": "2026-12-09",
            "trading_days": 4,
            "initial_capital": 13000,
            "sleeves": [
                {
                    "name": "D_50_50_双引擎(合成)",
                    "risk_tier": "R2 稳健",
                    "nav": 13177.8,
                    "return_pct": 1.37,
                    "excess_vs_div_pct": 1.91,
                    "positions": {"50%B1+50%C": {"shares": 0}},
                },
            ],
        },
        "satellite_a_events": {
            "state_available": True,
            "total_recent": 4,
            "main_board_count": 4,
            "seen_count": 10,
            "events": [
                {"code": "603213", "name": "镇洋发展", "main_board_eligible": True, "keyword": "吸收合并"},
                {"code": "603213", "name": "镇洋发展", "main_board_eligible": True, "keyword": "吸收合并"},
                {"code": "603213", "name": "镇洋发展", "main_board_eligible": True, "keyword": "现金选择权"},
                {"code": "600001", "name": "样本股", "main_board_eligible": True, "keyword": "要约收购", "spread_pct": 2.4},
            ],
        },
    })
    assert "50%B1+50%C×0" not in txt
    assert "｜ 50%B1+50%C" in txt
    assert txt.count("镇洋发展(603213/主板/吸收合并)") == 1
    assert "样本股(600001/主板/要约收购 +2.4%)" in txt


def test_step_paper_ledger_mark_only_and_same_bar_lookahead_guard():
    """盘后补跑 --mark-only 或信号 data_as_of >= trade_date 时，严禁执行同日收盘前视调仓。"""
    mod = _load_mod()
    ledger = mod.init_ledger(initial_capital=13000.0, start_date="2026-12-08")
    quotes_d1 = {
        "159985.SZ": 2.20,
        "512480.SH": 1.60,
        "159915.SZ": 2.37,
        "511220.SH": 10.36,
        "518880.SH": 7.43,
        "512890.SH": 1.245,
        "510300.SH": 4.08,
        "601088.SH": 40.0,
        "600919.SH": 9.0,
    }
    b1_d1 = {
        "data_as_of": "2026-12-07",
        "selected": ["159985.SZ"],
        "r4_aggressive_signal": {"data_as_of": "2026-12-07", "selected": ["159915.SZ"]},
    }
    c_sig = {"rebalance_ym": "202612", "selected": ["601088.SH", "600919.SH"]}
    mod.step_paper_ledger(ledger, b1_d1, c_sig, quotes_d1, trade_date="2026-12-08")
    assert "159985.SZ" in ledger["sleeves"]["B1_跨资产ETF_VolAdj"]["positions"]
    assert "159915.SZ" in ledger["sleeves"]["R4_激进进攻ETF(对照)"]["positions"]

    # 场景 A：data_as_of == trade_date（盘后当日收盘已入库）→ 必须拦截 B1 / E.sub_b1 / R4 同日换仓
    b1_lookahead = {
        "data_as_of": "2026-12-09",
        "selected": ["512480.SH"],
        "r4_aggressive_signal": {"data_as_of": "2026-12-09", "selected": ["512480.SH"]},
    }
    quotes_d2 = dict(quotes_d1, **{"159985.SZ": 2.25, "512480.SH": 1.70})
    r_d2 = mod.step_paper_ledger(ledger, b1_lookahead, c_sig, quotes_d2, trade_date="2026-12-09")
    assert r_d2["same_bar_deferred"] is True
    assert "159985.SZ" in ledger["sleeves"]["B1_跨资产ETF_VolAdj"]["positions"]
    assert "512480.SH" not in ledger["sleeves"]["B1_跨资产ETF_VolAdj"]["positions"]
    assert "159985.SZ" in ledger["sleeves"]["E_真13k双仓_B1+C低价"]["sub_b1"]["positions"]
    assert "159915.SZ" in ledger["sleeves"]["R4_激进进攻ETF(对照)"]["positions"]
    assert ledger["marks"][-1].get("same_bar_deferred") is True

    # 场景 B：显式 mark_only=True → 所有赛道仅估值记账、零新交易（即使信号为前一日 data_as_of）
    b1_d3 = {
        "data_as_of": "2026-12-09",
        "selected": ["512480.SH"],
        "r4_aggressive_signal": {"data_as_of": "2026-12-09", "selected": ["512480.SH"]},
    }
    trades_before = {k: len(v["trades"]) for k, v in ledger["sleeves"].items()}
    r_d3 = mod.step_paper_ledger(
        ledger, b1_d3, c_sig, quotes_d2, trade_date="2026-12-10", mark_only=True
    )
    assert r_d3["mark_only"] is True
    assert r_d3["actions"] == {}
    assert {k: len(v["trades"]) for k, v in ledger["sleeves"].items()} == trades_before
    assert ledger["marks"][-1].get("mark_only") is True


def test_apply_signal_fallback_quotes_protects_held_last_price_and_direct_proxy_fallback(monkeypatch):
    """断网兜底不得用月初旧信号价倒灌覆盖已有持仓 last_price；本地代理拒连时自动直连重试。"""
    mod = _load_mod()
    ledger = mod.init_ledger(initial_capital=13000.0, start_date="2026-12-04")
    ledger["sleeves"]["C_主板真高股息9M_Top2"]["positions"]["601838.SH"] = {
        "shares": 300,
        "avg_cost": 20.5,
        "last_price": 21.6,
        "entry_date": "2026-12-04",
        "hold_days": 4,
    }
    ledger["sleeves"]["E_真13k双仓_B1+C低价"]["sub_c"]["positions"]["601083.SH"] = {
        "shares": 300,
        "avg_cost": 13.5,
        "last_price": 14.8,
        "entry_date": "2026-12-04",
        "hold_days": 4,
    }
    c_sig = {
        "selected_details": [
            {"symbol": "601838.SH", "close": 20.1},  # 月初旧价，不得覆盖已有持仓 last_price=21.6
            {"symbol": "601083.SH", "close": 13.2},  # hybrid 子仓已持有，不得覆盖 last_price=14.8
            {"symbol": "600919.SH", "close": 9.3},   # 尚未持有的新标的，允许兜底
        ]
    }
    quotes: dict[str, float] = {}
    mod._apply_signal_fallback_quotes(quotes, ledger, b1_sig=None, c_sig=c_sig)
    assert "601838.SH" not in quotes
    assert "601083.SH" not in quotes
    assert quotes["600919.SH"] == 9.3

    # 验证本地代理拒连时 _urlopen_with_direct_fallback 自动用 ProxyHandler({}) 直连成功
    class _FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"ok-direct"

    class _FakeOpener:
        def open(self, req, timeout=8.0):
            return _FakeResp()

    monkeypatch.setattr(mod.urllib.request, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(OSError("10061 refused")))
    monkeypatch.setattr(mod.urllib.request, "getproxies", lambda: {"https": "http://127.0.0.1:7897"})
    monkeypatch.setattr(mod.urllib.request, "build_opener", lambda *a, **kw: _FakeOpener())
    req = mod.urllib.request.Request("https://qt.gtimg.cn/q=sh512890")
    assert mod._urlopen_with_direct_fallback(req, timeout=3.0) == b"ok-direct"


def test_v6_lab_aligns_late_sleeve_excess_and_exposes_clean_window(tmp_path):
    """晚建仓赛道（如 12-08 建仓的 R1）超额必须按同日红利净值对齐，且只读输出护栏后同起跑线净窗口。"""
    import json
    from src.services.v6_lab_service import load_v6_lab_snapshot, render_v6_lab_text

    ledger_path = tmp_path / "v6_paper_ledger.json"
    ledger_path.write_text(
        json.dumps(
            {
                "initial_capital": 13000.0,
                "start_date": "2026-12-04",
                "sleeves": {
                    "B1_跨资产ETF_VolAdj": {"cash": 100.0, "equity_peak": 13100.0, "total_fees": 10.0, "positions": {}, "trades": []},
                    "C_主板真高股息9M_Top2": {"cash": 100.0, "equity_peak": 13300.0, "total_fees": 10.0, "positions": {}, "trades": []},
                    "E_真13k双仓_B1+C低价": {"cash": 100.0, "equity_peak": 13200.0, "total_fees": 15.0, "positions": {}, "trades": []},
                    "R1_保守固收+_债红金": {"cash": 100.0, "equity_peak": 13000.0, "total_fees": 15.0, "positions": {}, "trades": []},
                    "BENCH_红利低波512890": {"cash": 0.0, "equity_peak": 13260.0, "total_fees": 5.0, "positions": {}, "trades": []},
                },
                "marks": [
                    {
                        "date": "2026-12-04",
                        "nav": {
                            "B1_跨资产ETF_VolAdj": 13000.0,
                            "C_主板真高股息9M_Top2": 13000.0,
                            "E_真13k双仓_B1+C低价": 13000.0,
                            "BENCH_红利低波512890": 13000.0,
                        },
                    },
                    {
                        "date": "2026-12-08",
                        "nav": {
                            "B1_跨资产ETF_VolAdj": 13130.0,
                            "C_主板真高股息9M_Top2": 13260.0,
                            "E_真13k双仓_B1+C低价": 13195.0,
                            "R1_保守固收+_债红金": 13000.0,
                            "BENCH_红利低波512890": 13260.0,  # 12-04→12-08 已涨 +2.00%
                        },
                    },
                    {
                        "date": "2026-12-09",
                        "nav": {
                            "B1_跨资产ETF_VolAdj": 12900.0,
                            "C_主板真高股息9M_Top2": 13200.0,
                            "E_真13k双仓_B1+C低价": 13050.0,
                            "R1_保守固收+_债红金": 12950.0,
                            "BENCH_红利低波512890": 13000.0,
                        },
                    },
                    {
                        "date": "2026-12-10",
                        "same_bar_deferred": True,
                        "nav": {
                            "B1_跨资产ETF_VolAdj": 12800.0,
                            "C_主板真高股息9M_Top2": 13100.0,
                            "E_真13k双仓_B1+C低价": 12950.0,
                            "R1_保守固收+_债红金": 12900.0,
                            "BENCH_红利低波512890": 13000.0,
                        },
                    },
                    {
                        "date": "2026-12-18",
                        "nav": {
                            "B1_跨资产ETF_VolAdj": 13056.0,   # 较 12-10 +2.00%
                            "C_主板真高股息9M_Top2": 13231.0,  # 较 12-10 +1.00%
                            "E_真13k双仓_B1+C低价": 13079.5,   # 较 12-10 +1.00%
                            "R1_保守固收+_债红金": 13000.0,    # 累计 0.00%（自 12-08 起）
                            "BENCH_红利低波512890": 12994.8,   # 较 12-08 (13260) 跌 -2.00%，较 12-04 约 -0.04%
                        },
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    missing = tmp_path / "none.json"
    snap = load_v6_lab_snapshot(
        paper_ledger_path=ledger_path,
        b1_signal_path=missing,
        c_signal_path=missing,
        direction_cmp_path=missing,
        wf_audit_path=missing,
        stress_audit_path=missing,
        risk_spectrum_audit_path=missing,
        event_arbitrage_state_path=missing,
        experimental_ledger_path=missing,
        experimental_signal_path=missing,
        experimental_audit_path=missing,
    )
    paper = snap["paper_tracking"]
    assert paper["legacy_postclose_fill_dates"] == ["2026-12-04", "2026-12-09"]
    by_name = {s["name"]: s for s in paper["sleeves"]}
    # R1 在 12-08 才建账：累计 0.00%，同期 512890 从 13260 跌至 12994.8（-2.00%），故超额应为 +2.00% 而非 +0.04%
    assert by_name["R1_保守固收+_债红金"]["since_date"] == "2026-12-08"
    assert by_name["R1_保守固收+_债红金"]["excess_vs_div_pct"] == 2.0

    cw = paper["clean_window"]
    assert cw["base_date"] == "2026-12-10"
    assert cw["latest_date"] == "2026-12-18"
    assert cw["returns_pct"]["B1_跨资产ETF_VolAdj"] == 2.0
    assert cw["returns_pct"]["C_主板真高股息9M_Top2"] == 1.0
    txt = render_v6_lab_text(snap)
    assert "同起跑线零前视窗口（2026-12-10 → 2026-12-18" in txt


def test_2027_01_04_cross_year_rollover_rebalances_monthly_sleeves_and_dividend_tax():
    """验证 2026-12-31 → 2027-01-04 跨年首个交易日：月频赛道换仓至 202701 且跨年满 31 自然日红利税准确按 10% 扣缴。"""
    mod = _load_mod()
    ledger = mod.init_ledger(initial_capital=13000.0, start_date="2026-12-04")
    quotes_dec = {
        "159985.SZ": 2.20,
        "518880.SH": 7.50,
        "511220.SH": 10.40,
        "512890.SH": 1.25,
        "510300.SH": 4.10,
        "588000.SH": 1.45,
        "601838.SH": 20.0,
        "601083.SH": 14.0,
        "000888.SZ": 12.0,
    }
    b1_dec = {
        "data_as_of": "2026-12-03",
        "selected": ["159985.SZ"],
        "r4_aggressive_signal": {"data_as_of": "2026-12-03", "selected": ["588000.SH"]},
    }
    c_dec = {
        "rebalance_ym": "202612",
        "selected": ["601838.SH", "601083.SH"],
        "selected_details": [
            {"symbol": "601838.SH", "close": 20.0, "industry": "银行"},
            {"symbol": "601083.SH", "close": 14.0, "industry": "水运"},
        ],
    }
    mod.step_paper_ledger(ledger, b1_dec, c_dec, quotes_dec, trade_date="2026-12-04")
    assert ledger["sleeves"]["C_主板真高股息9M_Top2"]["last_rebalance_ym"] == "202612"
    shares_601838 = ledger["sleeves"]["C_主板真高股息9M_Top2"]["positions"]["601838.SH"]["shares"]
    assert shares_601838 > 0

    # 2027-01-04（跨年首日，距离 2026-12-04 恰好 31 自然日 -> 红利税 10%）：
    # B1 信号 data_as_of="2026-12-31"（非同日），C 信号切至 202701 新标的 000888.SZ
    b1_jan = {
        "data_as_of": "2026-12-31",
        "selected": ["159985.SZ"],
        "r4_aggressive_signal": {"data_as_of": "2026-12-31", "selected": ["588000.SH"]},
    }
    c_jan = {
        "rebalance_ym": "202701",
        "selected": ["601838.SH", "000888.SZ"],
        "selected_details": [
            {"symbol": "601838.SH", "close": 20.5, "industry": "银行"},
            {"symbol": "000888.SZ", "close": 12.0, "industry": "公用事业"},
        ],
    }
    res = mod.step_paper_ledger(
        ledger,
        b1_jan,
        c_jan,
        quotes_dec,
        trade_date="2027-01-04",
        dividends={"601838.SH": 1.0},
    )
    assert res["same_bar_deferred"] is False
    sl_c = ledger["sleeves"]["C_主板真高股息9M_Top2"]
    sl_e = ledger["sleeves"]["E_真13k双仓_B1+C低价"]
    sl_r5 = ledger["sleeves"]["R5_激进高息单吊_Top1"]
    assert sl_c["last_rebalance_ym"] == "202701"
    assert set(sl_c["positions"].keys()) == {"601838.SH", "000888.SZ"}
    assert sl_e["sub_c"]["last_rebalance_ym"] == "202701"
    assert set(sl_e["sub_c"]["positions"].keys()) == {"601838.SH", "000888.SZ"}
    assert sl_r5["last_rebalance_ym"] == "202701"
    div_recs = [t for t in sl_c["trades"] if t.get("side") == "DIVIDEND"]
    assert len(div_recs) == 1
    # 持股 31 自然日（2026-12-04 -> 2027-01-04）适用 10% 红利个税
    assert div_recs[0]["fee"] == round(shares_601838 * 1.0 * 0.10, 2)
    assert div_recs[0]["net_cash"] == round(shares_601838 * 1.0 * 0.90, 2)
