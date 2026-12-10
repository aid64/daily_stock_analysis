# -*- coding: utf-8 -*-
"""v6.0 跨资产集中动量 ETF 轮动：消融实验、严苛滑点压测、参数稳健性与今日 14:30 行动信号

严格口径：
- 资金：¥15,000（1–2 万中值）
- 佣金：华泰不免五 max(notional * 0.0000845, 5.0)
- 整手：100 份
- 滑点：默认单边 10bp（往返 0.2%），同步压测 15bp（往返 0.3%）
- 零未来函数：第 i 日开盘成交，仅使用 [i-lookback : i] 截至昨日收盘数据
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PROJECT_ROOT))

from quant_research.backtest.cross_asset_etf import (  # noqa: E402
    CrossAssetConfig,
    DEFAULT_CROSS_ASSET_POOL,
    QDII_SYMBOLS,
    build_price_panel,
    build_zhangle_conditional_orders,
    compute_atr14,
    resolve_active_pool_with_substitutes,
    run_cross_asset_backtest,
    score_universe,
    select_targets_with_buffer,
)

SNAPSHOT_PATH = _PROJECT_ROOT / "output" / "feeds_snapshot_v6.pkl"
REPORT_PATH = _PROJECT_ROOT / "output" / "cross_asset_v6_report.json"
SIGNAL_PATH = _PROJECT_ROOT / "output" / "cross_asset_v6_latest_signal.json"

ETF_NAMES = {
    "510300.SH": "沪深300ETF",
    "510500.SH": "中证500ETF",
    "159915.SZ": "创业板ETF",
    "588000.SH": "科创50ETF",
    "512890.SH": "红利低波ETF",
    "512480.SH": "半导体ETF",
    "512880.SH": "证券ETF",
    "512010.SH": "医药ETF",
    "518880.SH": "黄金ETF",
    "159985.SZ": "豆粕ETF",
    "513100.SH": "纳指ETF国泰",
    "159941.SZ": "纳指ETF广发",
    "513500.SH": "标普500ETF",
    "513180.SH": "恒生科技ETF",
    "513030.SH": "德国ETF",
    "513520.SH": "日经ETF",
    "511220.SH": "城投债ETF",
    "511880.SH": "银华日利",
    "511360.SH": "短融ETF",
}

# 两个对照池：纯A股+黄金旧池 vs 跨资产低相关新池（含纳指/豆粕/恒科/日经/德国）
POOL_ASHARE_7 = (
    "510300.SH", "159915.SZ", "588000.SH", "512480.SH",
    "512880.SH", "512890.SH", "518880.SH",
)
POOL_GLOBAL_9 = DEFAULT_CROSS_ASSET_POOL
POOL_GLOBAL_10_ALLWEATHER = (
    "510500.SH", "159915.SZ", "512890.SH", "512480.SH", "512010.SH",
    "518880.SH", "513100.SH", "159985.SZ", "513180.SH", "513520.SH",
)


def fmt_row(label: str, s: Dict[str, object]) -> str:
    yr = " ".join(f"{k}:{v:+.0f}%" for k, v in s["annual_returns_pct"].items())
    return (
        f"{label:34s} | CAGR={s['cagr_pct']:+6.2f}% | MDD={s['max_drawdown_pct']:+6.1f}% "
        f"| Calmar={s['calmar']:4.2f} | SR={s['sharpe']:+.2f} | tr/yr={s['trades_per_year']:4.1f} "
        f"| fee=¥{s['total_commission']:5.0f} | slip=¥{s['total_slippage']:5.0f} | {yr}"
    )


def generate_live_signal(
    feeds: Dict[str, pd.DataFrame],
    cfg: CrossAssetConfig,
    capital: float,
    current_holds: Dict[str, int] | None = None,
    hold_ages: Dict[str, int] | None = None,
    qdii_premiums: Dict[str, float] | None = None,
    live_prices: Dict[str, float] | None = None,
    live_iopvs: Dict[str, float] | None = None,
    fail_closed_qdii_without_premium: bool = True,
) -> Dict[str, object]:
    """生成最新交易日可执行信号 + 华泰涨乐财富通智能条件单参数（支持实盘持仓缓冲带、盘中实时价与 IOPV 溢价门控）。"""
    holds_in = {k: int(v) for k, v in (current_holds or {}).items() if int(v) > 0}
    ages_in = {k: int(v) for k, v in (hold_ages or {}).items()}
    live_px_map = {
        str(k): float(v) for k, v in (live_prices or {}).items()
        if v is not None and np.isfinite(float(v)) and float(v) > 0
    }
    live_iopv_map = {
        str(k): float(v) for k, v in (live_iopvs or {}).items()
        if v is not None and np.isfinite(float(v)) and float(v) > 0
    }
    prem_map = {
        str(k): float(v) for k, v in (qdii_premiums or {}).items()
        if v is not None and np.isfinite(float(v))
    }

    # 若核心跨境标的（如 513100.SH）实时溢价 > 阈值（或实盘 fail-closed 缺 IOPV），自动激活同类别低溢价替补
    active_symbols, qdii_substitutions = resolve_active_pool_with_substitutes(
        cfg.symbols,
        qdii_premiums=prem_map,
        max_premium_pct=cfg.max_qdii_premium_pct,
        available_symbols=list(feeds.keys()),
        fail_closed_qdii_without_premium=fail_closed_qdii_without_premium,
    )
    for sub in qdii_substitutions:
        sub["blocked_name"] = ETF_NAMES.get(str(sub["blocked_symbol"]), str(sub["blocked_symbol"]))
        sub["substitute_name"] = ETF_NAMES.get(str(sub["substitute_symbol"]), str(sub["substitute_symbol"]))
    active_cfg = (
        CrossAssetConfig(**{**cfg.__dict__, "symbols": active_symbols})
        if active_symbols != cfg.symbols
        else cfg
    )

    px_raw, px_mtm = build_price_panel(feeds, list(active_cfg.symbols), price_col="close")
    as_of = px_raw.index[-1]
    dummy = pd.DataFrame([px_raw.iloc[-1].values], index=[as_of + pd.Timedelta(days=1)], columns=px_raw.columns)
    px_raw_ext = pd.concat([px_raw, dummy])
    px_mtm_ext = pd.concat([px_mtm, pd.DataFrame([px_mtm.iloc[-1].values], index=dummy.index, columns=px_mtm.columns)])

    # 先算不带溢价过滤的原始得分，用于披露哪些高分标的被实时 IOPV 溢价门控或 fail-closed 拦截
    raw_scores = score_universe(
        px_mtm_ext, px_raw_ext, len(px_raw_ext) - 1, active_cfg,
        qdii_premiums=None, fail_closed_qdii_without_premium=False,
    )
    scores = score_universe(
        px_mtm_ext, px_raw_ext, len(px_raw_ext) - 1, active_cfg,
        qdii_premiums=prem_map, fail_closed_qdii_without_premium=fail_closed_qdii_without_premium,
    )
    blocked_high_premium = [
        {
            "symbol": sym,
            "name": ETF_NAMES.get(sym, sym),
            "raw_score": round(raw_scores[sym], 4),
            "premium_pct": round(prem_map[sym], 2),
            "threshold_pct": cfg.max_qdii_premium_pct,
        }
        for sym in sorted(raw_scores, key=lambda s: raw_scores[s], reverse=True)
        if sym not in scores and sym in prem_map and prem_map[sym] > cfg.max_qdii_premium_pct
    ]
    blocked_missing_premium = [
        {
            "symbol": sym,
            "name": ETF_NAMES.get(sym, sym),
            "raw_score": round(raw_scores[sym], 4),
            "reason": "missing_live_iopv",
        }
        for sym in sorted(raw_scores, key=lambda s: raw_scores[s], reverse=True)
        if sym not in scores and sym in QDII_SYMBOLS and sym not in prem_map
    ]

    # 盘中急跌实时护栏（14:25 实时现价较 T-1 收盘跌幅 <= active_cfg.max_1d_drop 即 -4% 时拒追/离场，
    # 不改动 T-1 25 日回归斜率口径，同时避免当日盘中闪崩接飞刀）
    blocked_intraday_crash = []
    if live_px_map:
        crash_limit = float(active_cfg.max_1d_drop)
        if crash_limit > 0:
            crash_limit = -crash_limit
        for sym in list(scores.keys()):
            live_px = live_px_map.get(sym)
            if live_px is None or sym not in feeds or feeds[sym].empty:
                continue
            prev_close = float(feeds[sym]["close"].iloc[-1])
            if prev_close <= 0 or not np.isfinite(prev_close):
                continue
            intraday_ret = live_px / prev_close - 1.0
            if intraday_ret <= crash_limit:
                blocked_intraday_crash.append({
                    "symbol": sym,
                    "name": ETF_NAMES.get(sym, sym),
                    "raw_score": round(scores[sym], 4),
                    "intraday_pct": round(intraday_ret * 100.0, 2),
                    "threshold_pct": round(crash_limit * 100.0, 2),
                })
                scores.pop(sym, None)

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    targets = select_targets_with_buffer(scores, holds_in, ages_in, active_cfg)

    sell_symbols = [s for s in holds_in if s not in targets]
    buy_symbols = [s for s in targets if s not in holds_in]
    if not holds_in and targets:
        action_type = "BUY_NEW"
    elif sell_symbols and buy_symbols:
        action_type = "SWITCH"
    elif sell_symbols and not targets:
        action_type = "EXIT_TO_DEFENSIVE"
    elif holds_in and not sell_symbols and not buy_symbols:
        action_type = "HOLD_UNCHANGED"
    else:
        action_type = "STAY_DEFENSIVE"

    orders = []
    if targets:
        budget_each = capital / len(targets)
        for sym in targets:
            df = feeds[sym]
            close_px = float(df["close"].iloc[-1])
            ref_px = live_px_map.get(sym, close_px)
            px_source = "intraday_live" if sym in live_px_map else "daily_close"
            atr14 = compute_atr14(df)
            est_fee = max(budget_each * cfg.commission_rate, cfg.min_commission)
            lots = int((budget_each - est_fee) // (ref_px * cfg.lot_size))
            shares = max(lots, 0) * cfg.lot_size
            notional = round(shares * ref_px, 2)
            fee = round(max(notional * cfg.commission_rate, cfg.min_commission), 2) if shares > 0 else 0.0
            cond = build_zhangle_conditional_orders(sym, ref_px, shares, atr14=atr14) if shares > 0 else None
            prem_val = prem_map.get(sym)
            iopv_val = live_iopv_map.get(sym)
            orders.append({
                "symbol": sym,
                "name": ETF_NAMES.get(sym, sym),
                "score": round(scores[sym], 4),
                "already_held": sym in holds_in,
                "is_qdii": sym in QDII_SYMBOLS,
                "price_source": px_source,
                "live_iopv": round(iopv_val, 4) if iopv_val is not None else None,
                "qdii_premium_pct": round(prem_val, 2) if prem_val is not None else None,
                "qdii_warning": (
                    f"下单前核对场内实时溢价率，若溢价 > {cfg.max_qdii_premium_pct:.1f}% 则跳过不追高"
                    if (sym in QDII_SYMBOLS or (prem_val is not None and prem_val >= 3.0)) else None
                ),
                "ref_price": round(ref_px, 3),
                "atr14": round(atr14, 4) if atr14 else None,
                "suggested_shares": shares,
                "estimated_notional": notional,
                "estimated_fee_huatai": fee,
                "zhangle_conditional_orders": cond,
            })

    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "data_as_of": as_of.strftime("%Y-%m-%d"),
        "capital": round(float(capital), 2),
        "live_quotes_loaded": len(live_px_map),
        "config_summary": {
            "pool_size": len(cfg.symbols),
            "lookback": cfg.lookback,
            "top_k": cfg.top_k,
            "min_hold_days": cfg.min_hold_days,
            "buffer_ratio": cfg.buffer_ratio,
            "buffer_abs": cfg.buffer_abs,
            "max_premium_pct": cfg.max_qdii_premium_pct,
        },
        "mode": "INVEST" if targets else "DEFENSIVE_CASH_OR_REVERSE_REPO",
        "action_type": action_type,
        "current_holds": holds_in,
        "sell_symbols": sell_symbols,
        "buy_symbols": buy_symbols,
        "selected": targets,
        "blocked_high_premium": blocked_high_premium,
        "blocked_missing_premium": blocked_missing_premium,
        "blocked_intraday_crash": blocked_intraday_crash,
        "qdii_substitutions": qdii_substitutions,
        "ranked_scores": [
            {
                "symbol": s,
                "name": ETF_NAMES.get(s, s),
                "score": round(v, 4),
                "is_qdii": s in QDII_SYMBOLS,
                "premium_pct": round(prem_map[s], 2) if s in prem_map else None,
            }
            for s, v in ranked
        ],
        "actionable_orders": orders,
    }


def _default_live_config(capital: float, lookback: int = 25, top_k: int = 1, buffer_ratio: float = 0.20) -> CrossAssetConfig:
    return CrossAssetConfig(
        symbols=POOL_GLOBAL_9,
        lookback=lookback,
        top_k=top_k,
        min_hold_days=5,
        buffer_abs=0.10,
        buffer_ratio=buffer_ratio,
        slippage_bps=10.0,
        initial_capital=capital,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="v6.0 跨资产 ETF 轮动消融、压测与实盘信号生成")
    ap.add_argument("--snapshot", default=str(SNAPSHOT_PATH))
    ap.add_argument("--capital", type=float, default=13000.0)
    ap.add_argument("--lookback", type=int, default=25)
    ap.add_argument("--top-k", type=int, default=1)
    ap.add_argument("--buffer-ratio", type=float, default=0.20)
    ap.add_argument("--portfolio-json", default=None, help="实盘持仓、实时价与溢价率 JSON")
    ap.add_argument("--signal-only", action="store_true", help="仅生成最新 14:30 信号（跳过 8 年全量回测，耗时 <1s）")
    args = ap.parse_args()

    with open(args.snapshot, "rb") as f:
        feeds: Dict[str, pd.DataFrame] = pickle.load(f)

    capital = args.capital
    current_holds: Dict[str, int] = {}
    hold_ages: Dict[str, int] = {}
    live_premiums: Dict[str, float] = {}
    live_prices: Dict[str, float] = {}
    live_iopvs: Dict[str, float] = {}
    r4_holds: Dict[str, int] = {}
    r4_ages: Dict[str, int] = {}
    r4_capital: float = args.capital
    if args.portfolio_json:
        p_path = Path(args.portfolio_json)
        if p_path.exists():
            pdata = json.loads(p_path.read_text(encoding="utf-8"))
            if pdata.get("total_equity") is not None and float(pdata["total_equity"]) > 0:
                capital = float(pdata["total_equity"])
            elif pdata.get("capital") is not None and float(pdata["capital"]) > 0:
                capital = float(pdata["capital"])
            for sym, info in (pdata.get("positions") or {}).items():
                if isinstance(info, dict):
                    current_holds[sym] = int(info.get("shares") or info.get("quantity") or 0)
                    hold_ages[sym] = int(info.get("hold_days") or 0)
                else:
                    current_holds[sym] = int(info)
            if pdata.get("r4_equity") is not None and float(pdata["r4_equity"]) > 0:
                r4_capital = float(pdata["r4_equity"])
            for sym, info in (pdata.get("r4_positions") or {}).items():
                if isinstance(info, dict):
                    r4_holds[sym] = int(info.get("shares") or info.get("quantity") or 0)
                    r4_ages[sym] = int(info.get("hold_days") or 0)
                else:
                    r4_holds[sym] = int(info)
            raw_prems = pdata.get("live_premiums") or pdata.get("qdii_premiums") or {}
            live_premiums = {str(k): float(v) for k, v in raw_prems.items() if v is not None}
            live_prices = {str(k): float(v) for k, v in (pdata.get("live_prices") or {}).items() if v is not None}
            live_iopvs = {str(k): float(v) for k, v in (pdata.get("live_iopvs") or {}).items() if v is not None}

    if args.signal_only:
        from quant_research.backtest.risk_spectrum import build_r4_aggressive_etf_config

        live_cfg = _default_live_config(
            capital=capital, lookback=args.lookback, top_k=args.top_k, buffer_ratio=args.buffer_ratio
        )
        sig = generate_live_signal(
            feeds, live_cfg, capital=capital,
            current_holds=current_holds, hold_ages=hold_ages,
            qdii_premiums=live_premiums, live_prices=live_prices, live_iopvs=live_iopvs,
        )
        r4_cfg = build_r4_aggressive_etf_config(initial_capital=r4_capital)
        r4_sig = generate_live_signal(
            feeds, r4_cfg, capital=r4_capital,
            current_holds=r4_holds, hold_ages=r4_ages,
            qdii_premiums=live_premiums, live_prices=live_prices, live_iopvs=live_iopvs,
        )
        sig["r4_aggressive_signal"] = {
            "data_as_of": r4_sig["data_as_of"],
            "mode": r4_sig["mode"],
            "action_type": r4_sig["action_type"],
            "selected": r4_sig["selected"],
            "selected_ref_prices": {
                str(o["symbol"]): float(o["ref_price"])
                for o in (r4_sig.get("actionable_orders") or [])
                if o.get("symbol") and o.get("ref_price")
            },
            "blocked_high_premium": r4_sig["blocked_high_premium"],
            "blocked_missing_premium": r4_sig["blocked_missing_premium"],
            "blocked_intraday_crash": r4_sig["blocked_intraday_crash"],
            "qdii_substitutions": r4_sig["qdii_substitutions"],
            "ranked_scores": r4_sig["ranked_scores"][:5],
        }
        SIGNAL_PATH.write_text(json.dumps(sig, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(sig, ensure_ascii=False, indent=2))
        return 0

    experiments = [
        ("1. A股7池 无缓冲 0.2%滑点(基线)", CrossAssetConfig(
            symbols=POOL_ASHARE_7, lookback=20, top_k=1, min_hold_days=5,
            buffer_abs=0.0, buffer_ratio=0.0, slippage_bps=10.0, initial_capital=args.capital)),
        ("2. 跨资产9池 无缓冲 0.2%滑点", CrossAssetConfig(
            symbols=POOL_GLOBAL_9, lookback=20, top_k=1, min_hold_days=5,
            buffer_abs=0.0, buffer_ratio=0.0, slippage_bps=10.0, initial_capital=args.capital)),
        ("3. 跨资产9池 +缓冲带 0.2%滑点(v6主推)", CrossAssetConfig(
            symbols=POOL_GLOBAL_9, lookback=20, top_k=1, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.15, slippage_bps=10.0, initial_capital=args.capital)),
        ("4. 跨资产9池 +缓冲带 0.3%极限滑点", CrossAssetConfig(
            symbols=POOL_GLOBAL_9, lookback=20, top_k=1, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.15, slippage_bps=15.0, initial_capital=args.capital)),
        ("5. 跨资产9池 Top2 +缓冲带 0.2%滑点", CrossAssetConfig(
            symbols=POOL_GLOBAL_9, lookback=20, top_k=2, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.15, slippage_bps=10.0, initial_capital=args.capital)),
        ("6. 跨资产9池 lb=25 +缓冲带 0.2%滑点", CrossAssetConfig(
            symbols=POOL_GLOBAL_9, lookback=25, top_k=1, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.15, slippage_bps=10.0, initial_capital=args.capital)),
        ("7. 跨资产9池 周频(每5日) +缓冲 0.2%滑点", CrossAssetConfig(
            symbols=POOL_GLOBAL_9, lookback=25, top_k=1, rebalance_interval=5, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.15, slippage_bps=10.0, initial_capital=args.capital)),
        ("8. 跨资产10池(含医疗日经) +缓冲 0.2%滑点", CrossAssetConfig(
            symbols=POOL_GLOBAL_10_ALLWEATHER, lookback=20, top_k=1, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.15, slippage_bps=10.0, initial_capital=args.capital)),
        ("9. 跨资产10池 Top2 +缓冲 0.2%滑点", CrossAssetConfig(
            symbols=POOL_GLOBAL_10_ALLWEATHER, lookback=20, top_k=2, min_hold_days=5,
            buffer_abs=0.10, buffer_ratio=0.15, slippage_bps=10.0, initial_capital=args.capital)),
    ]

    print("=== v6.0 跨资产 ETF 消融与严苛滑点压测（2019-01..2026-12，次日开盘成交，华泰最低 ¥5）===")
    ablation_results = {}
    for label, cfg in experiments:
        res = run_cross_asset_backtest(feeds, cfg, start_date="2019-01-01", exec_price_col="open")
        s = res.to_summary_dict()
        ablation_results[label] = s
        print(fmt_row(label, s))

    # 样本内外切分（2019-2023 训练/前期 vs 2024-2026 近3年实盘期）+ 参数邻域稳健性（全用 0.2% 滑点）
    print("\n=== 参数邻域稳健性（跨资产9池，全部按次日开盘 + 0.2% 往返滑点 + 华泰最低 ¥5）===")
    grid_rows = []
    for lb in (18, 20, 25, 30):
        for tk in (1, 2):
            for buf in (0.0, 0.15, 0.25):
                cfg = CrossAssetConfig(
                    symbols=POOL_GLOBAL_9, lookback=lb, top_k=tk, min_hold_days=5,
                    buffer_abs=0.10 if buf > 0 else 0.0, buffer_ratio=buf,
                    slippage_bps=10.0, initial_capital=args.capital,
                )
                r_all = run_cross_asset_backtest(feeds, cfg, start_date="2019-01-01", exec_price_col="open")
                r_oos = run_cross_asset_backtest(feeds, cfg, start_date="2024-01-01", exec_price_col="open")
                row = {
                    "lb": lb, "top_k": tk, "buf": buf,
                    "all_cagr_pct": round(r_all.cagr * 100, 2),
                    "all_mdd_pct": round(r_all.max_drawdown * 100, 2),
                    "all_sharpe": round(r_all.sharpe, 2),
                    "all_tr_yr": round(r_all.trades_per_year, 1),
                    "oos24_26_cagr_pct": round(r_oos.cagr * 100, 2),
                    "oos24_26_mdd_pct": round(r_oos.max_drawdown * 100, 2),
                }
                grid_rows.append(row)
                print(
                    f"  lb={lb:2d} top={tk} buf={buf:.2f} | 8Y CAGR={row['all_cagr_pct']:+6.2f}% "
                    f"MDD={row['all_mdd_pct']:+6.1f}% SR={row['all_sharpe']:+.2f} tr/yr={row['all_tr_yr']:4.1f} "
                    f"| 24-26 CAGR={row['oos24_26_cagr_pct']:+6.2f}% MDD={row['oos24_26_mdd_pct']:+6.1f}%"
                )

    # 输出今日可执行信号与涨乐条件单参数
    primary_cfg = experiments[2][1]
    sig = generate_live_signal(feeds, primary_cfg, capital=args.capital)
    SIGNAL_PATH.write_text(json.dumps(sig, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "snapshot": str(args.snapshot),
        "capital": args.capital,
        "exec_price_col": "open",
        "ablation": ablation_results,
        "robustness_grid": grid_rows,
        "grid_summary": {
            "total_configs": len(grid_rows),
            "positive_8y_cagr_count": sum(1 for r in grid_rows if r["all_cagr_pct"] > 0),
            "median_8y_cagr_pct": round(float(np.median([r["all_cagr_pct"] for r in grid_rows])), 2),
            "median_8y_mdd_pct": round(float(np.median([r["all_mdd_pct"] for r in grid_rows])), 2),
            "median_oos24_26_cagr_pct": round(float(np.median([r["oos24_26_cagr_pct"] for r in grid_rows])), 2),
        },
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nReport saved: {REPORT_PATH}")
    print(f"Latest signal saved: {SIGNAL_PATH}")
    print("\n=== 今日最新信号（含华泰涨乐条件单参数）===")
    print(json.dumps(sig, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
