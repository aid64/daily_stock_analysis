# -*- coding: utf-8 -*-
"""股东户数筹码集中度（stk_holdernumber）2019–2026 八年严苛 PIT 证伪与验证审计

针对旧对比盘 `M_筹码集中度`（短期 37 日 +5.90% 但无 8 年 PIT 证据）进行 4 组预注册结构对照：
1. `M-Raw-M5`：复刻旧对比盘 `M_筹码集中度`（月频调仓、5 只分散、股价 ≤¥25、户数环比 ≤-10%、无基本面锚）；
2. `M-Raw-Q2`：集中化原始筹码（季频调仓、Top-2 集中、流动性 ≥3000万、单行业 ≤1、户数环比 ≤-10%、无基本面锚）；
3. `M-Qual-Q2`：质量锚筹码集中（季频 Top-2、户数环比 ≤-10% + PIT `roe_dt >= 8% & OCF > 0 & PE <= 25`）；
4. `M-QualTrend-Q2`：质量 + 6M 正动量 + 筹码集中（季频 Top-2、户数环比 ≤-10% + PIT 质量锚 + 6M 正动量）。

每组同步执行 Leave-Top-3-Out（永久封禁前 3 大盈利股）、3× 滑点（0.6% 往返）压测及与 B1 / C3 月度相关性检验。
输出：
- `quant_research/output/chip_concentration_audit_2019_2026.json`
- `quant_research/output/chip_concentration_dossier.md`
"""
from __future__ import annotations

import json
import os
import pickle
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.backtest.chip_concentration import (  # noqa: E402
    ChipConcentrationConfig,
    prepare_pit_holder_lookup,
    run_chip_concentration_backtest,
)
from quant_research.backtest.cross_asset_etf import CrossAssetConfig, run_cross_asset_backtest  # noqa: E402
from quant_research.backtest.experimental_stock_strategies import build_pit_basic_quality_lookup  # noqa: E402
from quant_research.backtest.high_dividend_momentum import HighDivConfig, run_high_dividend_backtest  # noqa: E402
from quant_research.core.experiments import count_trials  # noqa: E402
from scripts.compare_all_directions import deflated_sharpe_prob  # noqa: E402

OUT_DIR = _QUANT_ROOT / "output"
HOLDER_SNAP = OUT_DIR / "holder_pit_snapshot.pkl"
OUT_JSON = OUT_DIR / "chip_concentration_audit_2019_2026.json"
OUT_MD = OUT_DIR / "chip_concentration_dossier.md"


def _monthly_corr(eq: pd.Series, ref: pd.Series) -> Optional[float]:
    if eq.empty or ref.empty:
        return None
    m1 = eq.resample("ME").last().pct_change().dropna()
    m2 = ref.resample("ME").last().pct_change().dropna()
    j = pd.concat([m1, m2], axis=1).dropna()
    if len(j) < 12:
        return None
    return round(float(j.iloc[:, 0].corr(j.iloc[:, 1])), 2)


def main() -> int:
    if not HOLDER_SNAP.exists():
        raise FileNotFoundError(f"缺少 {HOLDER_SNAP}，请先运行 scripts/build_holder_pit_snapshot.py")

    div_snap = pickle.load((OUT_DIR / "dividend_pit_snapshot.pkl").open("rb"))
    r5_snap = pickle.load((OUT_DIR / "r5_pit_supplement.pkl").open("rb"))
    val_snap = pickle.load((OUT_DIR / "value_event_pit_snapshot.pkl").open("rb"))
    etf_feeds = pickle.load((OUT_DIR / "feeds_snapshot_v6.pkl").open("rb"))
    holder_snap = pickle.load(HOLDER_SNAP.open("rb"))

    holder_lookup = prepare_pit_holder_lookup(holder_snap["stk_holdernumber"])
    quality_lookup = build_pit_basic_quality_lookup(
        r5_snap["fina_indicator_quarterly"], val_snap["cashflow_annual"]
    )

    b1_res = run_cross_asset_backtest(
        etf_feeds,
        CrossAssetConfig(
            lookback=25, top_k=1, min_hold_days=5, buffer_abs=0.10, buffer_ratio=0.20,
            vol_adjust=True, initial_capital=13000.0,
        ),
        start_date="2019-01-01",
    )
    c3_res = run_high_dividend_backtest(
        div_snap,
        HighDivConfig(
            top_k=2, momentum_months=9, require_pos_momentum=True, rank_mode="dv_plus_mom",
            min_daily_amount_wan=5000.0, max_stock_price=45.0, rebalance_buffer_rank=2,
            max_per_industry=1, initial_capital=13000.0,
        ),
        start_ym="201901",
    )
    cmp_path = OUT_DIR / "direction_comparison_2019_2026.json"
    bench_cagr = 12.31
    if cmp_path.exists():
        cmp_doc = json.loads(cmp_path.read_text(encoding="utf-8"))
        b_row = (cmp_doc.get("strategies") or {}).get("基准2: 红利低波ETF持有") or {}
        if b_row.get("cagr_pct") is not None:
            bench_cagr = float(b_row["cagr_pct"])

    configs = [
        ChipConcentrationConfig(
            name="M-Raw-M5 (旧对比盘M复刻: 月频5只≤25元无质量锚)",
            mode="raw_deck_m5", top_k=5, rebalance_every_months=1, rebalance_buffer_rank=2,
            max_holder_chg_pct=-10.0, min_daily_amount_wan=1000.0, min_total_mv_yi=20.0,
            max_stock_price=25.0, max_per_industry=None, require_quality=False,
        ),
        ChipConcentrationConfig(
            name="M-Raw-Q2 (集中原始筹码: 季频Top2单行业≤1无质量锚)",
            mode="raw_top2", top_k=2, rebalance_every_months=3, rebalance_buffer_rank=2,
            max_holder_chg_pct=-10.0, min_daily_amount_wan=5000.0, min_total_mv_yi=30.0,
            max_stock_price=45.0, max_per_industry=1, require_quality=False,
        ),
        ChipConcentrationConfig(
            name="M-Qual-Q2 (质量锚筹码: 季频Top2 + ROE>=8% & OCF>0 & PE<=25)",
            mode="quality_top2", top_k=2, rebalance_every_months=3, rebalance_buffer_rank=2,
            max_holder_chg_pct=-10.0, min_daily_amount_wan=5000.0, min_total_mv_yi=30.0,
            max_stock_price=45.0, max_per_industry=1, require_quality=True, min_roe_dt=8.0, max_pe_ttm=25.0,
        ),
        ChipConcentrationConfig(
            name="M-QualTrend-Q2 (质量+6M动量筹码: 季频Top2 + 质量锚 + 6M正动量)",
            mode="quality_trend_top2", top_k=2, rebalance_every_months=3, rebalance_buffer_rank=2,
            max_holder_chg_pct=-10.0, min_daily_amount_wan=5000.0, min_total_mv_yi=30.0,
            max_stock_price=45.0, max_per_industry=1, require_quality=True, min_roe_dt=8.0, max_pe_ttm=25.0,
            require_pos_momentum=True, momentum_months=6,
        ),
    ]

    n_trials = max(count_trials(), 28) + len(configs)
    rows_out: List[Dict[str, Any]] = []
    for cfg in configs:
        res = run_chip_concentration_backtest(div_snap, holder_lookup, quality_lookup, cfg, start_ym="201901")
        summ = res.summary()
        m_rets = res.equity_curve.resample("ME").last().pct_change().dropna()
        dsr = deflated_sharpe_prob(m_rets, n_trials=n_trials, periods_per_year=12.0)

        top3_syms = tuple(s for s, _ in res.top_winners(3))
        lt3_cagr = None
        if top3_syms:
            lt3_cfg = ChipConcentrationConfig(**{**cfg.__dict__, "exclude_symbols": top3_syms})
            lt3_res = run_chip_concentration_backtest(div_snap, holder_lookup, quality_lookup, lt3_cfg, start_ym="201901")
            lt3_cagr = lt3_res.summary()["cagr_pct"]

        slip3_cfg = ChipConcentrationConfig(**{**cfg.__dict__, "round_trip_slippage": 0.006})
        slip3_res = run_chip_concentration_backtest(div_snap, holder_lookup, quality_lookup, slip3_cfg, start_ym="201901")
        slip3_cagr = slip3_res.summary()["cagr_pct"]

        fee_total = round(res.total_commission + res.total_stamp_duty + res.total_div_tax, 2)
        corr_b1 = _monthly_corr(res.equity_curve, b1_res.nav_series)
        corr_c3 = _monthly_corr(res.equity_curve, c3_res.equity_curve)

        # 预注册门禁：CAGR > 512890 (+12.3%)、MDD > -30%、Leave-Top-3 >= +8.0%、上下半场均正
        passed = bool(
            summ["cagr_pct"] > bench_cagr
            and summ["mdd_pct"] > -30.0
            and (lt3_cagr is not None and lt3_cagr >= 8.0)
            and (summ.get("cagr_2019_2022_pct") or 0.0) > 0.0
            and (summ.get("cagr_2023_2026_pct") or 0.0) > 0.0
        )
        verdict = "PASS_CANDIDATE" if passed else "FAIL_FALSIFIED"

        row = {
            **summ,
            "total_fee": fee_total,
            "commission_yuan": round(res.total_commission, 2),
            "dsr": round(float(dsr), 3),
            "leave_top3_cagr_pct": lt3_cagr,
            "slippage_3x_cagr_pct": slip3_cagr,
            "corr_b1": corr_b1,
            "corr_c3": corr_c3,
            "top3_symbols": list(top3_syms),
            "verdict": verdict,
        }
        rows_out.append(row)
        print(
            f"{cfg.mode:18s} | CAGR={summ['cagr_pct']:+6.2f}% | MDD={summ['mdd_pct']:+6.2f}% | "
            f"Sh={summ['sharpe']:+.2f} | DSR={dsr:.3f} | LT3={lt3_cagr} | 3xSlip={slip3_cagr:+.2f}% | "
            f"Fees=¥{fee_total:,.0f} ({summ['total_trades']}笔) | {verdict}"
        )

    doc = {
        "schema_version": "chip_concentration_audit_v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "window": "2019-01-01 to 2026-12",
        "capital_yuan": 13000.0,
        "benchmark_512890_cagr_pct": round(bench_cagr, 2),
        "n_trials_dsr": n_trials,
        "holder_pit_rows": holder_snap.get("rows"),
        "holder_pit_symbols": holder_snap.get("distinct_symbols"),
        "results": rows_out,
    }
    tmp_j = OUT_JSON.with_name(OUT_JSON.name + ".tmp")
    tmp_j.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_j, OUT_JSON)

    md_lines = [
        "# 股东户数筹码集中度（stk_holdernumber）8 年严苛 PIT 审计报告（2019–2026）",
        "",
        "> 定位：旧对比盘 M_筹码集中度 与质量锚变体的 2019–2026 严格 PIT 回测与证伪档案",
        "> 状态：参考（审计产物，由 scripts/run_chip_concentration_audit.py 自动生成）",
        "> 关联：[quant 交接](../HANDOFF.md)",
        f"> 最近修订：{doc['generated_at'][:10]}",
        "",
        f"- 生成时间：`{doc['generated_at']}` ｜ 统一口径：`¥13,000 + 华泰最低 ¥5 + 印花税 + 差别化红利税 + 0.2% 滑点 + 09:30 零前视开盘闸`",
        f"- PIT 底座：`holder_pit_snapshot.pkl`（`{doc['holder_pit_rows']:,}` 行，`{doc['holder_pit_symbols']}` 只主板标的，严格 `ann_date <= signal_date`）",
        f"- 被动标杆：`512890 红利低波` 同窗口 CAGR **`{bench_cagr:+.2f}%`** ｜ DSR 试验数 `N = {n_trials}`",
        "",
        "| 预注册变体 | CAGR | 最大回撤 | Sharpe | DSR | 2019–22 / 2023–26 | Leave-Top3 | 3×滑点 | 总交易 / 总税费 | Corr(B1/C3) | 裁决 |",
        "| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for r in rows_out:
        p1 = r.get("cagr_2019_2022_pct")
        p2 = r.get("cagr_2023_2026_pct")
        lt3_s = f"{r['leave_top3_cagr_pct']:+.2f}%" if r["leave_top3_cagr_pct"] is not None else "-"
        md_lines.append(
            f"| {r['name']} | {r['cagr_pct']:+.2f}% | {r['mdd_pct']:.2f}% | {r['sharpe']:.2f} | "
            f"{r['dsr']:.3f} | {p1:+.2f}% / {p2:+.2f}% | {lt3_s} | {r['slippage_3x_cagr_pct']:+.2f}% | "
            f"{r['total_trades']}笔 / ¥{r['total_fee']:,.0f} | {r['corr_b1']}/{r['corr_c3']} | **{r['verdict']}** |"
        )
    tmp_m = OUT_MD.with_name(OUT_MD.name + ".tmp")
    tmp_m.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    os.replace(tmp_m, OUT_MD)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
