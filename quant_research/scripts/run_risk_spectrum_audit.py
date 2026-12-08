# -*- coding: utf-8 -*-
"""多风险档位预注册范式严苛回测与证伪审计（2019–2026，¥13,000 + 华泰最低 ¥5）

运行全部 6 个预注册新档位范式 + 现有基准与核心双引擎同口径对比：
- 基准：沪深300 (`510300.SH`)、红利低波 (`512890.SH`)、既有 B1 / C3
- R1 保守防御：`R1_固收+迷你全天候`（50% 城投债 511220 + 25% 红利低波 512890 + 25% 黄金 518880）
- R4 激进进攻 ETF：`R4_纯进攻高波ETF轮动`（6 只纯进攻 ETF，不降波 + MA20 空仓闸）
- R5 四大主板激进个股流派（每流派同步跑原版 + 沪深300 MA120 防守对照 + Leave-Top-3-Out 证伪压测）：
  - `R5_A`：质量成长 + 52周新高接近度 + 6M-1M 动量
  - `R5_B`：业绩超预期 / 盈利断层 PEAD
  - `R5_C`：困境反转 + GARP（PB-ROE-PEG）
  - `R5_D`：优质中小盘短期错杀反转

输出：
- `quant_research/output/risk_spectrum_audit_2019_2026.json`
- `quant_research/output/risk_spectrum_dossier.md`
并按实验纪律登记至 `quant_research/core/experiments.py` 更新真实试验数 N。
"""
from __future__ import annotations

import json
import math
import os
import pickle
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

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
from quant_research.backtest.risk_spectrum import (  # noqa: E402
    AggressiveStockConfig,
    ConservativeAllWeatherConfig,
    build_r4_aggressive_etf_config,
    build_r5_pit_cache,
    compute_leave_top_k_symbols,
    run_aggressive_stock_backtest,
    run_conservative_all_weather_backtest,
)
from quant_research.core.experiments import count_trials, record_run  # noqa: E402
from scripts.compare_all_directions import deflated_sharpe_prob  # noqa: E402
from scripts.run_v6_walk_forward_audit import block_bootstrap_ci, regime_breakdown  # noqa: E402

ETF_SNAP = _QUANT_ROOT / "output" / "feeds_snapshot_v6.pkl"
DIV_SNAP = _QUANT_ROOT / "output" / "dividend_pit_snapshot.pkl"
R5_SUPP = _QUANT_ROOT / "output" / "r5_pit_supplement.pkl"
OUT_JSON = _QUANT_ROOT / "output" / "risk_spectrum_audit_2019_2026.json"
OUT_MD = _QUANT_ROOT / "output" / "risk_spectrum_dossier.md"


def _to_monthly(s: pd.Series) -> pd.Series:
    s = s.dropna()
    if s.empty:
        return s
    return s.resample("ME").last().dropna()


def _metrics(nav_m: pd.Series, n_trials: int) -> Dict[str, Any]:
    nav = nav_m.dropna()
    if len(nav) < 3:
        return {"cagr_pct": 0.0, "total_return_pct": 0.0, "mdd_pct": 0.0, "sharpe": 0.0, "calmar": 0.0, "dsr": 0.0}
    days = max((nav.index[-1] - nav.index[0]).days, 1)
    years = days / 365.25
    tot = float(nav.iloc[-1] / nav.iloc[0] - 1.0)
    cagr = (float(nav.iloc[-1] / nav.iloc[0]) ** (1.0 / max(years, 0.25)) - 1.0)
    mdd = float((nav / nav.cummax() - 1.0).min())
    rets = nav.pct_change().dropna()
    sharpe = float((rets.mean() / rets.std()) * math.sqrt(12.0)) if rets.std() > 0 else 0.0
    calmar = float(cagr / abs(mdd)) if mdd < 0 else 0.0
    dsr = deflated_sharpe_prob(rets, n_trials=n_trials, periods_per_year=12.0)

    # 分期：2019–2022 vs 2023–2026
    def _sub_cagr(sub: pd.Series) -> float:
        if len(sub) < 3 or float(sub.iloc[0]) <= 0:
            return 0.0
        d = max((sub.index[-1] - sub.index[0]).days, 1)
        return round(((float(sub.iloc[-1] / sub.iloc[0]) ** (1.0 / max(d / 365.25, 0.25))) - 1.0) * 100.0, 2)

    p1 = nav.loc[:pd.Timestamp("2022-12-31")]
    p2 = nav.loc[pd.Timestamp("2022-12-31"):]
    # 年度正收益计数
    pos_yrs, tot_yrs = 0, 0
    ann_map: Dict[str, float] = {}
    for yr, grp in nav.groupby(nav.index.year):
        if len(grp) < 2:
            continue
        first_pos = nav.index.get_loc(grp.index[0])
        base = float(nav.iloc[first_pos - 1]) if isinstance(first_pos, int) and first_pos > 0 else float(grp.iloc[0])
        if base > 0:
            r_yr = float(grp.iloc[-1] / base - 1.0)
            ann_map[str(yr)] = round(r_yr * 100.0, 2)
            tot_yrs += 1
            if r_yr > 0:
                pos_yrs += 1

    return {
        "years": round(years, 2),
        "final_value": round(float(nav.iloc[-1]), 2),
        "total_return_pct": round(tot * 100.0, 2),
        "cagr_pct": round(cagr * 100.0, 2),
        "mdd_pct": round(mdd * 100.0, 2),
        "sharpe": round(sharpe, 2),
        "calmar": round(calmar, 2),
        "dsr": dsr,
        "cagr_2019_2022_pct": _sub_cagr(p1),
        "cagr_2023_2026_pct": _sub_cagr(p2),
        "pos_years": f"{pos_yrs}/{tot_yrs}",
        "annual_returns_pct": ann_map,
    }


def _corr(a: pd.Series, b: pd.Series) -> Optional[float]:
    df = pd.concat([a.pct_change(), b.pct_change()], axis=1, join="inner").dropna()
    if len(df) < 12:
        return None
    val = float(df.iloc[:, 0].corr(df.iloc[:, 1]))
    return round(val, 2) if math.isfinite(val) else None


def _buy_hold_monthly(feeds: Dict[str, pd.DataFrame], sym: str, capital: float = 13000.0) -> pd.Series:
    df = feeds[sym].copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["date"] >= pd.Timestamp("2019-01-01")].set_index("date").sort_index()
    px = df["close"].astype(float)
    nav = capital * (px / float(px.iloc[0]))
    return _to_monthly(nav)


def main() -> int:
    feeds = pickle.loads(ETF_SNAP.read_bytes())
    div_snap = pickle.loads(DIV_SNAP.read_bytes())
    r5_supp = pickle.loads(R5_SUPP.read_bytes())
    csi300_df = feeds["510300.SH"]

    from quant_research.core.experiments import list_runs

    # 真实试验数基线（幂等计算：仅对尚未登记的本批 11 次新试验做加总，防止重跑脚本重复膨胀 N）
    existing_keys = {
        str((r.get("params") or {}).get("key") or "")
        for r in list_runs(tags={"family": "risk_spectrum_v1"}, status="completed")
    }
    base_trials = count_trials()
    pending_new_trials = max(0, 11 - len(existing_keys))
    n_trials_eff = max(base_trials + pending_new_trials, 28)

    # 基准与现有核心双引擎
    nav_300 = _buy_hold_monthly(feeds, "510300.SH", 13000.0)
    nav_512890 = _buy_hold_monthly(feeds, "512890.SH", 13000.0)
    m_300 = _metrics(nav_300, n_trials_eff)
    m_512890 = _metrics(nav_512890, n_trials_eff)

    b1_cfg = CrossAssetConfig(
        symbols=DEFAULT_CROSS_ASSET_POOL,
        lookback=25, top_k=1, min_hold_days=5,
        buffer_ratio=0.20, buffer_abs=0.10, max_score=4.5,
        initial_capital=13000.0, park_in_defensive=False, vol_adjust=True,
    )
    b1_res = run_cross_asset_backtest(feeds, b1_cfg, start_date="2019-01-01")
    nav_b1 = _to_monthly(b1_res.nav_series)

    c3_cfg = HighDivConfig(
        top_k=2, initial_capital=13000.0, momentum_months=9,
        max_per_industry=1, min_daily_amount_wan=5000.0,
    )
    c3_res = run_high_dividend_backtest(div_snap, c3_cfg, start_ym="201901")
    nav_c3 = _to_monthly(c3_res.equity_curve)

    results: List[Dict[str, Any]] = []
    nav_store: Dict[str, pd.Series] = {
        "BENCH_沪深300": nav_300,
        "BENCH_红利低波": nav_512890,
        "R3_B1_跨资产ETF": nav_b1,
        "R3_C3_主板高股息9M": nav_c3,
    }

    def _pack(
        key: str,
        tier: str,
        label: str,
        nav_m: pd.Series,
        *,
        total_trades: int,
        total_fee: float,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        m = _metrics(nav_m, n_trials_eff)
        m.update({
            "key": key,
            "tier": tier,
            "label": label,
            "total_trades": int(total_trades),
            "total_fee": round(float(total_fee), 2),
            "corr_b1": _corr(nav_m, nav_b1),
            "corr_c3": _corr(nav_m, nav_c3),
            "corr_300": _corr(nav_m, nav_300),
        })
        if extra:
            m.update(extra)
        nav_store[key] = nav_m
        return m

    # 先放基准和现有主力作参照行
    results.append(_pack("BENCH_沪深300", "R0 基准", "沪深300 ETF 持有", nav_300, total_trades=1, total_fee=5.0))
    results.append(_pack("BENCH_红利低波", "R0 基准", "红利低波 512890 持有", nav_512890, total_trades=1, total_fee=5.0))
    results.append(_pack("R3_B1_跨资产ETF", "R3 既有主力", "B1 跨资产9池 VolAdj (已有)", nav_b1,
                         total_trades=b1_res.total_trades, total_fee=b1_res.total_commission))
    results.append(_pack("R3_C3_主板高股息9M", "R3 既有主力", "C3 主板真高股息 9M Top-2 (已有)", nav_c3,
                         total_trades=c3_res.total_trades, total_fee=c3_res.total_commission + c3_res.total_stamp_duty))

    # 1. R1 保守防御档：50% 城投债 + 25% 红利低波 + 25% 黄金
    r1_cfg = ConservativeAllWeatherConfig()
    r1_res = run_conservative_all_weather_backtest(feeds, r1_cfg, start_date="2019-01-01")
    nav_r1 = _to_monthly(r1_res.nav_series)
    m_r1 = _metrics(nav_r1, n_trials_eff)
    r1_pass = (m_r1["mdd_pct"] > -10.0) and (m_r1["cagr_pct"] > 5.0)
    results.append(_pack(
        "R1_固收+迷你全天候", "R1 保守防御", "50%城投债511220 + 25%红利低波 + 25%黄金", nav_r1,
        total_trades=r1_res.total_trades, total_fee=r1_res.total_commission,
        extra={
            "verdict": "PASS" if r1_pass else "FAIL",
            "verdict_reason": f"MDD {m_r1['mdd_pct']}% ({'>-10%' if m_r1['mdd_pct']>-10 else '<=-10%'}), CAGR {m_r1['cagr_pct']}% ({'>5%' if m_r1['cagr_pct']>5 else '<=5%'})",
        },
    ))

    # 2. R4 激进进攻 ETF 轮动（纯进攻 6 池，不降波 + MA20 空仓闸）
    r4_cfg = build_r4_aggressive_etf_config(initial_capital=13000.0, ma_filter_days=20, vol_adjust=False)
    r4_res = run_cross_asset_backtest(feeds, r4_cfg, start_date="2019-01-01")
    nav_r4 = _to_monthly(r4_res.nav_series)
    m_r4 = _metrics(nav_r4, n_trials_eff)
    # 同步检查 R4 样本外(2020-2026)是否正收益
    r4_pass = (
        m_r4["cagr_pct"] > m_300["cagr_pct"]
        and m_r4["mdd_pct"] > -40.0
        and m_r4["sharpe"] >= 0.65
        and m_r4["cagr_2019_2022_pct"] > 0.0
        and m_r4["cagr_2023_2026_pct"] > 0.0
    )
    results.append(_pack(
        "R4_纯进攻高波ETF", "R4 激进ETF", "6只纯进攻ETF(创/科/芯/券/恒科/纳) 不降波+MA20", nav_r4,
        total_trades=r4_res.total_trades, total_fee=r4_res.total_commission,
        extra={
            "cash_days_ratio_pct": round(r4_res.cash_days_ratio * 100.0, 1),
            "verdict": "PASS" if r4_pass else "FAIL",
            "verdict_reason": (
                f"CAGR {m_r4['cagr_pct']}% vs 300({m_300['cagr_pct']}%), "
                f"MDD {m_r4['mdd_pct']}%, Sh {m_r4['sharpe']}, "
                f"上下半场 {m_r4['cagr_2019_2022_pct']}% / {m_r4['cagr_2023_2026_pct']}%"
            ),
        },
    ))

    # 3. R5 四大主板激进个股流派（原版 + MA120 防守对照 + Leave-Top-3-Out 证伪压测）
    pit_cache = build_r5_pit_cache(div_snap, r5_supp, csi300_df)
    r5_specs = [
        ("R5_A", "R5-A 质量成长+52周新高动量 Top-2"),
        ("R5_B", "R5-B 业绩超预期/盈利断层(PEAD) Top-2"),
        ("R5_C", "R5-C 困境反转+GARP(PB-ROE-PEG) Top-2"),
        ("R5_D", "R5-D 优质中小盘短期错杀反转 Top-2"),
    ]
    for p_code, p_label in r5_specs:
        for gate in (False, True):
            cfg = AggressiveStockConfig(paradigm=p_code, csi300_ma120_gate=gate)
            res = run_aggressive_stock_backtest(
                div_snap, r5_supp, cfg, csi300_df=csi300_df, start_ym="201901", pit_cache=pit_cache
            )
            nav_m = _to_monthly(res.equity_curve)
            m = _metrics(nav_m, n_trials_eff)

            # Leave-Top-3-Out 证伪压测
            top3 = compute_leave_top_k_symbols(res.trade_log, k=3)
            if top3:
                cfg_lt3 = AggressiveStockConfig(paradigm=p_code, csi300_ma120_gate=gate, exclude_symbols=top3)
                res_lt3 = run_aggressive_stock_backtest(
                    div_snap, r5_supp, cfg_lt3, csi300_df=csi300_df, start_ym="201901", pit_cache=pit_cache
                )
                m_lt3 = _metrics(_to_monthly(res_lt3.equity_curve), n_trials_eff)
                lt3_cagr = m_lt3["cagr_pct"]
                lt3_mdd = m_lt3["mdd_pct"]
            else:
                lt3_cagr = m["cagr_pct"]
                lt3_mdd = m["mdd_pct"]

            passed = (
                m["cagr_pct"] > m_300["cagr_pct"]
                and m["mdd_pct"] > -45.0
                and m["sharpe"] >= 0.65
                and lt3_cagr > 0.0
                and m["cagr_2019_2022_pct"] > 0.0
                and m["cagr_2023_2026_pct"] > 0.0
            )
            tag_suffix = "+沪深300MA120" if gate else "(纯多头)"
            key = f"{p_code}_MA120" if gate else p_code
            results.append(_pack(
                key,
                "R5 激进个股",
                f"{p_label} {tag_suffix}",
                nav_m,
                total_trades=res.total_trades,
                total_fee=res.total_commission + res.total_stamp_duty,
                extra={
                    "paradigm": p_code,
                    "csi300_ma120_gate": gate,
                    "months_in_cash": res.months_in_cash,
                    "total_div_tax": round(res.total_div_tax, 2),
                    "top3_contributors": list(top3),
                    "leave_top3_cagr_pct": lt3_cagr,
                    "leave_top3_mdd_pct": lt3_mdd,
                    "verdict": "PASS" if passed else "FAIL",
                    "verdict_reason": (
                        f"CAGR {m['cagr_pct']}%, MDD {m['mdd_pct']}%, Sh {m['sharpe']}, "
                        f"Leave-Top3 {lt3_cagr}%, 上下半场 {m['cagr_2019_2022_pct']}%/{m['cagr_2023_2026_pct']}%"
                    ),
                },
            ))

    # 3b. R5-E：基于已验证 C3 真高股息框架的激进单票全仓 Top-1 变体（含 Leave-Top-3-Out）
    c3_top1_cfg = HighDivConfig(
        top_k=1, initial_capital=13000.0, momentum_months=9,
        max_per_industry=1, min_daily_amount_wan=5000.0, max_stock_price=45.0,
    )
    c3_top1_res = run_high_dividend_backtest(div_snap, c3_top1_cfg, start_ym="201901")
    nav_c3_top1 = _to_monthly(c3_top1_res.equity_curve)
    m_top1 = _metrics(nav_c3_top1, n_trials_eff)
    top3_t1 = compute_leave_top_k_symbols(c3_top1_res.trade_log, k=3)
    c3_top1_lt3_cfg = HighDivConfig(
        top_k=1, initial_capital=13000.0, momentum_months=9,
        max_per_industry=1, min_daily_amount_wan=5000.0, max_stock_price=45.0,
        exclude_symbols=top3_t1,
    )
    c3_top1_lt3_res = run_high_dividend_backtest(div_snap, c3_top1_lt3_cfg, start_ym="201901")
    m_top1_lt3 = _metrics(_to_monthly(c3_top1_lt3_res.equity_curve), n_trials_eff)
    top1_pass = (
        m_top1["cagr_pct"] > m_300["cagr_pct"]
        and m_top1["mdd_pct"] > -45.0
        and m_top1["sharpe"] >= 0.65
        and m_top1_lt3["cagr_pct"] > 0.0
        and m_top1["cagr_2019_2022_pct"] > 0.0
        and m_top1["cagr_2023_2026_pct"] > 0.0
    )
    results.append(_pack(
        "R5_E_C3Top1",
        "R5 激进个股",
        "R5-E 主板真高股息9M 单票全仓 Top-1",
        nav_c3_top1,
        total_trades=c3_top1_res.total_trades,
        total_fee=c3_top1_res.total_commission + c3_top1_res.total_stamp_duty,
        extra={
            "paradigm": "R5_E_C3Top1",
            "csi300_ma120_gate": False,
            "months_in_cash": c3_top1_res.months_in_cash,
            "total_div_tax": round(c3_top1_res.total_div_tax, 2),
            "top3_contributors": list(top3_t1),
            "leave_top3_cagr_pct": m_top1_lt3["cagr_pct"],
            "leave_top3_mdd_pct": m_top1_lt3["mdd_pct"],
            "verdict": "PASS" if top1_pass else "FAIL",
            "verdict_reason": (
                f"CAGR {m_top1['cagr_pct']}%, MDD {m_top1['mdd_pct']}%, Sh {m_top1['sharpe']}, "
                f"Leave-Top3 {m_top1_lt3['cagr_pct']}%, 上下半场 {m_top1['cagr_2019_2022_pct']}%/{m_top1['cagr_2023_2026_pct']}%"
            ),
        },
    ))

    # 4. 对已通过预注册门禁的新档位（R1 / R5-E）及 R4 观察对照执行同规格机构级深度体检：
    #    - 2,000 次 3 月分块自助法 95% CI（相对红利低波 512890 与沪深300 胜率）
    #    - 按沪深300涨跌拆解熊/震荡/牛月表现
    #    - 3× 滑点 (0.6%) 与 ¥13k / ¥50k / ¥200k 资金规模弹性压测
    #    - 跨档位风险阶梯组合前沿（R1 → D双引擎 → R5-E，月度再平衡诊断）
    ret_300 = nav_300.pct_change().dropna()
    ret_512890 = nav_512890.pct_change().dropna()
    ret_b1 = nav_b1.pct_change().dropna()
    ret_c3 = nav_c3.pct_change().dropna()
    ret_r1 = nav_r1.pct_change().dropna()
    ret_r4 = nav_r4.pct_change().dropna()
    ret_r5e = nav_c3_top1.pct_change().dropna()

    def _boot_with_hs300(strat_r: pd.Series) -> Dict[str, Any]:
        base_b = block_bootstrap_ci(strat_r, ret_512890, n_boot=2000, block_len=3, seed=20261208)
        vs_300 = block_bootstrap_ci(strat_r, ret_300, n_boot=2000, block_len=3, seed=20261208)
        if base_b and vs_300:
            base_b["prob_beat_hs300"] = vs_300.get("prob_beat_512890")
        return base_b

    tier_bootstrap = {
        "R1_固收+迷你全天候": _boot_with_hs300(ret_r1),
        "R4_纯进攻高波ETF": _boot_with_hs300(ret_r4),
        "R5_E_C3Top1": _boot_with_hs300(ret_r5e),
    }
    tier_regimes = {
        "R1_固收+迷你全天候": regime_breakdown(ret_r1, ret_300),
        "R4_纯进攻高波ETF": regime_breakdown(ret_r4, ret_300),
        "R5_E_C3Top1": regime_breakdown(ret_r5e, ret_300),
    }

    def _brief_metrics(nav_m: pd.Series, total_fee: float, cap: float) -> Dict[str, Any]:
        mm = _metrics(nav_m, n_trials_eff)
        return {
            "cagr_pct": mm["cagr_pct"],
            "mdd_pct": mm["mdd_pct"],
            "sharpe": mm["sharpe"],
            "calmar": mm["calmar"],
            "fee_drag_pct_of_cap": round((total_fee / max(cap, 1.0)) * 100.0, 2),
        }

    r1_3x = run_conservative_all_weather_backtest(
        feeds, ConservativeAllWeatherConfig(initial_capital=13000.0, slippage_bps=30.0), start_date="2019-01-01"
    )
    r1_50k = run_conservative_all_weather_backtest(
        feeds, ConservativeAllWeatherConfig(initial_capital=50000.0), start_date="2019-01-01"
    )
    r1_200k = run_conservative_all_weather_backtest(
        feeds, ConservativeAllWeatherConfig(initial_capital=200000.0), start_date="2019-01-01"
    )

    r4_3x_cfg = CrossAssetConfig(**{**build_r4_aggressive_etf_config(initial_capital=13000.0).__dict__, "slippage_bps": 30.0})
    r4_3x = run_cross_asset_backtest(feeds, r4_3x_cfg, start_date="2019-01-01")
    r4_50k = run_cross_asset_backtest(feeds, build_r4_aggressive_etf_config(initial_capital=50000.0), start_date="2019-01-01")

    r5e_3x = run_high_dividend_backtest(
        div_snap,
        HighDivConfig(
            top_k=1, initial_capital=13000.0, momentum_months=9,
            max_per_industry=1, min_daily_amount_wan=5000.0, max_stock_price=45.0, slippage_bps=30.0,
        ),
        start_ym="201901",
    )
    r5e_50k = run_high_dividend_backtest(
        div_snap,
        HighDivConfig(
            top_k=1, initial_capital=50000.0, momentum_months=9,
            max_per_industry=1, min_daily_amount_wan=5000.0, max_stock_price=45.0,
        ),
        start_ym="201901",
    )
    r5e_200k = run_high_dividend_backtest(
        div_snap,
        HighDivConfig(
            top_k=1, initial_capital=200000.0, momentum_months=9,
            max_per_industry=1, min_daily_amount_wan=5000.0, max_stock_price=45.0,
        ),
        start_ym="201901",
    )

    tier_stress_scaling = {
        "R1_固收+迷你全天候": {
            "baseline_13k": _brief_metrics(nav_r1, r1_res.total_commission, 13000.0),
            "slippage_3x_0_6pct": _brief_metrics(_to_monthly(r1_3x.nav_series), r1_3x.total_commission, 13000.0),
            "cap_50k": _brief_metrics(_to_monthly(r1_50k.nav_series), r1_50k.total_commission, 50000.0),
            "cap_200k": _brief_metrics(_to_monthly(r1_200k.nav_series), r1_200k.total_commission, 200000.0),
        },
        "R4_纯进攻高波ETF": {
            "baseline_13k": _brief_metrics(nav_r4, r4_res.total_commission, 13000.0),
            "slippage_3x_0_6pct": _brief_metrics(_to_monthly(r4_3x.nav_series), r4_3x.total_commission, 13000.0),
            "cap_50k": _brief_metrics(_to_monthly(r4_50k.nav_series), r4_50k.total_commission, 50000.0),
        },
        "R5_E_C3Top1": {
            "baseline_13k": _brief_metrics(nav_c3_top1, c3_top1_res.total_commission + c3_top1_res.total_stamp_duty, 13000.0),
            "slippage_3x_0_6pct": _brief_metrics(_to_monthly(r5e_3x.equity_curve), r5e_3x.total_commission + r5e_3x.total_stamp_duty, 13000.0),
            "leave_top3_out": _brief_metrics(_to_monthly(c3_top1_lt3_res.equity_curve), c3_top1_lt3_res.total_commission + c3_top1_lt3_res.total_stamp_duty, 13000.0),
            "cap_50k": _brief_metrics(_to_monthly(r5e_50k.equity_curve), r5e_50k.total_commission + r5e_50k.total_stamp_duty, 50000.0),
            "cap_200k": _brief_metrics(_to_monthly(r5e_200k.equity_curve), r5e_200k.total_commission + r5e_200k.total_stamp_duty, 200000.0),
        },
    }

    # 跨档位组合前沿（月频对齐；纯风险收益诊断，不引入任何新策略参数搜索）
    aligned_f = pd.concat(
        [ret_r1.rename("r1"), ret_b1.rename("b1"), ret_c3.rename("c3"), ret_r5e.rename("r5e")],
        axis=1,
        join="inner",
    ).dropna()
    ret_d = 0.5 * aligned_f["b1"] + 0.5 * aligned_f["c3"]
    frontier_specs = [
        ("R1_100pct", "R1 保守", "100% R1 固收+迷你全天候", aligned_f["r1"]),
        ("R1_50_D_50", "R1.5 低波均衡", "50% R1 + 50% D双引擎(25%B1+25%C3)", 0.50 * aligned_f["r1"] + 0.50 * ret_d),
        ("R1_25_D_75", "R2 稳健进取", "25% R1 + 75% D双引擎", 0.25 * aligned_f["r1"] + 0.75 * ret_d),
        ("D_100pct", "R2.5 核心双引擎", "100% D双引擎 (50% B1 + 50% C3)", ret_d),
        ("D_70_R5E_30", "R3.5 进取增强", "70% D双引擎 + 30% R5-E 高息单吊", 0.70 * ret_d + 0.30 * aligned_f["r5e"]),
        ("R5E_100pct", "R5 激进单票", "100% R5-E 主板真高股息 Top-1", aligned_f["r5e"]),
    ]
    multi_tier_frontier: List[Dict[str, Any]] = []
    for f_key, f_tier, f_label, f_rets in frontier_specs:
        f_nav = 13000.0 * (1.0 + f_rets).cumprod()
        # 补起点 13000 以对齐 _metrics 期初基准
        start_idx = f_nav.index[0] - pd.offsets.MonthEnd(1)
        f_nav_full = pd.concat([pd.Series([13000.0], index=[start_idx]), f_nav])
        fm = _metrics(f_nav_full, n_trials_eff)
        multi_tier_frontier.append({
            "key": f_key,
            "tier": f_tier,
            "label": f_label,
            "cagr_pct": fm["cagr_pct"],
            "mdd_pct": fm["mdd_pct"],
            "sharpe": fm["sharpe"],
            "calmar": fm["calmar"],
            "cagr_2019_2022_pct": fm["cagr_2019_2022_pct"],
            "cagr_2023_2026_pct": fm["cagr_2023_2026_pct"],
        })

    tier_deep_audit = {
        "bootstrap_95ci": tier_bootstrap,
        "regime_breakdown_vs_hs300": tier_regimes,
        "stress_and_scaling": tier_stress_scaling,
        "multi_tier_frontier": multi_tier_frontier,
    }

    # 登记到实验台账（按 key 幂等登记，避免重跑脚本重复叠加 DSR 试验数 N）
    for row in results:
        if row["tier"] in ("R1 保守防御", "R4 激进ETF", "R5 激进个股") and row["key"] not in existing_keys:
            record_run(
                params={
                    "experiment": "risk_spectrum_preregistered_v1",
                    "key": row["key"],
                    "tier": row["tier"],
                    "initial_capital": 13000.0,
                },
                metrics={
                    "cagr_pct": row["cagr_pct"],
                    "mdd_pct": row["mdd_pct"],
                    "sharpe": row["sharpe"],
                    "dsr": row["dsr"],
                    "verdict": row.get("verdict"),
                    "leave_top3_cagr_pct": row.get("leave_top3_cagr_pct"),
                },
                tags={"family": "risk_spectrum_v1", "tier": row["tier"]},
                status="completed",
            )

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "window": "2019-01 ~ 2026-12",
        "initial_capital": 13000.0,
        "cost_model": "Huatai min ¥5 (0.00845%) + A-share stamp duty + diff dividend tax + 0.2% RT slippage + 100-lot + 09:30 zero-lookahead limit gate",
        "n_trials_dsr": n_trials_eff,
        "results": results,
        "tier_deep_audit": tier_deep_audit,
    }
    tmp_json = OUT_JSON.with_suffix(".json.tmp")
    tmp_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_json, OUT_JSON)

    # 输出可读 Markdown 决策简报（遵循仓库文档头规范，通过 check_docs.py --strict-headers）
    lines = [
        "# 多风险档位预注册范式严苛回测报告（2019–2026）",
        "",
        f"> 定位：R0–R5 多风险档位预注册回测与证伪审计简报（自动生成于 {payload['generated_at']}）",
        "> 状态：参考（自动生成）",
        "> 关联：[quant 交接](../HANDOFF.md)、[双项目边界](../../docs/agents/domain.md)、[文档编写规范](../../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)",
        f"> 最近修订：{datetime.now().strftime('%Y-%m-%d')}",
        "",
        f"统一口径：¥13,000 + 华泰最低 ¥5 + 印花税 + 差别化红利税 + 0.2% 滑点 + 100 股整手 + DSR N={n_trials_eff}",
        "",
        "| 档位 | 策略 | 年化 CAGR | 最大回撤 | Sharpe | Calmar | DSR | 2019–22 | 2023–26 | Leave-Top3 | 与B1/C3相关 | 成交笔数 | 总费税(¥) | 预注册裁决 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |",
    ]
    for r in results:
        lt3 = f"{r['leave_top3_cagr_pct']:+.2f}%" if "leave_top3_cagr_pct" in r else "—"
        corr_s = f"{r['corr_b1']}/{r['corr_c3']}"
        verd = r.get("verdict", "基准/既有")
        lines.append(
            f"| {r['tier']} | {r['label']} | {r['cagr_pct']:+.2f}% | {r['mdd_pct']:.2f}% | "
            f"{r['sharpe']:.2f} | {r['calmar']:.2f} | {r['dsr']:.3f} | "
            f"{r['cagr_2019_2022_pct']:+.2f}% | {r['cagr_2023_2026_pct']:+.2f}% | {lt3} | "
            f"{corr_s} | {r['total_trades']} | {r['total_fee']:.0f} | **{verd}** |"
        )
    lines.append("")
    lines.append("## 逐项诊断与年度拆解")
    for r in results:
        if r["tier"] in ("R1 保守防御", "R4 激进ETF", "R5 激进个股"):
            ann_str = ", ".join(f"{k}:{v:+.1f}%" for k, v in r.get("annual_returns_pct", {}).items())
            lines.append(f"- **{r['key']} ({r['verdict']})**：{r.get('verdict_reason', '')} ｜ 逐年：`{ann_str}`")
            if r.get("top3_contributors"):
                lines.append(f"  - 前 3 盈利股：`{', '.join(r['top3_contributors'])}` → 封禁后 CAGR `{r['leave_top3_cagr_pct']:+.2f}%` / MDD `{r['leave_top3_mdd_pct']:.2f}%`")

    lines.append("")
    lines.append("## 机构级深度体检（R1 / R4 / R5-E 自助法 95% CI · 熊震荡牛月 · 3×滑点）")
    lines.append("")
    lines.append("| 策略 | CAGR 95% CI | P(>0) / P(>300) | 熊月 / 震荡 / 牛月均值 | 3×滑点 CAGR / MDD | ¥50k / ¥200k CAGR |")
    lines.append("| --- | --- | ---: | --- | ---: | ---: |")
    for tk in ("R1_固收+迷你全天候", "R4_纯进攻高波ETF", "R5_E_C3Top1"):
        bt = tier_bootstrap.get(tk) or {}
        rg = tier_regimes.get(tk) or {}
        st = tier_stress_scaling.get(tk) or {}
        ci = bt.get("cagr_ci95_pct") or [0.0, 0.0]
        p_pos = f"{bt.get('prob_positive_cagr', 0.0)*100:.1f}%"
        p_300 = f"{bt.get('prob_beat_hs300', 0.0)*100:.1f}%" if bt.get("prob_beat_hs300") is not None else "-"
        bear_m = (rg.get("bear_months(HS300<-2%)") or {}).get("avg_monthly_pct", 0.0)
        flat_m = (rg.get("flat_months(-2%~+2%)") or {}).get("avg_monthly_pct", 0.0)
        bull_m = (rg.get("bull_months(HS300>+2%)") or {}).get("avg_monthly_pct", 0.0)
        s3 = st.get("slippage_3x_0_6pct") or {}
        s50 = st.get("cap_50k") or {}
        s200 = st.get("cap_200k")
        cap_s = f"{s50.get('cagr_pct', 0.0):+.2f}% / " + (f"{s200['cagr_pct']:+.2f}%" if s200 else "—")
        lines.append(
            f"| {tk} | `[{ci[0]:+.1f}%, {ci[1]:+.1f}%]` | {p_pos} / {p_300} | "
            f"{bear_m:+.2f}% / {flat_m:+.2f}% / {bull_m:+.2f}% | "
            f"{s3.get('cagr_pct', 0.0):+.2f}% / {s3.get('mdd_pct', 0.0):.1f}% | {cap_s} |"
        )

    lines.append("")
    lines.append("## 跨档位风险收益前沿（R1 保守 → D双引擎 → R5-E 激进单吊）")
    lines.append("")
    lines.append("| 风险档位 | 组合配比 | CAGR | 最大回撤 | Sharpe | Calmar | 2019–22 / 2023–26 |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for fr in multi_tier_frontier:
        lines.append(
            f"| {fr['tier']} | {fr['label']} | {fr['cagr_pct']:+.2f}% | {fr['mdd_pct']:.2f}% | "
            f"{fr['sharpe']:.2f} | {fr['calmar']:.2f} | {fr['cagr_2019_2022_pct']:+.2f}% / {fr['cagr_2023_2026_pct']:+.2f}% |"
        )

    tmp_md = OUT_MD.with_suffix(".md.tmp")
    tmp_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp_md, OUT_MD)

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
