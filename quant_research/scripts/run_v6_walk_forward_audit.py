# -*- coding: utf-8 -*-
"""v6.0 双引擎严格样本外（Walk-Forward OOS）+ 分块自助法（Block Bootstrap 95% CI）+ 市场状态拆解审计

目的：回答量化验证最残酷的三个问题：
1. Walk-Forward OOS：若每年仅用过去历史选参、盲测下一年，B1 与 C3 是否依然跑赢红利低波基准 `512890`？
2. Block Bootstrap（2,000 次 3 月分块重采样，保留收益自相关）：年化收益与夏普的 95% 置信区间下界是否显著 > 0，跑赢 `512890` 的概率有多高？
3. 市场状态（牛市 / 震荡 / 熊市，按沪深300月度趋势划分）：双引擎各自在什么行情赚钱、什么行情防守？
"""
from __future__ import annotations

import json
import math
import pickle
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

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

ETF_SNAP = _QUANT_ROOT / "output" / "feeds_snapshot_v6.pkl"
DIV_SNAP = _QUANT_ROOT / "output" / "dividend_pit_snapshot.pkl"
OUT_JSON = _QUANT_ROOT / "output" / "v6_walk_forward_bootstrap_audit.json"


def _monthly_stats(rets: pd.Series) -> Dict[str, float]:
    r = rets.dropna().to_numpy(dtype=float)
    if len(r) < 6:
        return {"cagr_pct": 0.0, "mdd_pct": 0.0, "sharpe": 0.0}
    eq = np.cumprod(1.0 + r)
    yrs = len(r) / 12.0
    cagr = (float(eq[-1]) ** (1.0 / max(yrs, 0.25)) - 1.0) * 100.0
    peak = np.maximum.accumulate(eq)
    mdd = float(np.min(eq / peak - 1.0)) * 100.0
    sh = float(np.mean(r) / np.std(r, ddof=1) * math.sqrt(12.0)) if np.std(r, ddof=1) > 0 else 0.0
    return {"cagr_pct": round(cagr, 2), "mdd_pct": round(mdd, 2), "sharpe": round(sh, 2)}


def block_bootstrap_ci(
    strat_rets: pd.Series,
    bench_rets: pd.Series,
    n_boot: int = 2000,
    block_len: int = 3,
    seed: int = 20261205,
) -> Dict[str, Any]:
    """圆形分块自助法（Circular Block Bootstrap）：保持序列相关性，输出 95% CI 与胜率概率。"""
    aligned = pd.concat([strat_rets.rename("s"), bench_rets.rename("b")], axis=1, sort=True).dropna()
    s = aligned["s"].to_numpy(dtype=float)
    b = aligned["b"].to_numpy(dtype=float)
    n = len(s)
    if n < 12:
        return {}
    rng = np.random.default_rng(seed)
    n_blocks = math.ceil(n / block_len)
    cagrs = np.empty(n_boot, dtype=float)
    sharpes = np.empty(n_boot, dtype=float)
    beat_bench = 0
    for k in range(n_boot):
        starts = rng.integers(0, n, size=n_blocks)
        idx = np.concatenate([(st + np.arange(block_len)) % n for st in starts])[:n]
        rs = s[idx]
        rb = b[idx]
        c_s = float(np.prod(1.0 + rs) ** (12.0 / n) - 1.0) * 100.0
        c_b = float(np.prod(1.0 + rb) ** (12.0 / n) - 1.0) * 100.0
        cagrs[k] = c_s
        sd = float(np.std(rs, ddof=1))
        sharpes[k] = float(np.mean(rs) / sd * math.sqrt(12.0)) if sd > 0 else 0.0
        if c_s > c_b:
            beat_bench += 1
    return {
        "n_months": n,
        "cagr_ci95_pct": [round(float(np.percentile(cagrs, 2.5)), 2), round(float(np.percentile(cagrs, 97.5)), 2)],
        "cagr_median_pct": round(float(np.median(cagrs)), 2),
        "sharpe_ci95": [round(float(np.percentile(sharpes, 2.5)), 2), round(float(np.percentile(sharpes, 97.5)), 2)],
        "prob_positive_cagr": round(float(np.mean(cagrs > 0.0)), 3),
        "prob_beat_512890": round(beat_bench / n_boot, 3),
    }


def regime_breakdown(strat_rets: pd.Series, hs300_rets: pd.Series) -> Dict[str, Dict[str, float]]:
    """按沪深300当月涨跌拆解：熊月(<-2%) / 震荡月(-2%~+2%) / 牛月(>+2%) 年化均值与胜率。"""
    df = pd.concat([strat_rets.rename("s"), hs300_rets.rename("m")], axis=1, sort=True).dropna()
    out: Dict[str, Dict[str, float]] = {}
    for name, mask in [
        ("bear_months(HS300<-2%)", df["m"] < -0.02),
        ("flat_months(-2%~+2%)", (df["m"] >= -0.02) & (df["m"] <= 0.02)),
        ("bull_months(HS300>+2%)", df["m"] > 0.02),
    ]:
        sub = df.loc[mask, "s"]
        out[name] = {
            "months": int(len(sub)),
            "avg_monthly_pct": round(float(sub.mean()) * 100.0, 2) if len(sub) else 0.0,
            "win_rate_pct": round(float((sub > 0).mean()) * 100.0, 1) if len(sub) else 0.0,
        }
    return out


def main() -> int:
    with open(ETF_SNAP, "rb") as f:
        etf_feeds: Dict[str, pd.DataFrame] = pickle.load(f)
    with open(DIV_SNAP, "rb") as f:
        div_snap: Dict[str, Any] = pickle.load(f)

    # 基准月度收益
    def _bh_rets(sym: str) -> pd.Series:
        df = etf_feeds[sym].copy()
        df["date"] = pd.to_datetime(df["date"])
        df = df[df["date"] >= "2019-01-01"].set_index("date").sort_index()
        return df["close"].astype(float).resample("ME").last().pct_change().dropna()

    r_hs300 = _bh_rets("510300.SH")
    r_div = _bh_rets("512890.SH")

    # 1. B1 扩展窗 Walk-Forward OOS (2020–2026)：每年只看历史选 (lb, buf)，盲测当年
    b1_grid: Dict[tuple[int, float], pd.Series] = {}
    for lb in (20, 25, 30):
        for buf in (0.15, 0.20, 0.25):
            res = run_cross_asset_backtest(
                etf_feeds,
                CrossAssetConfig(
                    symbols=DEFAULT_CROSS_ASSET_POOL, lookback=lb, top_k=1, min_hold_days=5,
                    buffer_abs=0.10, buffer_ratio=buf, slippage_bps=10.0,
                    initial_capital=13000.0, vol_adjust=True,
                ),
                start_date="2019-01-01",
            )
            b1_grid[(lb, buf)] = res.nav_series.resample("ME").last().pct_change().dropna()

    b1_oos_parts: List[pd.Series] = []
    b1_wf_picks: Dict[str, str] = {}
    for test_yr in range(2020, 2027):
        best_key, best_sh = None, -99.0
        for key, s in b1_grid.items():
            train = s[s.index.year < test_yr]
            sh = float(train.mean() / train.std() * math.sqrt(12.0)) if len(train) >= 6 and train.std() > 0 else -99.0
            if sh > best_sh:
                best_sh, best_key = sh, key
        assert best_key is not None
        b1_wf_picks[str(test_yr)] = f"lb={best_key[0]},buf={best_key[1]}"
        b1_oos_parts.append(b1_grid[best_key][b1_grid[best_key].index.year == test_yr])
    r_b1_oos = pd.concat(b1_oos_parts).sort_index()
    r_b1_fixed = b1_grid[(25, 0.20)]

    # 2. C 扩展窗 Walk-Forward OOS (2020–2026)：每年只看历史选 momentum_months in {5, 6, 9, 12}
    c_grid: Dict[int, pd.Series] = {}
    for mom in (5, 6, 9, 12):
        res = run_high_dividend_backtest(
            div_snap,
            HighDivConfig(
                top_k=2, initial_capital=13000.0, require_true_cash_div=True,
                momentum_months=mom, require_pos_momentum=True, rank_mode="dv_plus_mom",
                min_daily_amount_wan=5000.0, rebalance_buffer_rank=2, max_stock_price=45.0,
                slippage_bps=10.0, dividend_tax_enabled=True,
            ),
            start_ym="201901",
        )
        c_grid[mom] = res.equity_curve.resample("ME").last().pct_change().dropna()

    c_oos_parts: List[pd.Series] = []
    c_wf_picks: Dict[str, str] = {}
    for test_yr in range(2020, 2027):
        best_m, best_sh = None, -99.0
        for m, s in c_grid.items():
            train = s[s.index.year < test_yr]
            sh = float(train.mean() / train.std() * math.sqrt(12.0)) if len(train) >= 6 and train.std() > 0 else -99.0
            if sh > best_sh:
                best_sh, best_m = sh, m
        assert best_m is not None
        c_wf_picks[str(test_yr)] = f"mom={best_m}M"
        c_oos_parts.append(c_grid[best_m][c_grid[best_m].index.year == test_yr])
    r_c_oos = pd.concat(c_oos_parts).sort_index()
    r_c_fixed = c_grid[9]

    # 3. 50/50 严格样本外双引擎组合
    df_oos_blend = pd.concat([r_b1_oos.rename("b1"), r_c_oos.rename("c")], axis=1, sort=True).dropna()
    r_d_oos = 0.5 * df_oos_blend["b1"] + 0.5 * df_oos_blend["c"]

    report: Dict[str, Any] = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "walk_forward_oos_2020_2026": {
            "BENCH_512890": _monthly_stats(r_div[r_div.index.year >= 2020]),
            "B1_WF_OOS": {**_monthly_stats(r_b1_oos), "yearly_selected_params": b1_wf_picks},
            "C_WF_OOS": {**_monthly_stats(r_c_oos), "yearly_selected_params": c_wf_picks},
            "D_50_50_WF_OOS": _monthly_stats(r_d_oos),
        },
        "block_bootstrap_95ci_2019_2026": {
            "B1_ScoreVol_Fixed": block_bootstrap_ci(r_b1_fixed, r_div),
            "C3_HighDiv9M_Fixed": block_bootstrap_ci(r_c_fixed, r_div),
            "D_50_50_WF_OOS": block_bootstrap_ci(r_d_oos, r_div[r_div.index.year >= 2020]),
        },
        "regime_breakdown_vs_hs300": {
            "BENCH_512890": regime_breakdown(r_div, r_hs300),
            "B1_ScoreVol": regime_breakdown(r_b1_fixed, r_hs300),
            "C3_HighDiv9M": regime_breakdown(r_c_fixed, r_hs300),
            "D_50_50_WF_OOS": regime_breakdown(r_d_oos, r_hs300),
        },
    }
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== 1. 严格扩展窗 Walk-Forward 样本外（2020–2026，盲测下一年） ===")
    for k, v in report["walk_forward_oos_2020_2026"].items():
        print(f"  {k:<18s} | CAGR={v['cagr_pct']:+6.2f}% | MDD={v['mdd_pct']:+6.2f}% | Sharpe={v['sharpe']:+5.2f}")
    print("  B1 逐年样本内选参:", b1_wf_picks)
    print("  C  逐年样本内选参:", c_wf_picks)

    print("\n=== 2. 分块自助法 2,000 次 95% 置信区间（Block=3月） ===")
    for k, v in report["block_bootstrap_95ci_2019_2026"].items():
        print(
            f"  {k:<20s} | CAGR 95%CI={v['cagr_ci95_pct']} | Sharpe 95%CI={v['sharpe_ci95']} | "
            f"P(>0)={v['prob_positive_cagr']:.3f} | P(>512890)={v['prob_beat_512890']:.3f}"
        )

    print("\n=== 3. 牛/震荡/熊月度状态拆解（按沪深300当月涨跌） ===")
    for k, reg in report["regime_breakdown_vs_hs300"].items():
        s = " | ".join(f"{rn.split('(')[0]}={rv['avg_monthly_pct']:+.2f}%({rv['win_rate_pct']:.0f}%)" for rn, rv in reg.items())
        print(f"  {k:<16s} | {s}")

    print(f"\n报告已写入: {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
