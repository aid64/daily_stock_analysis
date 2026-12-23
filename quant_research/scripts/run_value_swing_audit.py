# -*- coding: utf-8 -*-
"""价值投资 2.0（V2）与主板基本面锚定波段（SW）8 年严苛 PIT 审计脚本（2019–2026）

预注册纪律（所有策略规则与 5 道 PASS 门槛在运行前锁定，绝不看曲线事后微调参数）：
- 统一实盘口径：¥13,000 + 华泰不免五最低 ¥5 + 真实印花税 + 差别化红利税 + 0.2% 往返滑点 + 100 股整手 + 零前视 09:30 开盘涨跌停闸；
- 5 道硬门槛（全部通过方可记为 PASS）：
  1. 全区间 CAGR > +12.14%（跑赢 512890 红利低波基准）；
  2. Leave-Top-3-Out CAGR > 0%（不靠 3 只暴涨股彩票）；
  3. 2023–2026 后半场 CAGR > 0%（近 4 年未失效）；
  4. 3 倍滑点（往返 0.6%）CAGR > 0%（抗真实散户冲击成本）；
  5. 最大回撤 MDD > -35%（个人实盘可承受）。
- 额外输出：2,000 次 3 月分块自助法 95% CI、多重检验 DSR、与 B1 / C3 / V1-E 月度相关性、
  PASS 策略参数邻域稳健性复检、最新一期主板候选名单。
产出：
- `quant_research/output/value_swing_audit_2019_2026.json`
- `quant_research/output/value_swing_dossier.md`
"""
from __future__ import annotations

import json
import math
import pickle
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.backtest.cross_asset_etf import CrossAssetConfig, run_cross_asset_backtest  # noqa: E402
from quant_research.backtest.experimental_stock_strategies import (  # noqa: E402
    ExperimentalResult,
    ValueConfig,
    prepare_pit_value_records,
    run_value_pit_backtest,
)
from quant_research.backtest.high_dividend_momentum import (  # noqa: E402
    HighDivConfig,
    _build_st_lookup,
    run_high_dividend_backtest,
)
from quant_research.backtest.value_swing_strategies import (  # noqa: E402
    SwingConfig,
    ValueV2Config,
    build_monthly_pit_safe_pool,
    build_pit_buyback_lookup,
    build_pit_quarterly_inflection_lookup,
    build_swing_daily_store,
    run_swing_pit_backtest,
    run_v2_value_backtest,
    select_v2_candidates_pit,
)
from quant_research.core.experiments import count_trials  # noqa: E402
from quant_research.core.overfit_audit import deflated_sharpe  # noqa: E402

OUT_DIR = _QUANT_ROOT / "output"
OUT_JSON = OUT_DIR / "value_swing_audit_2019_2026.json"
OUT_MD = OUT_DIR / "value_swing_dossier.md"

BENCH_512890_CAGR_GATE = 12.14


def _monthly_rets(eq: pd.Series) -> pd.Series:
    if eq.empty:
        return pd.Series(dtype=float)
    return eq.resample("ME").last().pct_change().dropna()


def _monthly_corr(eq: pd.Series, ref_eq: pd.Series) -> Optional[float]:
    m1 = _monthly_rets(eq)
    m2 = _monthly_rets(ref_eq)
    joined = pd.concat([m1, m2], axis=1).dropna()
    if len(joined) < 12:
        return None
    val = float(joined.iloc[:, 0].corr(joined.iloc[:, 1]))
    return round(val, 2) if math.isfinite(val) else None


def _block_bootstrap_ci(
    strat_eq: pd.Series,
    bench_rets: pd.Series,
    n_boot: int = 2000,
    block_len: int = 3,
    seed: int = 20261223,
) -> Dict[str, Any]:
    s_rets = _monthly_rets(strat_eq)
    aligned = pd.concat([s_rets.rename("s"), bench_rets.rename("b")], axis=1, sort=True).dropna()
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


def _evaluate_verdict(
    summary: Dict[str, Any],
    lt3_cagr: Optional[float],
    slip3x_cagr: Optional[float],
    bench_cagr: float,
) -> Tuple[str, List[str]]:
    reasons: List[str] = []
    if summary["cagr_pct"] <= bench_cagr:
        reasons.append(f"CAGR {summary['cagr_pct']:+.2f}% <= 基准512890 {bench_cagr:+.2f}%")
    if lt3_cagr is None or lt3_cagr <= 0.0:
        reasons.append(f"Leave-Top3 {lt3_cagr}% <= 0%")
    c23 = summary.get("cagr_2023_2026_pct")
    if c23 is None or c23 <= 0.0:
        reasons.append(f"2023-2026 {c23}% <= 0%")
    if slip3x_cagr is None or slip3x_cagr <= 0.0:
        reasons.append(f"3x滑点 {slip3x_cagr}% <= 0%")
    if summary["mdd_pct"] <= -35.0:
        reasons.append(f"MDD {summary['mdd_pct']:+.2f}% <= -35%")
    return ("PASS" if not reasons else "FAIL"), reasons


def main() -> int:
    print("加载本地 100% 未截断 PIT 快照与主板逐日复权缓存...")
    div_snap = pickle.load((OUT_DIR / "dividend_pit_snapshot.pkl").open("rb"))
    r5_snap = pickle.load((OUT_DIR / "r5_pit_supplement.pkl").open("rb"))
    val_snap = pickle.load((OUT_DIR / "value_event_pit_snapshot.pkl").open("rb"))
    etf_feeds = pickle.load((OUT_DIR / "feeds_snapshot_v6.pkl").open("rb"))
    daily_df = pd.read_parquet(OUT_DIR / "mainboard_daily_2018_2026.parquet")
    csi300_df = pd.read_parquet(OUT_DIR / "csi300_daily_2018_2026.parquet")

    # 基准参考曲线：512890、B1、C3、V1-E
    div_etf = etf_feeds["512890.SH"].copy()
    div_etf["date"] = pd.to_datetime(div_etf["date"])
    div_etf = div_etf[div_etf["date"] >= "2019-01-01"].set_index("date").sort_index()
    bench_eq = 13000.0 * (div_etf["close"].astype(float) / float(div_etf["close"].iloc[0]))
    bench_rets = _monthly_rets(bench_eq)
    bench_days = max((bench_eq.index[-1] - bench_eq.index[0]).days, 1)
    bench_cagr = round((float(bench_eq.iloc[-1] / bench_eq.iloc[0]) ** (1.0 / (bench_days / 365.25)) - 1.0) * 100.0, 2)

    b1_res = run_cross_asset_backtest(
        etf_feeds,
        CrossAssetConfig(
            lookback=25, top_k=1, min_hold_days=5, buffer_abs=0.10,
            buffer_ratio=0.20, vol_adjust=True, initial_capital=13000.0,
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
    v1e_res = run_value_pit_backtest(
        div_snap, val_snap,
        ValueConfig(
            name="V1-E 深度净现金+6M正动量(季频Top2)", mode="deep_net_cash_trend",
            top_k=2, rebalance_every_months=3, max_pe_ttm=15.0, max_pb=1.5, momentum_months=6,
        ),
        start_ym="201901",
    )

    # 共享 PIT 预处理
    print("1/4 构建严格 PIT 财务、已实施回购、季报拐点与月度基本面安全池...")
    st_lookup = _build_st_lookup(div_snap["namechange"])
    pit_value = prepare_pit_value_records(
        val_snap.get("income_annual") if isinstance(val_snap.get("income_annual"), pd.DataFrame) and not val_snap["income_annual"].empty else div_snap["income_annual"],
        val_snap["balancesheet_annual"],
        val_snap["cashflow_annual"],
        val_snap["fina_quality_annual"],
    )
    buyback_lookup = build_pit_buyback_lookup(val_snap.get("repurchase"))
    q_inf_lookup = build_pit_quarterly_inflection_lookup(r5_snap.get("fina_indicator_quarterly"))
    adj_close_by_sig: List[Dict[str, float]] = []
    for mp in div_snap["month_pairs"]:
        sig_d = mp["signal_date"]
        d_df = div_snap["daily"].get(sig_d)
        a_df = div_snap["adj_factor"].get(sig_d)
        if d_df is None or a_df is None or d_df.empty or a_df.empty:
            adj_close_by_sig.append({})
            continue
        m = d_df[["ts_code", "close"]].merge(a_df[["ts_code", "adj_factor"]], on="ts_code", how="inner")
        adj_close_by_sig.append(dict(zip(m["ts_code"].astype(str), (m["close"] * m["adj_factor"]).astype(float))))
    precomputed = {
        "st_lookup": st_lookup,
        "pit_value": pit_value,
        "buyback_lookup": buyback_lookup,
        "q_inf_lookup": q_inf_lookup,
        "adj_close_by_sig": adj_close_by_sig,
    }
    safe_pool_by_sig = build_monthly_pit_safe_pool(div_snap, val_snap, pit_value=pit_value, st_lookup=st_lookup)
    pool_sizes = [len(v) for k, v in safe_pool_by_sig.items() if k >= "20190101"]
    print(
        f"  已实施回购覆盖 {len(buyback_lookup)} 只主板股；季报拐点覆盖 {len(q_inf_lookup)} 只；"
        f"月度安全池均值 {np.mean(pool_sizes):.0f} 只（范围 {min(pool_sizes)}–{max(pool_sizes)}）"
    )

    # 2. 评测 Family V2（3 个预注册价值 2.0 策略）
    print("2/4 评测 Family V2（价值投资 2.0 预注册 3 组 + Leave-Top3 + 3x滑点）...")
    v2_configs = [
        ValueV2Config(
            name="V2-A 股东总回报+6M趋势(季频Top2)",
            mode="shareholder_yield_trend",
            top_k=2, rebalance_every_months=3, max_pe_ttm=15.0,
            max_debt_to_assets=65.0, min_shareholder_yield=0.04, momentum_months=6,
        ),
        ValueV2Config(
            name="V2-A0 股东总回报纯左侧(对照)",
            mode="shareholder_yield_left",
            top_k=2, rebalance_every_months=3, max_pe_ttm=15.0,
            max_debt_to_assets=65.0, min_shareholder_yield=0.04, momentum_months=0,
        ),
        ValueV2Config(
            name="V2-B 深度低估+单季业绩拐点(双月Top2)",
            mode="deep_value_inflection",
            top_k=2, rebalance_every_months=2, max_pe_ttm=18.0, max_pb=1.5,
            max_debt_to_assets=60.0, min_q_profit_yoy=15.0, min_q_profit_qoq=0.0,
        ),
    ]

    records: List[Dict[str, Any]] = []
    eq_map: Dict[str, pd.Series] = {}

    for cfg in v2_configs:
        res = run_v2_value_backtest(div_snap, val_snap, r5_snap, cfg, start_ym="201901", precomputed=precomputed)
        top3 = tuple(s for s, _ in res.top_winners(3))
        lt3_cagr = None
        if top3:
            lt3_res = run_v2_value_backtest(
                div_snap, val_snap, r5_snap,
                ValueV2Config(**{**cfg.__dict__, "exclude_symbols": top3}),
                start_ym="201901", precomputed=precomputed,
            )
            lt3_cagr = lt3_res.summary()["cagr_pct"]
        slip3_res = run_v2_value_backtest(
            div_snap, val_snap, r5_snap,
            ValueV2Config(**{**cfg.__dict__, "slippage_bps": 30.0}),
            start_ym="201901", precomputed=precomputed,
        )
        slip3_cagr = slip3_res.summary()["cagr_pct"]
        s = res.summary()
        verdict, reasons = _evaluate_verdict(s, lt3_cagr, slip3_cagr, bench_cagr)
        eq_map[cfg.name] = res.equity_curve
        rec = {
            "family": "V2 价值2.0",
            **s,
            "leave_top3_cagr_pct": lt3_cagr,
            "slippage_3x_cagr_pct": slip3_cagr,
            "corr_b1": _monthly_corr(res.equity_curve, b1_res.nav_series),
            "corr_c3": _monthly_corr(res.equity_curve, c3_res.equity_curve),
            "corr_v1e": _monthly_corr(res.equity_curve, v1e_res.equity_curve),
            "verdict": verdict,
            "fail_reasons": reasons,
            "_cfg": cfg,
            "_kind": "v2",
        }
        records.append(rec)
        print(
            f"  [{verdict}] {cfg.name:30s} CAGR={s['cagr_pct']:+6.2f}% MDD={s['mdd_pct']:+6.2f}% "
            f"Sh={s['sharpe']:+.2f} LT3={lt3_cagr} 3x={slip3_cagr} tr={s['total_trades']}"
        )

    # 3. 预处理主板波段日频矩阵 & 评测 Family SW（4 个预注册主板波段策略）
    print("3/4 预处理主板逐日波段指标矩阵 (RSI2 / MA5-60 / ATR14 / 市场宽度)...")
    store = build_swing_daily_store(daily_df, csi300_df)
    b_vals = [v for k, v in store["breadth_ma20"].items() if k >= "20190101"]
    panic_days_12 = sum(1 for v in b_vals if v < 0.12)
    panic_days_15 = sum(1 for v in b_vals if v < 0.15)
    print(f"  2019–2026 主板市场宽度统计：总交易日={len(b_vals)}，宽度<12%={panic_days_12}日，宽度<15%={panic_days_15}日")

    print("4/4 评测 Family SW（主板基本面锚定波段 4 组预注册 + Leave-Top3 + 3x滑点）...")
    sw_configs = [
        SwingConfig(
            name="SW-A 基本面趋势回踩RSI2(Top2)",
            mode="pullback_rsi2", top_k=2, regime_ma="ma60",
            entry_rsi2_max=15.0, entry_ret5d_max=-0.02, exit_rsi2_min=75.0,
            hard_stop_pct=0.08, max_hold_days=20, min_hold_for_tp=2,
        ),
        SwingConfig(
            name="SW-B1 市场宽度极恐慌左侧抄底(Top2)",
            mode="breadth_panic_left", top_k=2,
            panic_breadth_threshold=0.12, exit_breadth_recovery=0.45,
            hard_stop_pct=0.10, max_hold_days=15, min_hold_for_tp=2,
        ),
        SwingConfig(
            name="SW-B2 市场宽度恐慌右拐确认(Top2)",
            mode="breadth_panic_turn", top_k=2,
            turn_breadth_floor=0.15, turn_breadth_rebound=0.03, exit_breadth_recovery=0.45,
            hard_stop_pct=0.10, max_hold_days=15, min_hold_for_tp=2,
        ),
        SwingConfig(
            name="SW-C 净现金高息双周敏捷波段(Top2+止损)",
            mode="biweekly_valmom_swing", top_k=2,
            rebalance_every_days=10, rebalance_buffer_rank=2,
            hard_stop_pct=0.08, trailing_atr_mult=2.5, max_hold_days=0,
        ),
    ]

    for cfg in sw_configs:
        res = run_swing_pit_backtest(store, div_snap, safe_pool_by_sig, cfg, start_date="20190101", st_lookup=st_lookup)
        top3 = tuple(s for s, _ in res.top_winners(3))
        lt3_cagr = None
        if top3:
            lt3_res = run_swing_pit_backtest(
                store, div_snap, safe_pool_by_sig,
                SwingConfig(**{**cfg.__dict__, "exclude_symbols": top3}),
                start_date="20190101", st_lookup=st_lookup,
            )
            lt3_cagr = lt3_res.summary()["cagr_pct"]
        slip3_res = run_swing_pit_backtest(
            store, div_snap, safe_pool_by_sig,
            SwingConfig(**{**cfg.__dict__, "slippage_bps": 30.0}),
            start_date="20190101", st_lookup=st_lookup,
        )
        slip3_cagr = slip3_res.summary()["cagr_pct"]
        s = res.summary()
        verdict, reasons = _evaluate_verdict(s, lt3_cagr, slip3_cagr, bench_cagr)
        eq_map[cfg.name] = res.equity_curve
        rec = {
            "family": "SW 主板波段",
            **s,
            "leave_top3_cagr_pct": lt3_cagr,
            "slippage_3x_cagr_pct": slip3_cagr,
            "corr_b1": _monthly_corr(res.equity_curve, b1_res.nav_series),
            "corr_c3": _monthly_corr(res.equity_curve, c3_res.equity_curve),
            "corr_v1e": _monthly_corr(res.equity_curve, v1e_res.equity_curve),
            "verdict": verdict,
            "fail_reasons": reasons,
            "_cfg": cfg,
            "_kind": "sw",
        }
        records.append(rec)
        print(
            f"  [{verdict}] {cfg.name:30s} CAGR={s['cagr_pct']:+6.2f}% MDD={s['mdd_pct']:+6.2f}% "
            f"Sh={s['sharpe']:+.2f} LT3={lt3_cagr} 3x={slip3_cagr} tr={s['total_trades']} win={s['win_rate_pct']}%"
        )

    # 统一计算月度 DSR（诚实计入既有试验数 + 本批次 7 项）与 2,000x Block Bootstrap 95% CI
    prior_trials = count_trials(status="completed")
    honest_n_trials = max(prior_trials + len(records), 20)
    monthly_non_ann_sharpes: List[float] = []
    monthly_stats_by_name: Dict[str, Tuple[float, int, float, float]] = {}
    for rec in records:
        mr = _monthly_rets(eq_map[rec["name"]])
        if len(mr) >= 12 and float(mr.std(ddof=1)) > 0:
            sr_m = float(mr.mean() / mr.std(ddof=1))
            sk = float(mr.skew()) if math.isfinite(float(mr.skew())) else 0.0
            ku = float(mr.kurt()) if math.isfinite(float(mr.kurt())) else 0.0
            monthly_non_ann_sharpes.append(sr_m)
            monthly_stats_by_name[rec["name"]] = (sr_m, len(mr), sk, ku)
    sr_var = float(np.var(monthly_non_ann_sharpes, ddof=1)) if len(monthly_non_ann_sharpes) >= 2 else 0.04
    sr_var = max(sr_var, 0.01)

    neighborhood_checks: Dict[str, List[Dict[str, Any]]] = {}
    for rec in records:
        name = rec["name"]
        st = monthly_stats_by_name.get(name)
        if st is not None:
            sr_m, n_m, sk, ku = st
            rec["dsr"] = round(deflated_sharpe(sr_m, n_m, honest_n_trials, sr_var, sk, ku), 3)
        else:
            rec["dsr"] = 0.0
        rec["bootstrap_95ci"] = _block_bootstrap_ci(eq_map[name], bench_rets, n_boot=2000, block_len=3)

        # 对 PASS 策略自动追加邻域参数稳健性复检（不改主配置，仅检验是否孤岛过拟合）
        if rec["verdict"] == "PASS":
            nb_rows: List[Dict[str, Any]] = []
            cfg = rec["_cfg"]
            if rec["_kind"] == "v2":
                if cfg.mode == "shareholder_yield_trend":
                    variants = [
                        ("rebal=2M", ValueV2Config(**{**cfg.__dict__, "rebalance_every_months": 2})),
                        ("rebal=6M", ValueV2Config(**{**cfg.__dict__, "rebalance_every_months": 6})),
                        ("mom=9M", ValueV2Config(**{**cfg.__dict__, "momentum_months": 9})),
                        ("min_sy=3%", ValueV2Config(**{**cfg.__dict__, "min_shareholder_yield": 0.03})),
                    ]
                elif cfg.mode == "shareholder_yield_left":
                    variants = [
                        ("rebal=2M", ValueV2Config(**{**cfg.__dict__, "rebalance_every_months": 2})),
                        ("rebal=6M", ValueV2Config(**{**cfg.__dict__, "rebalance_every_months": 6})),
                        ("min_sy=3%", ValueV2Config(**{**cfg.__dict__, "min_shareholder_yield": 0.03})),
                    ]
                else:
                    variants = [
                        ("rebal=3M", ValueV2Config(**{**cfg.__dict__, "rebalance_every_months": 3})),
                        ("yoy>=20%", ValueV2Config(**{**cfg.__dict__, "min_q_profit_yoy": 20.0})),
                        ("max_pb=1.8", ValueV2Config(**{**cfg.__dict__, "max_pb": 1.8})),
                    ]
                for vlabel, vcfg in variants:
                    vr = run_v2_value_backtest(div_snap, val_snap, r5_snap, vcfg, start_ym="201901", precomputed=precomputed)
                    vs = vr.summary()
                    nb_rows.append({"variant": vlabel, "cagr_pct": vs["cagr_pct"], "mdd_pct": vs["mdd_pct"], "sharpe": vs["sharpe"]})
            else:
                if cfg.mode == "pullback_rsi2":
                    variants = [
                        ("rsi2<=10", SwingConfig(**{**cfg.__dict__, "entry_rsi2_max": 10.0})),
                        ("rsi2<=20", SwingConfig(**{**cfg.__dict__, "entry_rsi2_max": 20.0})),
                        ("max_hold=15d", SwingConfig(**{**cfg.__dict__, "max_hold_days": 15})),
                    ]
                elif cfg.mode == "breadth_panic_left":
                    variants = [
                        ("breadth<10%", SwingConfig(**{**cfg.__dict__, "panic_breadth_threshold": 0.10})),
                        ("breadth<15%", SwingConfig(**{**cfg.__dict__, "panic_breadth_threshold": 0.15})),
                    ]
                elif cfg.mode == "breadth_panic_turn":
                    variants = [
                        ("floor<12%", SwingConfig(**{**cfg.__dict__, "turn_breadth_floor": 0.12})),
                        ("rebound+2pp", SwingConfig(**{**cfg.__dict__, "turn_breadth_rebound": 0.02})),
                    ]
                else:
                    variants = [
                        ("rebal=15d", SwingConfig(**{**cfg.__dict__, "rebalance_every_days": 15})),
                        ("rebal=20d", SwingConfig(**{**cfg.__dict__, "rebalance_every_days": 20})),
                    ]
                for vlabel, vcfg in variants:
                    vr = run_swing_pit_backtest(store, div_snap, safe_pool_by_sig, vcfg, start_date="20190101", st_lookup=st_lookup)
                    vs = vr.summary()
                    nb_rows.append({"variant": vlabel, "cagr_pct": vs["cagr_pct"], "mdd_pct": vs["mdd_pct"], "sharpe": vs["sharpe"]})
            neighborhood_checks[name] = nb_rows

    # 最新一期 V2 价值 2.0 候选快照
    latest_mp = div_snap["month_pairs"][-1]
    latest_sig_d = latest_mp["signal_date"]
    sb = div_snap["stock_basic"]
    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    ind_map = dict(zip(sb["ts_code"].astype(str), sb.get("industry", pd.Series([""] * len(sb))).astype(str)))
    ld_map = dict(zip(sb["ts_code"].astype(str), sb.get("list_date", pd.Series([""] * len(sb))).astype(str)))
    sig_daily = div_snap["daily"].get(latest_sig_d)
    amt_map = (
        dict(zip(sig_daily["ts_code"].astype(str), sig_daily["amount"].astype(float)))
        if sig_daily is not None and not sig_daily.empty else None
    )
    latest_v2_pools: Dict[str, List[Dict[str, Any]]] = {}
    last_idx = len(div_snap["month_pairs"]) - 1
    for cfg in v2_configs:
        prev_idx = max(0, last_idx - cfg.momentum_months)
        cands = select_v2_candidates_pit(
            latest_sig_d, div_snap["daily_basic"][latest_sig_d],
            adj_close_by_sig[last_idx], adj_close_by_sig[prev_idx],
            pit_value, buyback_lookup, q_inf_lookup, st_lookup,
            name_map, ind_map, ld_map, cfg, daily_amount_qian=amt_map,
        )
        latest_v2_pools[cfg.name] = [
            {
                "symbol": c["ts_code"],
                "name": name_map.get(c["ts_code"], ""),
                "industry": c.get("industry", ""),
                "close": round(float(c["close"]), 2),
                "pe_ttm": round(float(c["pe_ttm"]), 1),
                "pb": round(float(c["pb"]), 2),
                "metric": (
                    f"股东回报{c['shareholder_yield_pct']:.1f}%(息{c['dv_yield_pct']:.1f}%+购{c['buyback_yield_pct']:.1f}%)"
                    if "shareholder_yield_pct" in c
                    else f"单季净利YoY {c['q_profit_yoy']:+.0f}% / QoQ {c['q_profit_qoq']:+.0f}%"
                ),
            }
            for c in cands[:6]
        ]

    # 清理内部对象后序列化
    clean_records = [{k: v for k, v in r.items() if not k.startswith("_")} for r in records]
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "capital": 13000.0,
        "bench_512890_cagr_pct": bench_cagr,
        "honest_n_trials_for_dsr": honest_n_trials,
        "safe_pool_avg_count": round(float(np.mean(pool_sizes)), 1),
        "breadth_panic_days_lt12pct": panic_days_12,
        "breadth_panic_days_lt15pct": panic_days_15,
        "latest_signal_date": latest_sig_d,
        "references": {
            "C3_HighDiv9M_Top2": c3_res.summary(),
            "V1-E_DeepNetCash6M_Top2": v1e_res.summary(),
        },
        "strategies": clean_records,
        "neighborhood_checks": neighborhood_checks,
        "latest_v2_candidates": latest_v2_pools,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 写出严格符合 DOCUMENTATION-STANDARD 4 行元信息头的 Markdown 报告
    lines = [
        "# 价值投资 2.0（V2）与主板基本面锚定波段（SW）8 年 PIT 审计档案（2019–2026）",
        "",
        f"> 定位：预注册 V2 价值投资与 SW 主板基本面锚定波段策略 8 年严苛 PIT 回测、对抗证伪与归因审计简报（自动生成于 {payload['generated_at']}）",
        "> 状态：参考（自动生成）",
        "> 关联：[quant 交接](../HANDOFF.md)、[实验观察轨纯个股档案](experimental_stock_dossier.md)、[文档编写规范](../../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)",
        f"> 最近修订：{payload['generated_at'][:10]}",
        "",
        f"统一口径：¥13,000 + 华泰最低 ¥5 + 真实印花税 + 差别化红利税 + 0.2% 滑点 + 100 股整手 + 零前视开盘涨跌停闸；"
        f"512890 基准年化 `{bench_cagr:+.2f}%`；DSR 诚实试验数 `N={honest_n_trials}`；月度基本面安全池均宽 `{payload['safe_pool_avg_count']}` 只。",
        "",
        "| 判定 | 家族 | 策略 | CAGR | MDD | Sharpe | DSR | 19–22 / 23–26 | Leave-Top3 | 3×滑点 | 胜率 / 盈亏比 | 交易数 / 费税(¥) | 持仓占比 | 相关(B1/C3/V1E) |",
        "| :---: | --- | --- | ---: | ---: | ---: | ---: | :---: | ---: | ---: | :---: | :---: | ---: | :---: |",
    ]
    for r in clean_records:
        lt3_s = f"{r['leave_top3_cagr_pct']:+.2f}%" if r["leave_top3_cagr_pct"] is not None else "—"
        s3_s = f"{r['slippage_3x_cagr_pct']:+.2f}%" if r["slippage_3x_cagr_pct"] is not None else "—"
        sub_s = f"{r['cagr_2019_2022_pct']:+.1f}% / {r['cagr_2023_2026_pct']:+.1f}%"
        corr_s = f"{r['corr_b1']} / {r['corr_c3']} / {r['corr_v1e']}"
        lines.append(
            f"| **{r['verdict']}** | {r['family']} | {r['name']} | `{r['cagr_pct']:+.2f}%` | `{r['mdd_pct']:+.2f}%` | "
            f"{r['sharpe']:+.2f} | {r['dsr']:.2f} | {sub_s} | `{lt3_s}` | `{s3_s}` | "
            f"{r['win_rate_pct']:.1f}% / {r['payoff_ratio']:.2f} | {r['total_trades']} / ¥{r['total_fee']:.0f} | "
            f"{r['time_in_market_pct']:.0f}% | {corr_s} |"
        )

    lines.append("\n## 归因、Block Bootstrap 95% CI 与淘汰原因\n")
    for r in clean_records:
        bb = r.get("bootstrap_95ci") or {}
        ci_txt = (
            f"Bootstrap CAGR 95%CI `{bb['cagr_ci95_pct']}%` / 胜512890概率 `{bb['prob_beat_512890']:.1%}`"
            if bb else "Bootstrap —"
        )
        fail_txt = "全部 5 道门槛通过" if not r["fail_reasons"] else "；".join(r["fail_reasons"])
        lines.append(
            f"- **{r['name']}（{r['verdict']}）**：{ci_txt}；最长连亏 `{r['max_consec_losses']}` 笔，均持 `{r['avg_hold_days']:.1f}` 日，"
            f"离场归因 `{r['exit_attribution']}`，前 3 盈利股 `{r['top3_winners']}`；判定依据：{fail_txt}。"
        )

    if neighborhood_checks:
        lines.append("\n## PASS 策略参数邻域稳健性复检\n")
        for k, rows in neighborhood_checks.items():
            txt = " | ".join(f"{x['variant']}: CAGR `{x['cagr_pct']:+.2f}%` MDD `{x['mdd_pct']:+.2f}%` Sh `{x['sharpe']:+.2f}`" for x in rows)
            lines.append(f"- **{k}**：{txt}")

    lines.append(f"\n## 最新一期（{latest_sig_d}）V2 价值 2.0 候选池 Top-6\n")
    for k, lst in latest_v2_pools.items():
        s_txt = "、".join(
            f"{c['name']}({c['symbol']}/{c['industry']} PE={c['pe_ttm']} PB={c['pb']} {c['metric']})"
            for c in lst
        ) or "无满足条件标的"
        lines.append(f"- **{k}**：{s_txt}")

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved {OUT_JSON} & {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
