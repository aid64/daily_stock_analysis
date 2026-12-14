# -*- coding: utf-8 -*-
"""V1（价值投资）/ T1（趋势突破+ATR止损）/ S1（事件催化短波段）8 年严苛回测与归因审计脚本

统一 ¥13,000 + 华泰不免五最低 ¥5 + 真实印花税 + 0.2% 往返滑点 + 100 股整手 + 零前视开盘涨跌停闸。
产出：
- `quant_research/output/experimental_stock_audit_2019_2026.json`
- `quant_research/output/experimental_stock_dossier.md`（含现时最新主板价值候选池供参考）
"""
from __future__ import annotations

import json
import pickle
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.backtest.cross_asset_etf import CrossAssetConfig, run_cross_asset_backtest  # noqa: E402
from quant_research.backtest.experimental_stock_strategies import (  # noqa: E402
    EventSwingConfig,
    ExperimentalResult,
    TrendBreakoutConfig,
    ValueConfig,
    build_daily_indicator_store,
    build_pit_basic_quality_lookup,
    prepare_pit_value_records,
    run_event_swing_backtest,
    run_trend_breakout_backtest,
    run_value_pit_backtest,
    select_value_candidates_pit,
)
from quant_research.backtest.high_dividend_momentum import (  # noqa: E402
    HighDivConfig,
    _build_st_lookup,
    run_high_dividend_backtest,
)

OUT_DIR = _QUANT_ROOT / "output"
OUT_JSON = OUT_DIR / "experimental_stock_audit_2019_2026.json"
OUT_MD = OUT_DIR / "experimental_stock_dossier.md"


def _monthly_corr(eq: pd.Series, ref_monthly: pd.Series) -> Optional[float]:
    if eq.empty or ref_monthly.empty:
        return None
    m1 = eq.resample("ME").last().pct_change().dropna()
    m2 = ref_monthly.resample("ME").last().pct_change().dropna()
    joined = pd.concat([m1, m2], axis=1).dropna()
    if len(joined) < 12:
        return None
    return round(float(joined.iloc[:, 0].corr(joined.iloc[:, 1])), 2)


def main() -> int:
    print("加载本地 PIT 快照与主板逐日复权缓存...")
    div_snap = pickle.load((OUT_DIR / "dividend_pit_snapshot.pkl").open("rb"))
    r5_snap = pickle.load((OUT_DIR / "r5_pit_supplement.pkl").open("rb"))
    val_snap = pickle.load((OUT_DIR / "value_event_pit_snapshot.pkl").open("rb"))
    etf_feeds = pickle.load((OUT_DIR / "feeds_snapshot_v6.pkl").open("rb"))
    daily_df = pd.read_parquet(OUT_DIR / "mainboard_daily_2018_2026.parquet")
    csi300_df = pd.read_parquet(OUT_DIR / "csi300_daily_2018_2026.parquet")

    # 基准参考曲线（B1 & C3，用于相关性计算）
    b1_res = run_cross_asset_backtest(
        etf_feeds,
        CrossAssetConfig(lookback=25, top_k=1, min_hold_days=5, buffer_abs=0.10, buffer_ratio=0.20, vol_adjust=True, initial_capital=13000.0),
        start_date="2019-01-01",
    )
    c3_res = run_high_dividend_backtest(
        div_snap,
        HighDivConfig(top_k=2, momentum_months=9, require_pos_momentum=True, rank_mode="dv_plus_mom",
                      min_daily_amount_wan=5000.0, max_stock_price=45.0, rebalance_buffer_rank=2,
                      max_per_industry=1, initial_capital=13000.0),
        start_ym="201901",
    )

    print("1/4 评测 Family V1（价值投资 4 组预注册范式 + Leave-Top3）...")
    v1_configs = [
        ValueConfig(name="V1-A 3Y稳健FCF(季频Top2)", mode="fcf_3y", top_k=2, rebalance_every_months=3, min_roe_dt=10.0),
        ValueConfig(name="V1-B 质量护城河GARP(季频Top2)", mode="quality_garp", top_k=2, rebalance_every_months=3, min_roe_dt=12.0, min_roic=10.0),
        ValueConfig(name="V1-C 3Y稳健FCF+6M正动量(季频Top2)", mode="fcf_3y_trend", top_k=2, rebalance_every_months=3, min_roe_dt=10.0, momentum_months=6),
        ValueConfig(name="V1-D 深度净现金低PB(季频Top2)", mode="deep_net_cash", top_k=2, rebalance_every_months=3, max_pe_ttm=15.0, max_pb=1.5),
        ValueConfig(name="V1-D2 深度净现金低PB(半年频邻域)", mode="deep_net_cash", top_k=2, rebalance_every_months=6, max_pe_ttm=15.0, max_pb=1.5),
        ValueConfig(name="V1-E 深度净现金+6M正动量(季频Top2)", mode="deep_net_cash_trend", top_k=2, rebalance_every_months=3, max_pe_ttm=15.0, max_pb=1.5, momentum_months=6),
    ]
    results: List[tuple[str, ExperimentalResult, Optional[float]]] = []
    for cfg in v1_configs:
        res = run_value_pit_backtest(div_snap, val_snap, cfg, start_ym="201901")
        top3 = tuple(s for s, _ in res.top_winners(3))
        lt3_cagr = None
        if top3:
            lt3_res = run_value_pit_backtest(
                div_snap, val_snap, ValueConfig(**{**cfg.__dict__, "exclude_symbols": top3}), start_ym="201901"
            )
            lt3_cagr = lt3_res.summary()["cagr_pct"]
        results.append(("V1 价值", res, lt3_cagr))
        s = res.summary()
        print(f"  {cfg.name:30s} CAGR={s['cagr_pct']:+6.2f}% MDD={s['mdd_pct']:+6.2f}% Sh={s['sharpe']:+.2f} LT3={lt3_cagr} tr={s['total_trades']}")

    print("2/4 预处理主板逐日指标矩阵 (ATR14 / 突破高点 / 量比 / 质量排雷)...")
    store = build_daily_indicator_store(daily_df, csi300_df, breakout_windows=(20, 60))
    q_lookup = build_pit_basic_quality_lookup(r5_snap["fina_indicator_quarterly"], val_snap["cashflow_annual"])

    print("3/4 评测 Family T1（激进趋势突破 + 硬止损/ATR追踪 4 组结构对照 + Leave-Top3）...")
    t1_configs = [
        TrendBreakoutConfig(name="T1-A 20日放量突破+MA60闸+ATR2.5", top_k=2, breakout_window=20, regime_ma="ma60", trailing_atr_mult=2.5, hard_stop_pct=0.08),
        TrendBreakoutConfig(name="T1-B 60日放量突破+MA60闸+ATR3.0", top_k=2, breakout_window=60, regime_ma="ma60", trailing_atr_mult=3.0, hard_stop_pct=0.08),
        TrendBreakoutConfig(name="T1-C 60日放量突破+MA20闸+MA20止盈", top_k=2, breakout_window=60, regime_ma="ma20", trailing_atr_mult=3.0, exit_below_ma20=True, hard_stop_pct=0.08),
        TrendBreakoutConfig(name="T1-D 60日突破单票集中Top1+MA60", top_k=1, breakout_window=60, regime_ma="ma60", trailing_atr_mult=3.0, hard_stop_pct=0.08),
    ]
    for cfg in t1_configs:
        res = run_trend_breakout_backtest(store, div_snap, q_lookup, cfg, start_date="20190101")
        top3 = tuple(s for s, _ in res.top_winners(3))
        lt3_cagr = None
        if top3:
            lt3_res = run_trend_breakout_backtest(
                store, div_snap, q_lookup, TrendBreakoutConfig(**{**cfg.__dict__, "exclude_symbols": top3}), start_date="20190101"
            )
            lt3_cagr = lt3_res.summary()["cagr_pct"]
        results.append(("T1 趋势", res, lt3_cagr))
        s = res.summary()
        print(f"  {cfg.name:30s} CAGR={s['cagr_pct']:+6.2f}% MDD={s['mdd_pct']:+6.2f}% Sh={s['sharpe']:+.2f} LT3={lt3_cagr} tr={s['total_trades']} win={s['win_rate_pct']}%")

    print("4/4 评测 Family S1（激进事件催化短波段 4 组范式 + Leave-Top3）...")
    s1_configs = [
        EventSwingConfig(name="S1-A 业绩大幅预增(>=80%,15日窗)", event_mode="forecast_jump", max_hold_days=15, min_forecast_pct=80.0),
        EventSwingConfig(name="S1-B 高管/大股东增持(>=0.1%,20日窗)", event_mode="insider_buy", max_hold_days=20, min_insider_ratio=0.10),
        EventSwingConfig(name="S1-C 回购预案(零前视,20日窗)", event_mode="repurchase", max_hold_days=20),
        EventSwingConfig(name="S1-D 多事件共振(预增+增持/回购,20日)", event_mode="event_combo", max_hold_days=20),
    ]
    for cfg in s1_configs:
        res = run_event_swing_backtest(store, div_snap, r5_snap, val_snap, q_lookup, cfg, start_date="20190101")
        top3 = tuple(s for s, _ in res.top_winners(3))
        lt3_cagr = None
        if top3:
            lt3_res = run_event_swing_backtest(
                store, div_snap, r5_snap, val_snap, q_lookup,
                EventSwingConfig(**{**cfg.__dict__, "exclude_symbols": top3}),
                start_date="20190101",
            )
            lt3_cagr = lt3_res.summary()["cagr_pct"]
        results.append(("S1 事件", res, lt3_cagr))
        s = res.summary()
        print(f"  {cfg.name:30s} CAGR={s['cagr_pct']:+6.2f}% MDD={s['mdd_pct']:+6.2f}% Sh={s['sharpe']:+.2f} LT3={lt3_cagr} tr={s['total_trades']} win={s['win_rate_pct']}%")

    # 提取最近一期主板 V1 价值投资候选（Top-8 供用户直观感受选出的真实公司）
    latest_mp = div_snap["month_pairs"][-1]
    latest_sig_d = latest_mp["signal_date"]
    pit_val = prepare_pit_value_records(
        val_snap.get("income_annual") if isinstance(val_snap.get("income_annual"), pd.DataFrame) and not val_snap["income_annual"].empty else div_snap["income_annual"],
        val_snap["balancesheet_annual"], val_snap["cashflow_annual"], val_snap["fina_quality_annual"],
    )
    sb = div_snap["stock_basic"]
    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    ind_map = dict(zip(sb["ts_code"].astype(str), sb.get("industry", pd.Series([""] * len(sb))).astype(str)))
    ld_map = dict(zip(sb["ts_code"].astype(str), sb.get("list_date", pd.Series([""] * len(sb))).astype(str)))
    st_lookup = _build_st_lookup(div_snap["namechange"])
    sig_daily = div_snap["daily"].get(latest_sig_d)
    amt_map = (
        dict(zip(sig_daily["ts_code"].astype(str), sig_daily["amount"].astype(float)))
        if sig_daily is not None and not sig_daily.empty else None
    )
    adj_now_df = div_snap["daily"][latest_sig_d][["ts_code", "close"]].merge(
        div_snap["adj_factor"][latest_sig_d][["ts_code", "adj_factor"]], on="ts_code"
    )
    adj_now = dict(zip(adj_now_df["ts_code"].astype(str), (adj_now_df["close"] * adj_now_df["adj_factor"]).astype(float)))
    prev6_d = div_snap["month_pairs"][max(0, len(div_snap["month_pairs"]) - 7)]["signal_date"]
    adj_prev_df = div_snap["daily"][prev6_d][["ts_code", "close"]].merge(
        div_snap["adj_factor"][prev6_d][["ts_code", "adj_factor"]], on="ts_code"
    )
    adj_prev = dict(zip(adj_prev_df["ts_code"].astype(str), (adj_prev_df["close"] * adj_prev_df["adj_factor"]).astype(float)))

    latest_v1_pools: Dict[str, List[Dict[str, Any]]] = {}
    for cfg in v1_configs:
        cands = select_value_candidates_pit(
            latest_sig_d, div_snap["daily_basic"][latest_sig_d], adj_now, adj_prev,
            pit_val, st_lookup, name_map, ind_map, ld_map, cfg, daily_amount_qian=amt_map,
        )
        latest_v1_pools[cfg.name] = [
            {
                "symbol": c["ts_code"],
                "name": name_map.get(c["ts_code"], ""),
                "industry": c.get("industry", ""),
                "close": round(float(c["close"]), 2),
                "pe_ttm": round(float(c["pe_ttm"]), 1),
                "fcf_yield_pct": round(float(c.get("fcf_yield", 0.0)) * 100.0, 2),
            }
            for c in cands[:6]
        ]

    rows_json: List[Dict[str, Any]] = []
    for fam, res, lt3_cagr in results:
        s = res.summary()
        s["family"] = fam
        s["leave_top3_cagr_pct"] = lt3_cagr
        s["corr_b1"] = _monthly_corr(res.equity_curve, b1_res.nav_series)
        s["corr_c3"] = _monthly_corr(res.equity_curve, c3_res.equity_curve)
        rows_json.append(s)

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "capital": 13000.0,
        "latest_value_signal_date": latest_sig_d,
        "strategies": rows_json,
        "latest_v1_candidates": latest_v1_pools,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 生成清晰 Markdown 档案（严格遵守 DOCUMENTATION-STANDARD 4 行元信息头）
    lines = [
        "# 实验观察轨纯个股多范式严苛回测与归因档案（2019–2026）",
        "",
        f"> 定位：V1 价值投资 / T1 趋势突破+ATR止损 / S1 事件催化短波段 8 年严苛 PIT 回测与归因审计简报（自动生成于 {payload['generated_at']}）",
        "> 状态：参考（自动生成）",
        "> 关联：[quant 交接](../HANDOFF.md)、[双项目边界](../../docs/agents/domain.md)、[文档编写规范](../../daily_stock_analysis/docs/DOCUMENTATION-STANDARD.md)",
        f"> 最近修订：{payload['generated_at'][:10]}",
        "",
        "统一口径：¥13,000 + 华泰最低 ¥5 + 真实印花税 + 0.2% 滑点 + 100 股整手 + 零前视开盘涨跌停闸",
        "",
        "| 家族 | 策略 | CAGR | MDD | Sharpe | Calmar | 19–22 / 23–26 | Leave-Top3 | 胜率 / 盈亏比 | 交易数 / 费税(¥) | 持仓占比 | 与B1/C3相关 |",
        "| --- | --- | ---: | ---: | ---: | ---: | :---: | ---: | :---: | :---: | ---: | :---: |",
    ]
    for r in rows_json:
        lt3_str = f"{r['leave_top3_cagr_pct']:+.2f}%" if r["leave_top3_cagr_pct"] is not None else "—"
        sub_str = f"{r['cagr_2019_2022_pct']:+.1f}% / {r['cagr_2023_2026_pct']:+.1f}%"
        corr_str = f"{r['corr_b1']} / {r['corr_c3']}"
        lines.append(
            f"| {r['family']} | {r['name']} | `{r['cagr_pct']:+.2f}%` | `{r['mdd_pct']:+.2f}%` | "
            f"{r['sharpe']:+.2f} | {r['calmar']:.2f} | {sub_str} | `{lt3_str}` | "
            f"{r['win_rate_pct']:.1f}% / {r['payoff_ratio']:.2f} | {r['total_trades']} / ¥{r['total_fee']:.0f} | "
            f"{r['time_in_market_pct']:.0f}% | {corr_str} |"
        )
    lines.append("\n## 离场与拦截归因明细\n")
    for r in rows_json:
        lines.append(
            f"- **{r['name']}**：最长连亏 `{r['max_consec_losses']}` 笔，均持 `{r['avg_hold_days']:.1f}` 日，"
            f"归因 `{r['exit_attribution']}`，前 3 盈利股 `{r['top3_winners']}`"
        )
    lines.append(f"\n## 最新一期（{latest_sig_d}）V1 价值候选池 Top-6\n")
    for k, lst in latest_v1_pools.items():
        s_txt = "、".join(
            f"{c['name']}({c['symbol']}/{c['industry']} PE={c['pe_ttm']} FCF率={c['fcf_yield_pct']}%)"
            for c in lst
        )
        lines.append(f"- **{k}**：{s_txt}")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved {OUT_JSON} & {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
