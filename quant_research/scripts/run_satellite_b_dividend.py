# -*- coding: utf-8 -*-
"""Satellite B：真高股息 + 中期动量 + 财报月避险 8 年（2019–2026）消融、成本压测与相关性验证脚本

测试目标（回答一个严肃实盘问题）：
在 ¥13,000 + 华泰不免五最低 ¥5 佣金 + 印花税 + 100 股整手 + 仅主板（60*/00*）+ 严格 PIT（ann_date）+ 0.2%~0.3% 双边滑点下：
1. “真高股息（OCF>=NI & 分红<=NI）”相比“裸高股息”到底有没有真实超额收益？
2. 叠加中期动量过滤（防下跌飞刀）后是否显著压低回撤？
3. 聚宽社区流行的“1/4 月空仓”或“1/4/7/10 财报月空仓”对高股息主板大中盘是增厚还是拖累？
4. Top-2 / Top-3 在 ¥13,000 下能否有效建仓，与主引擎 v6.0 跨资产 ETF 轮动的相关性是否足够低？
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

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
from quant_research.core.experiments import record_run  # noqa: E402

SNAPSHOT_PATH = _QUANT_ROOT / "output" / "dividend_pit_snapshot.pkl"
ETF_SNAPSHOT_PATH = _QUANT_ROOT / "output" / "feeds_snapshot_v6.pkl"
REPORT_PATH = _QUANT_ROOT / "output" / "satellite_b_dividend_report.json"


def _subperiod_ret(eq: pd.Series, start: str, end: str) -> float:
    sub = eq.loc[(eq.index >= pd.Timestamp(start)) & (eq.index <= pd.Timestamp(end))]
    if len(sub) < 2:
        return 0.0
    return round((float(sub.iloc[-1] / sub.iloc[0]) - 1.0) * 100.0, 2)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Satellite B 真高股息+动量 2019–2026 消融压测")
    ap.add_argument("--snapshot", default=str(SNAPSHOT_PATH))
    ap.add_argument("--capital", type=float, default=13000.0)
    ap.add_argument("--no-record", action="store_true", help="不写入 runs/index.jsonl")
    args = ap.parse_args(argv)

    with open(args.snapshot, "rb") as f:
        snap = pickle.load(f)

    # 加载 v6.0 跨资产 ETF 轮动净值以计算月度相关性
    v6_monthly_rets = None
    if ETF_SNAPSHOT_PATH.exists():
        with open(ETF_SNAPSHOT_PATH, "rb") as f:
            etf_feeds = pickle.load(f)
        v6_res = run_cross_asset_backtest(
            etf_feeds,
            CrossAssetConfig(
                symbols=DEFAULT_CROSS_ASSET_POOL, lookback=25, top_k=1, min_hold_days=5,
                buffer_abs=0.10, buffer_ratio=0.20, slippage_bps=10.0,
                initial_capital=args.capital,
            ),
            start_date="2019-01-01",
        )
        v6_monthly_rets = v6_res.nav_series.resample("ME").last().pct_change().dropna()

    experiments: List[tuple[str, HighDivConfig]] = [
        ("1. 裸高股息 Top2 (无真现金流/无动量)", HighDivConfig(
            top_k=2, initial_capital=args.capital, require_true_cash_div=False,
            momentum_months=0, rank_mode="dv_only", max_stock_price=45.0, slippage_bps=10.0)),
        ("2. 真高股息(OCF>=NI & 派息<=1) Top2 无动量", HighDivConfig(
            top_k=2, initial_capital=args.capital, require_true_cash_div=True,
            momentum_months=0, rank_mode="dv_only", max_stock_price=45.0, slippage_bps=10.0)),
        ("3. 真高股息 + 3M正动量 Top2 (12月全勤)", HighDivConfig(
            top_k=2, initial_capital=args.capital, require_true_cash_div=True,
            momentum_months=3, require_pos_momentum=True, rank_mode="dv_plus_mom",
            max_stock_price=45.0, slippage_bps=10.0)),
        ("4. 真高股息 + 6M正动量 Top2 (12月全勤)", HighDivConfig(
            top_k=2, initial_capital=args.capital, require_true_cash_div=True,
            momentum_months=6, require_pos_momentum=True, rank_mode="dv_plus_mom",
            max_stock_price=45.0, slippage_bps=10.0)),
        ("5. 真高股息 + 3M动量 Top2 + 1/4月空仓", HighDivConfig(
            top_k=2, initial_capital=args.capital, require_true_cash_div=True,
            momentum_months=3, require_pos_momentum=True, rank_mode="dv_plus_mom",
            cash_months=(1, 4), max_stock_price=45.0, slippage_bps=10.0)),
        ("6. 真高股息 + 3M动量 Top2 + 1/4/7/10空仓", HighDivConfig(
            top_k=2, initial_capital=args.capital, require_true_cash_div=True,
            momentum_months=3, require_pos_momentum=True, rank_mode="dv_plus_mom",
            cash_months=(1, 4, 7, 10), max_stock_price=45.0, slippage_bps=10.0)),
        ("7. 真高股息 + 3M动量 Top3 (¥13k限价35元)", HighDivConfig(
            top_k=3, initial_capital=args.capital, require_true_cash_div=True,
            momentum_months=3, require_pos_momentum=True, rank_mode="dv_plus_mom",
            max_stock_price=35.0, slippage_bps=10.0)),
        ("8. 真高股息 + 3M动量 Top2 极限0.3%滑点", HighDivConfig(
            top_k=2, initial_capital=args.capital, require_true_cash_div=True,
            momentum_months=3, require_pos_momentum=True, rank_mode="dv_plus_mom",
            max_stock_price=45.0, slippage_bps=15.0)),
        ("9. 真高股息 + 3M动量 Top3 (¥50k对照)", HighDivConfig(
            top_k=3, initial_capital=50000.0, require_true_cash_div=True,
            momentum_months=3, require_pos_momentum=True, rank_mode="dv_plus_mom",
            max_stock_price=80.0, slippage_bps=10.0)),
        ("10. 真高股息 + 前20股息内选3M最强动量 Top2", HighDivConfig(
            top_k=2, initial_capital=args.capital, require_true_cash_div=True,
            momentum_months=3, require_pos_momentum=True, rank_mode="mom_in_top_dv",
            max_stock_price=45.0, slippage_bps=10.0)),
    ]

    print(
        f"{'实验方案':<40} | {'CAGR':>7} | {'MDD':>7} | {'Sharpe':>6} | {'Calmar':>6} | "
        f"{'年换手':>5} | {'总费用':>7} | {'19-23':>7} | {'24-26':>7} | {'CorrV6':>6}"
    )
    print("-" * 124)

    rows: List[Dict[str, Any]] = []
    for name, cfg in experiments:
        res = run_high_dividend_backtest(snap, cfg, start_ym="201901")
        s = res.summary()
        r_19_23 = _subperiod_ret(res.equity_curve, "2019-01-01", "2023-12-31")
        r_24_26 = _subperiod_ret(res.equity_curve, "2024-01-01", "2026-12-31")
        corr_v6 = None
        if v6_monthly_rets is not None and not res.equity_curve.empty:
            m_ret = res.equity_curve.resample("ME").last().pct_change().dropna()
            aligned = pd.concat([m_ret.rename("div"), v6_monthly_rets.rename("v6")], axis=1).dropna()
            if len(aligned) >= 12:
                corr_v6 = round(float(aligned["div"].corr(aligned["v6"])), 2)
        corr_s = f"{corr_v6:+.2f}" if corr_v6 is not None else "  N/A"
        print(
            f"{name:<40} | {s['cagr_pct']:+6.2f}% | {s['mdd_pct']:+6.2f}% | "
            f"{s['sharpe']:+6.2f} | {s['calmar']:+6.2f} | {s['trades_per_year']:5.1f} | "
            f"¥{s['total_fee']:6.1f} | {r_19_23:+6.1f}% | {r_24_26:+6.1f}% | {corr_s:>6}"
        )
        rows.append({
            "name": name,
            "summary": s,
            "ret_2019_2023_pct": r_19_23,
            "ret_2024_2026_pct": r_24_26,
            "corr_with_v6_etf": corr_v6,
        })

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "capital": args.capital,
        "snapshot": str(args.snapshot),
        "experiments": rows,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n报告已写入: {REPORT_PATH}")

    if not args.no_record:
        best = max(rows, key=lambda r: r["summary"].get("sharpe", -99.0))
        record_run(
            params={"family": "satellite_b_true_high_dividend", "capital": args.capital, "n_configs": len(rows)},
            metrics={
                "best_name": best["name"],
                "best_cagr_pct": best["summary"]["cagr_pct"],
                "best_mdd_pct": best["summary"]["mdd_pct"],
                "best_sharpe": best["summary"]["sharpe"],
                "best_corr_v6": best["corr_with_v6_etf"],
            },
            artifacts={"report": str(REPORT_PATH)},
            tags={"family": "satellite_b_dividend", "version": "v6.0"},
            status="completed",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
