# -*- coding: utf-8 -*-
"""v6.0 双引擎对抗式证伪与压力审计（Adversarial Stress & Falsification Audit）

目标：像机构风控官一样主动试图“打穿” B1（跨资产 Score/Vol ETF）与 C3（主板真高股息+9M 单行业≤1），
输出结构化 JSON 供 v6_lab_service / Web 实验室直接展示，避免只看乐观主表。

覆盖 4 类 14 项残酷压测：
1. B1 跨资产引擎证伪：T+1 收盘延迟成交、3 倍滑点（往返 0.6%）、剔除纳指 513100（模拟永久溢价封禁）、
   剔除黄金 518880、同时剔除纳指+黄金；
2. C3 主板高股息证伪：Leave-Top-3-Out、Leave-Top-5-Out（永久封禁最赚钱的前 3/5 只个股）、
   3 倍滑点（往返 0.6%）、关闭动量对照（dv_only）；
3. 上下半场子区间拆解（2019–2022 vs 2023–2026）：检验是否仅靠单一历史窗口；
4. 资金规模扩展压测（¥13,000 / ¥50,000 / ¥200,000）：量化华泰不免五最低 ¥5 佣金对小资金的真实拖累。
"""
from __future__ import annotations

import json
import math
import pickle
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd

_QR_ROOT = Path(__file__).resolve().parents[1]
if str(_QR_ROOT) not in sys.path:
    sys.path.insert(0, str(_QR_ROOT))

from quant_research.backtest.cross_asset_etf import (  # noqa: E402
    DEFAULT_CROSS_ASSET_POOL,
    CrossAssetConfig,
    run_cross_asset_backtest,
)
from quant_research.backtest.high_dividend_momentum import (  # noqa: E402
    HighDivConfig,
    run_high_dividend_backtest,
)

ETF_SNAP = _QR_ROOT / "output" / "feeds_snapshot_v6.pkl"
DIV_SNAP = _QR_ROOT / "output" / "dividend_pit_snapshot.pkl"
OUT_JSON = _QR_ROOT / "output" / "v6_stress_audit.json"


def _stats(nav: pd.Series) -> Dict[str, float]:
    s = nav.dropna()
    if len(s) < 2:
        return {"cagr_pct": 0.0, "mdd_pct": 0.0, "sharpe": 0.0, "calmar": 0.0}
    days = max((s.index[-1] - s.index[0]).days, 1)
    years = days / 365.25
    cagr = (float(s.iloc[-1] / s.iloc[0]) ** (1.0 / max(years, 0.25)) - 1.0) * 100.0
    mdd = float((s / s.cummax() - 1.0).min()) * 100.0
    rets = s.pct_change().dropna()
    sh = float(rets.mean() / rets.std() * math.sqrt(12.0)) if rets.std() > 0 else 0.0
    cal = float(cagr / abs(mdd)) if mdd < 0 else 0.0
    return {
        "cagr_pct": round(cagr, 2),
        "mdd_pct": round(mdd, 2),
        "sharpe": round(sh, 2),
        "calmar": round(cal, 2),
    }


def _top_profit_symbols(trade_log: List[Dict[str, Any]], k: int) -> List[Tuple[str, float]]:
    """根据成交日志估算每只股票的已实现净盈亏，返回贡献最大的前 k 只代码。"""
    cashflow: Dict[str, float] = defaultdict(float)
    buy_cost: Dict[str, float] = defaultdict(float)
    sold_syms: set[str] = set()
    for t in trade_log:
        sym = str(t["symbol"])
        notional = float(t["shares"]) * float(t["price"])
        fee = float(t.get("comm", 0.0)) + float(t.get("stamp", 0.0))
        if t["side"] == "BUY":
            cashflow[sym] -= notional + fee
            buy_cost[sym] += notional + fee
        elif t["side"] == "SELL":
            cashflow[sym] += notional - fee
            sold_syms.add(sym)
    scored = [(s, round(cashflow[s], 2)) for s in sold_syms if buy_cost[s] > 0]
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:k]


def _blend_monthly(a: pd.Series, b: pd.Series, capital: float = 13000.0) -> pd.Series:
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1, sort=True).dropna()
    ra = df["a"].pct_change().fillna(0.0)
    rb = df["b"].pct_change().fillna(0.0)
    return capital * (1.0 + 0.5 * ra + 0.5 * rb).cumprod()


def main() -> int:
    with open(ETF_SNAP, "rb") as f:
        etf_feeds: Dict[str, pd.DataFrame] = pickle.load(f)
    with open(DIV_SNAP, "rb") as f:
        div_snap: Dict[str, Any] = pickle.load(f)

    # 基准 512890
    div_df = etf_feeds["512890.SH"].copy()
    div_df["date"] = pd.to_datetime(div_df["date"])
    div_df = div_df[div_df["date"] >= "2019-01-01"].set_index("date").sort_index()
    nav_bench = 13000.0 * (div_df["close"].astype(float) / float(div_df["close"].iloc[0])).resample("ME").last().dropna()

    # 1. B1 对抗压测
    b1_base_cfg = CrossAssetConfig(
        symbols=DEFAULT_CROSS_ASSET_POOL, lookback=25, top_k=1, min_hold_days=5,
        buffer_abs=0.10, buffer_ratio=0.20, slippage_bps=10.0, initial_capital=13000.0, vol_adjust=True,
    )
    b1_cases = [
        ("baseline_open_0.2pct", b1_base_cfg, "open"),
        ("exec_t1_close_delay", b1_base_cfg, "close"),
        ("slippage_3x_0.6pct", CrossAssetConfig(**{**b1_base_cfg.__dict__, "slippage_bps": 30.0}), "open"),
        ("no_nasdaq_513100", CrossAssetConfig(**{**b1_base_cfg.__dict__, "symbols": tuple(s for s in DEFAULT_CROSS_ASSET_POOL if s != "513100.SH")}), "open"),
        ("sub_513520_no_513100", CrossAssetConfig(**{**b1_base_cfg.__dict__, "symbols": tuple(s for s in DEFAULT_CROSS_ASSET_POOL if s != "513100.SH") + ("513520.SH",)}), "open"),
        ("no_gold_518880", CrossAssetConfig(**{**b1_base_cfg.__dict__, "symbols": tuple(s for s in DEFAULT_CROSS_ASSET_POOL if s != "518880.SH")}), "open"),
        ("no_nasdaq_and_gold", CrossAssetConfig(**{**b1_base_cfg.__dict__, "symbols": tuple(s for s in DEFAULT_CROSS_ASSET_POOL if s not in ("513100.SH", "518880.SH"))}), "open"),
    ]
    b1_stress: Dict[str, Any] = {}
    nav_b1_base = pd.Series(dtype=float)
    for label, cfg, col in b1_cases:
        res = run_cross_asset_backtest(etf_feeds, cfg, start_date="2019-01-01", exec_price_col=col)
        m_nav = res.nav_series.resample("ME").last().dropna()
        if label == "baseline_open_0.2pct":
            nav_b1_base = m_nav
        b1_stress[label] = {
            **_stats(m_nav),
            "trades": res.total_trades,
            "fees_yuan": round(res.total_commission, 1),
        }

    # 2. C3 对抗压测（含 Leave-Top-3 / Leave-Top-5 真实贡献剔除）
    c3_base_cfg = HighDivConfig(
        top_k=2, initial_capital=13000.0, require_true_cash_div=True,
        momentum_months=9, require_pos_momentum=True, rank_mode="dv_plus_mom",
        min_daily_amount_wan=5000.0, rebalance_buffer_rank=2, max_stock_price=45.0,
        max_per_industry=1, slippage_bps=10.0, dividend_tax_enabled=True,
    )
    res_c3_base = run_high_dividend_backtest(div_snap, c3_base_cfg, start_ym="201901")
    nav_c3_base = res_c3_base.equity_curve.resample("ME").last().dropna()
    top5 = _top_profit_symbols(res_c3_base.trade_log, 5)
    top3_syms = tuple(s for s, _ in top5[:3])
    top5_syms = tuple(s for s, _ in top5[:5])

    c3_cases = [
        ("baseline_9m_indcap1", c3_base_cfg, res_c3_base),
        ("leave_top3_out", HighDivConfig(**{**c3_base_cfg.__dict__, "exclude_symbols": top3_syms}), None),
        ("leave_top5_out", HighDivConfig(**{**c3_base_cfg.__dict__, "exclude_symbols": top5_syms}), None),
        ("slippage_3x_0.6pct", HighDivConfig(**{**c3_base_cfg.__dict__, "slippage_bps": 30.0}), None),
        ("ablation_dv_only_no_mom", HighDivConfig(**{**c3_base_cfg.__dict__, "momentum_months": 0, "require_pos_momentum": False, "rank_mode": "dv_only"}), None),
    ]
    c3_stress: Dict[str, Any] = {}
    for label, cfg, pre in c3_cases:
        res = pre if pre is not None else run_high_dividend_backtest(div_snap, cfg, start_ym="201901")
        m_nav = res.equity_curve.resample("ME").last().dropna()
        entry: Dict[str, Any] = {
            **_stats(m_nav),
            "trades": res.total_trades,
            "fees_and_tax_yuan": round(res.total_commission + res.total_stamp_duty + res.total_div_tax, 1),
        }
        if label == "leave_top3_out":
            entry["excluded"] = list(top3_syms)
        elif label == "leave_top5_out":
            entry["excluded"] = list(top5_syms)
        c3_stress[label] = entry

    # 3. 上下半场子区间拆解（2019–2022 vs 2023–2026）
    nav_d_base = _blend_monthly(nav_b1_base, nav_c3_base, 13000.0)
    subperiods: Dict[str, Dict[str, Any]] = {}
    for name, s in [
        ("BENCH_512890", nav_bench),
        ("B1_ScoreVol", nav_b1_base),
        ("C3_HighDiv9M", nav_c3_base),
        ("D_50_50_Blend", nav_d_base),
    ]:
        p1 = s[s.index <= "2022-12-31"]
        p2 = s[s.index >= "2022-12-31"]
        subperiods[name] = {
            "2019_2022": _stats(p1),
            "2023_2026": _stats(p2),
        }

    # 4. 资金规模扩展压测（¥13k / ¥50k / ¥200k）
    scaling: Dict[str, Dict[str, Any]] = {}
    for cap in (13000.0, 50000.0, 200000.0):
        rb = run_cross_asset_backtest(etf_feeds, CrossAssetConfig(**{**b1_base_cfg.__dict__, "initial_capital": cap}), start_date="2019-01-01")
        rc = run_high_dividend_backtest(div_snap, HighDivConfig(**{**c3_base_cfg.__dict__, "initial_capital": cap}), start_ym="201901")
        nb = rb.nav_series.resample("ME").last().dropna()
        nc = rc.equity_curve.resample("ME").last().dropna()
        nd = _blend_monthly(nb, nc, cap)
        scaling[f"cap_{int(cap)}"] = {
            "B1": {**_stats(nb), "fee_drag_pct_of_cap": round(rb.total_commission / cap * 100.0, 2)},
            "C3": {**_stats(nc), "fee_drag_pct_of_cap": round((rc.total_commission + rc.total_stamp_duty) / cap * 100.0, 2)},
            "D_50_50": _stats(nd),
        }

    # 5. 真实 ¥13,000 单账户整手+不免五分仓实测（两子仓各自独立复利相加，无假想免佣再平衡）
    rb_65 = run_cross_asset_backtest(
        etf_feeds, CrossAssetConfig(**{**b1_base_cfg.__dict__, "initial_capital": 6500.0}), start_date="2019-01-01"
    )
    nb_65 = rb_65.nav_series.resample("ME").last().dropna()
    rc_65_t1 = run_high_dividend_backtest(
        div_snap, HighDivConfig(**{**c3_base_cfg.__dict__, "initial_capital": 6500.0, "top_k": 1}), start_ym="201901"
    )
    rc_65_t2_28 = run_high_dividend_backtest(
        div_snap,
        HighDivConfig(**{**c3_base_cfg.__dict__, "initial_capital": 6500.0, "top_k": 2, "max_stock_price": 28.0}),
        start_ym="201901",
    )
    def _sum_sleeves(a: pd.Series, b: pd.Series) -> pd.Series:
        df = pd.concat([a.rename("a"), b.rename("b")], axis=1, sort=True).dropna()
        return df["a"] + df["b"]

    true_13k_split = {
        "single_13k_b1": _stats(nav_b1_base),
        "single_13k_c3_top2": _stats(nav_c3_base),
        "split_13k_6500b1_6500c_top1": _stats(_sum_sleeves(nb_65, rc_65_t1.equity_curve.resample("ME").last().dropna())),
        "split_13k_6500b1_6500c_top2_px28": _stats(_sum_sleeves(nb_65, rc_65_t2_28.equity_curve.resample("ME").last().dropna())),
        "scaled_26k_13kb1_13kc_top2": _stats(_sum_sleeves(nav_b1_base, nav_c3_base)),
    }

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "bench_512890_full": _stats(nav_bench),
        "b1_stress_tests": b1_stress,
        "c3_stress_tests": c3_stress,
        "c3_top5_contributors": [{"symbol": s, "net_pnl_yuan": p} for s, p in top5],
        "subperiod_stability": subperiods,
        "capital_scaling": scaling,
        "true_13k_single_account_split": true_13k_split,
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== 1. B1 跨资产 ETF 对抗压测（基准 512890 CAGR=%+.2f%%） ===" % report["bench_512890_full"]["cagr_pct"])
    for k, v in b1_stress.items():
        print(f"  {k:<24s} | CAGR={v['cagr_pct']:+6.2f}% | MDD={v['mdd_pct']:+6.2f}% | Sh={v['sharpe']:+5.2f} | Cal={v['calmar']:+5.2f}")

    print("\n=== 2. C3 主板真高股息+9M (单行业<=1) 对抗压测 ===")
    print("  Top-5 盈利贡献股:", top5)
    for k, v in c3_stress.items():
        print(f"  {k:<24s} | CAGR={v['cagr_pct']:+6.2f}% | MDD={v['mdd_pct']:+6.2f}% | Sh={v['sharpe']:+5.2f} | Cal={v['calmar']:+5.2f}")

    print("\n=== 3. 上下半场子区间拆解（2019–2022 vs 2023–2026） ===")
    for k, v in subperiods.items():
        a, b = v["2019_2022"], v["2023_2026"]
        print(
            f"  {k:<16s} | 19-22: CAGR={a['cagr_pct']:+6.2f}% MDD={a['mdd_pct']:+6.2f}% Sh={a['sharpe']:+5.2f}"
            f" || 23-26: CAGR={b['cagr_pct']:+6.2f}% MDD={b['mdd_pct']:+6.2f}% Sh={b['sharpe']:+5.2f}"
        )

    print("\n=== 4. 资金规模扩展压测（¥13k / ¥50k / ¥200k） ===")
    for cap_k, v in scaling.items():
        print(
            f"  {cap_k:<10s} | B1={v['B1']['cagr_pct']:+6.2f}%(佣金占本金{v['B1']['fee_drag_pct_of_cap']:.1f}%)"
            f" | C3={v['C3']['cagr_pct']:+6.2f}%(税费占本金{v['C3']['fee_drag_pct_of_cap']:.1f}%)"
            f" | D={v['D_50_50']['cagr_pct']:+6.2f}% MDD={v['D_50_50']['mdd_pct']:+6.2f}%"
        )

    print("\n=== 5. 真实 ¥13,000 单账户整手分仓实测（无假想免佣再平衡） ===")
    for sk, sv in true_13k_split.items():
        print(f"  {sk:<34s} | CAGR={sv['cagr_pct']:+6.2f}% | MDD={sv['mdd_pct']:+6.2f}% | Sh={sv['sharpe']:+5.2f} | Cal={sv['calmar']:+5.2f}")

    print(f"\n压力审计报告已写入: {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
