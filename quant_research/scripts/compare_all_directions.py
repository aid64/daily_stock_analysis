# -*- coding: utf-8 -*-
"""全方向同口径策略对比实验室（2019–2026，¥13,000 + 华泰不免五 ¥5 + 印花税 + 差别化红利税 + DSR）

覆盖全部 6 大散户可执行方向，统一时间区间（2019-01 ~ 2026-12）与真实交易摩擦：
- 被动基准（沪深300 / 红利低波 / 黄金）
- 方向 A：纯 A 股 ETF 动量轮动（7 池对照）
- 方向 B：跨资产集中 ETF 动量（原始斜率 vs 波动率调整 `Score/Vol` vs 0.3% 极限滑点）
- 方向 C：主板真高股息（OCF>=NI & 派息<=1）+ 流动性≥5000万 + 6M/9M 正动量（扣差别化红利税）
- 方向 E：可转债高 YTM 低价（严格防雷 `>=AA-`, `px>=85`, `size>=3亿`）
- 方向 D：零相关双引擎组合（50% 跨资产 VolAdj + 50% 主板真高股息动量）
输出：JSON + 可读决策简报 `quant_research/output/strategy_direction_dossier.md`。
"""
from __future__ import annotations

import json
import math
import pickle
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.backtest.cross_asset_etf import (  # noqa: E402
    CrossAssetConfig,
    DEFAULT_CROSS_ASSET_POOL,
    run_cross_asset_backtest,
)
from quant_research.backtest.high_dividend_momentum import (  # noqa: E402
    HighDivConfig,
    run_high_dividend_backtest,
)
from quant_research.core.experiments import count_trials  # noqa: E402

ETF_SNAP = _QUANT_ROOT / "output" / "feeds_snapshot_v6.pkl"
DIV_SNAP = _QUANT_ROOT / "output" / "dividend_pit_snapshot.pkl"
CB_PIT = _QUANT_ROOT / "data" / "pit" / "convertible_pit.parquet"
OUT_JSON = _QUANT_ROOT / "output" / "direction_comparison_2019_2026.json"
OUT_MD = _QUANT_ROOT / "output" / "strategy_direction_dossier.md"

POOL_ASHARE_7 = (
    "510300.SH", "510500.SH", "159915.SZ", "588000.SH",
    "512890.SH", "512480.SH", "512880.SH",
)


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_ppf_approx(p: float) -> float:
    # Acklam / Beasley-Springer 简化近似（足够用于 DSR 极值基准）
    p = min(max(p, 1e-9), 1.0 - 1e-9)
    a = [-39.6968302866538, 220.946098424521, -275.928510446969, 138.357751867269, -30.6647980661472, 2.50662827745924]
    b = [-54.4760987982241, 161.585836858041, -155.698979859887, 66.8013118877197, -13.2806815528857]
    c = [-0.00778489400243029, -0.322396458041136, -2.40075827716184, -2.54973253934373, 4.37466414146497, 2.93816398269878]
    d = [0.00778469570904146, 0.32246712907004, 2.445134137143, 3.75440866190742]
    plow, phigh = 0.02425, 1.0 - 0.02425
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)
    if p > phigh:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1.0)
    q = p - 0.5
    r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1.0)


def deflated_sharpe_prob(rets: pd.Series, n_trials: int, periods_per_year: float = 12.0) -> float:
    """Bailey & Lopez de Prado (2014) 紧缩夏普检验概率 DSR（月度口径，校正多重检验 N）。"""
    r = rets.dropna().to_numpy(dtype=float)
    t = len(r)
    if t < 12 or np.std(r, ddof=1) <= 0:
        return 0.0
    sr_non_ann = float(np.mean(r) / np.std(r, ddof=1))
    # 偏度与峰度修正项
    z = (r - np.mean(r)) / np.std(r, ddof=1)
    skew = float(np.mean(z ** 3))
    kurt = float(np.mean(z ** 4))
    n_eff = max(int(n_trials), 2)
    euler_gamma = 0.5772156649
    # 零假设下 N 次试验最大非年化夏普的期望基准（按独立月度 SR 标准误 ~ 1/sqrt(T) 缩放）
    sr_std = math.sqrt(max(1.0 - skew * sr_non_ann + ((kurt - 1.0) / 4.0) * (sr_non_ann ** 2), 1e-6) / max(t - 1, 1))
    sr0 = ((1.0 - euler_gamma) * _norm_ppf_approx(1.0 - 1.0 / n_eff) + euler_gamma * _norm_ppf_approx(1.0 - 1.0 / (n_eff * math.e))) / math.sqrt(max(t - 1, 1))
    return round(_norm_cdf((sr_non_ann - sr0) / max(sr_std, 1e-9)), 3)


def _buy_and_hold_monthly(feeds: Dict[str, pd.DataFrame], sym: str, capital: float = 13000.0) -> pd.Series:
    df = feeds[sym].copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["date"] >= pd.Timestamp("2019-01-01")].set_index("date").sort_index()
    px = df["close"].astype(float)
    nav = capital * (px / float(px.iloc[0]))
    return nav.resample("ME").last().dropna()


def _run_cb_strict_monthly(capital: float = 13000.0) -> tuple[pd.Series, float, int]:
    """方向 E：可转债高 YTM 低价（严格防雷 >=AA-, px>=85, size>=3亿, 月频 Top3, 10张整手）。"""
    pit = pd.read_parquet(CB_PIT)
    pit["as_of"] = pd.to_datetime(pit["as_of"])
    pit = pit.sort_values(["as_of", "symbol"])
    dates = sorted(pit["as_of"].unique())
    last_seen = pit.groupby("symbol")["as_of"].max().to_dict()
    by_date = {d: g.set_index("symbol") for d, g in pit.groupby("as_of")}
    r_ok = {"AA-", "AA", "AA+", "AAA"}
    cash, holds, navs = capital, {}, []
    slip, last_key, trades, fees = 0.001, None, 0, 0.0
    for idx, d in enumerate(dates):
        g = by_date[d]
        for s in list(holds):
            if s in g.index and d >= last_seen[s]:
                px = float(g.loc[s, "price"])
                if np.isfinite(px) and px > 0:
                    notional = holds[s] * px * (1.0 - slip)
                    fee = max(notional * 0.0000845, 5.0)
                    cash += notional - fee
                    fees += fee
                    trades += 1
                    del holds[s]
        key = d.strftime("%Y-%m")
        if idx >= 1 and key != last_key:
            last_key = key
            prev_g = by_date[dates[idx - 1]].copy()
            prev_g["mat"] = pd.to_datetime(prev_g["maturity_date"], errors="coerce")
            prev_g["rem_y"] = (prev_g["mat"] - dates[idx - 1]).dt.days / 365.25
            cand = prev_g[
                (prev_g["price"] >= 85.0) & (prev_g["price"] <= 118.0)
                & (prev_g["rem_y"] >= 0.5) & (prev_g["premium_rate"].notna())
                & (prev_g["issue_size"].fillna(0) >= 3.0)
                & (prev_g["rating"].astype(str).isin(r_ok))
            ].copy()
            if not cand.empty:
                cand["ytm_approx"] = (110.0 / cand["price"]) ** (1.0 / cand["rem_y"].clip(lower=0.5)) - 1.0
                targets = list(cand.sort_values("ytm_approx", ascending=False).head(3).index)
            else:
                targets = []
            for s in list(holds):
                if s not in targets and s in g.index:
                    px = float(g.loc[s, "price"])
                    if np.isfinite(px) and px > 0:
                        notional = holds[s] * px * (1.0 - slip)
                        fee = max(notional * 0.0000845, 5.0)
                        cash += notional - fee
                        fees += fee
                        trades += 1
                        del holds[s]
            need = [s for s in targets if s not in holds and s in g.index and d < last_seen[s]]
            if need:
                budget = cash / len(need)
                for s in need:
                    px = float(g.loc[s, "price"])
                    if np.isfinite(px) and px > 0:
                        fp = px * (1.0 + slip)
                        lots = int((budget - 5.0) // (fp * 10))
                        if lots >= 1:
                            qty = lots * 10
                            notional = qty * fp
                            fee = max(notional * 0.0000845, 5.0)
                            if cash >= notional + fee:
                                cash -= notional + fee
                                holds[s] = qty
                                fees += fee
                                trades += 1
        navs.append(cash + sum(holds[s] * float(g.loc[s, "price"]) for s in holds if s in g.index))
    return pd.Series(navs, index=dates).resample("ME").last().dropna(), fees, trades


def _metrics_from_monthly(nav: pd.Series, n_trials: int) -> Dict[str, Any]:
    nav = nav.dropna()
    if len(nav) < 2:
        return {}
    days = max((nav.index[-1] - nav.index[0]).days, 1)
    years = days / 365.25
    cagr = (float(nav.iloc[-1] / nav.iloc[0]) ** (1.0 / max(years, 0.25)) - 1.0) * 100.0
    dd = nav / nav.cummax() - 1.0
    mdd = float(dd.min()) * 100.0
    rets = nav.pct_change().dropna()
    sharpe = float((rets.mean() / rets.std()) * math.sqrt(12.0)) if rets.std() > 0 else 0.0
    calmar = float(cagr / abs(mdd)) if mdd < 0 else 0.0
    dsr = deflated_sharpe_prob(rets, n_trials=n_trials)
    annual: Dict[str, float] = {}
    for yr in sorted({d.year for d in nav.index}):
        prev = nav[nav.index.year < yr]
        cur = nav[nav.index.year == yr]
        if cur.empty:
            continue
        base = float(prev.iloc[-1]) if not prev.empty else float(cur.iloc[0])
        annual[str(yr)] = round((float(cur.iloc[-1]) / base - 1.0) * 100.0, 1)
    return {
        "cagr_pct": round(cagr, 2),
        "mdd_pct": round(mdd, 2),
        "sharpe": round(sharpe, 2),
        "calmar": round(calmar, 2),
        "dsr_prob": dsr,
        "worst_year_pct": round(min(annual.values()), 1) if annual else 0.0,
        "pos_years": f"{sum(1 for v in annual.values() if v > 0)}/{len(annual)}",
        "annual": annual,
    }


def _blend_monthly(nav_a: pd.Series, nav_b: pd.Series, w_a: float = 0.5, capital: float = 13000.0) -> pd.Series:
    df = pd.concat([nav_a.rename("a"), nav_b.rename("b")], axis=1, sort=True).dropna()
    ra = df["a"].pct_change().fillna(0.0)
    rb = df["b"].pct_change().fillna(0.0)
    return capital * (1.0 + w_a * ra + (1.0 - w_a) * rb).cumprod()


def main() -> int:
    with open(ETF_SNAP, "rb") as f:
        etf_feeds: Dict[str, pd.DataFrame] = pickle.load(f)
    with open(DIV_SNAP, "rb") as f:
        div_snap: Dict[str, Any] = pickle.load(f)

    n_trials = max(count_trials(), 16)
    capital = 13000.0
    series_map: Dict[str, pd.Series] = {}
    meta_map: Dict[str, Dict[str, Any]] = {}

    for label, sym, verdict in [
        ("基准1: 沪深300ETF持有", "510300.SH", "Beta基线"),
        ("基准2: 红利低波ETF持有", "512890.SH", "必赢标杆"),
        ("基准3: 黄金ETF持有", "518880.SH", "避险基准"),
    ]:
        series_map[label] = _buy_and_hold_monthly(etf_feeds, sym, capital)
        meta_map[label] = {"fee": 5.0, "div_tax": 0.0, "verdict": verdict}

    for label, cfg, verdict in [
        ("方向A: 纯A股ETF轮动(7池 Top1)", CrossAssetConfig(
            symbols=POOL_ASHARE_7, lookback=25, top_k=1, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.20, slippage_bps=10.0, initial_capital=capital, vol_adjust=False), "淘汰"),
        ("方向B0: 跨资产ETF(原始斜率 Top1)", CrossAssetConfig(
            symbols=DEFAULT_CROSS_ASSET_POOL, lookback=25, top_k=1, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.20, slippage_bps=10.0, initial_capital=capital, vol_adjust=False), "对照"),
        ("方向B1: 跨资产ETF(Score/Vol Top1)", CrossAssetConfig(
            symbols=DEFAULT_CROSS_ASSET_POOL, lookback=25, top_k=1, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.20, slippage_bps=10.0, initial_capital=capital, vol_adjust=True), "保留(主引擎)"),
        ("方向B3: 跨资产VolAdj(0.3%滑点)", CrossAssetConfig(
            symbols=DEFAULT_CROSS_ASSET_POOL, lookback=25, top_k=1, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.20, slippage_bps=15.0, initial_capital=capital, vol_adjust=True), "压测通过"),
    ]:
        res = run_cross_asset_backtest(etf_feeds, cfg, start_date="2019-01-01")
        series_map[label] = res.nav_series.resample("ME").last().dropna()
        meta_map[label] = {"fee": round(res.total_commission, 1), "div_tax": 0.0, "verdict": verdict}

    for label, cfg, verdict in [
        ("方向C1: 主板真高股息+6M(流动性≥5千万)", HighDivConfig(
            top_k=2, initial_capital=capital, require_true_cash_div=True,
            momentum_months=6, require_pos_momentum=True, rank_mode="dv_plus_mom",
            min_daily_amount_wan=5000.0, rebalance_buffer_rank=2, max_stock_price=45.0,
            slippage_bps=10.0, dividend_tax_enabled=True), "保留(副引擎)"),
        ("方向C3: 主板真高股息+9M(流动性≥5千万)", HighDivConfig(
            top_k=2, initial_capital=capital, require_true_cash_div=True,
            momentum_months=9, require_pos_momentum=True, rank_mode="dv_plus_mom",
            min_daily_amount_wan=5000.0, rebalance_buffer_rank=2, max_stock_price=45.0,
            slippage_bps=10.0, dividend_tax_enabled=True), "保留(主推副引擎)"),
    ]:
        res = run_high_dividend_backtest(div_snap, cfg, start_ym="201901")
        s = res.summary()
        series_map[label] = res.equity_curve.resample("ME").last().dropna()
        meta_map[label] = {"fee": s["total_fee"], "div_tax": s["total_div_tax"], "verdict": verdict}

    if CB_PIT.exists():
        cb_nav, cb_fee, _ = _run_cb_strict_monthly(capital)
        series_map["方向E: 可转债高YTM(>=AA-防雷)"] = cb_nav
        meta_map["方向E: 可转债高YTM(>=AA-防雷)"] = {"fee": round(cb_fee, 1), "div_tax": 0.0, "verdict": "淘汰"}

    series_map["方向D: 50%跨资产B1 + 50%高股息C3"] = _blend_monthly(
        series_map["方向B1: 跨资产ETF(Score/Vol Top1)"],
        series_map["方向C3: 主板真高股息+9M(流动性≥5千万)"],
        0.5, capital,
    )
    meta_map["方向D: 50%跨资产B1 + 50%高股息C3"] = {"fee": 0.0, "div_tax": 0.0, "verdict": "扩容双引擎"}

    rows_out: Dict[str, Any] = {}
    md_lines = [
        "# 2019–2026 全方向同口径策略决策简报",
        "",
        "> 定位：2019–2026 六大散户可执行方向的统一成本、税费、相关性与 DSR 同口径实证决策简报",
        "> 状态：自动生成（由 `quant_research/scripts/compare_all_directions.py` 产出）",
        "> 关联：[quant 交接](../HANDOFF.md)、[策略重构计划 v6.0](../../daily_stock_analysis/docs/REFACTOR-PLAN-STRATEGY-CENTRIC.md)",
        f"> 最近修订：{datetime.now().strftime('%Y-%m-%d')}",
        "",
        f"统一本金：¥{capital:,.0f} ｜ 华泰不免五 ¥5 + 印花税 + 差别化红利税 + 0.2% 滑点 ｜ DSR 校正试验数 `N={n_trials}`",
        "",
        "## 1. 六大方向总评表",
        "",
        "| 策略方向 | CAGR | 最大回撤 | Sharpe | Calmar | DSR 概率 | 最差年 | 正年数 | 8Y 税费 | 裁决 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: | --- |",
    ]
    print(f"=== 2019–2026 六大方向同口径终评（DSR N={n_trials}） ===")
    for label, nav in series_map.items():
        m = _metrics_from_monthly(nav, n_trials=n_trials)
        meta = meta_map[label]
        cost_s = f"¥{meta['fee'] + meta['div_tax']:,.0f}" if (meta["fee"] or meta["div_tax"]) else "组合"
        rows_out[label] = {**m, **meta}
        md_lines.append(
            f"| {label} | `{m['cagr_pct']:+.2f}%` | `{m['mdd_pct']:+.2f}%` | `{m['sharpe']:+.2f}` | "
            f"`{m['calmar']:+.2f}` | `{m['dsr_prob']:.3f}` | `{m['worst_year_pct']:+.1f}%` | "
            f"{m['pos_years']} | {cost_s} | **{meta['verdict']}** |"
        )
        print(
            f"{label:<32} | CAGR={m['cagr_pct']:+6.2f}% | MDD={m['mdd_pct']:+6.2f}% | Sh={m['sharpe']:+5.2f} | "
            f"Cal={m['calmar']:+5.2f} | DSR={m['dsr_prob']:.3f} | {meta['verdict']}"
        )

    years = ["2019", "2020", "2021", "2022", "2023", "2024", "2025", "2026"]
    md_lines += ["", "## 2. 逐年收益拆解 (%)", "", "| 策略方向 | " + " | ".join(years) + " |", "| --- | " + " | ".join(["---:"] * len(years)) + " |"]
    for label, m in rows_out.items():
        vals = " | ".join(f"`{m['annual'].get(y, 0.0):+.1f}%`" for y in years)
        md_lines.append(f"| {label} | {vals} |")

    key_cols = [
        "基准1: 沪深300ETF持有",
        "基准2: 红利低波ETF持有",
        "方向B1: 跨资产ETF(Score/Vol Top1)",
        "方向C3: 主板真高股息+9M(流动性≥5千万)",
    ]
    if "方向E: 可转债高YTM(>=AA-防雷)" in series_map:
        key_cols.append("方向E: 可转债高YTM(>=AA-防雷)")
    corr = pd.DataFrame({k: series_map[k].pct_change() for k in key_cols}).dropna().corr().round(2)
    md_lines += ["", "## 3. 核心方向月度相关性矩阵", "", "```text", corr.to_string(), "```", ""]

    OUT_JSON.write_text(
        json.dumps(
            {
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "capital": capital,
                "dsr_n_trials": n_trials,
                "strategies": rows_out,
                "correlation_matrix": corr.to_dict(),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    OUT_MD.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"\n已输出: {OUT_JSON}\n已输出: {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
