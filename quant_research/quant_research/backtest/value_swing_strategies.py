# -*- coding: utf-8 -*-
"""价值投资 2.0（V2）与主板基本面锚定波段（SW）严格 PIT 回测引擎

设计原则（100% 与主引擎 B1 / C3 / V1-E 同口径，严禁未来函数与事后拟合）：
1. 仅限主板 A 股（600/601/603/605/000/001/002/003），涵盖退市股，按 `namechange` 历史剔除 ST/*ST/退市警示；
2. 资金与成本：¥13,000、100 股整手、华泰不免五最低 ¥5 佣金（万 0.845）、历史真实印花税（2023-08-28 前千一后万五）、
   A 股差别化红利个税（≤1 月 20%、1 月~1 年 10%、>1 年免税）、双边 0.2% 滑点；
3. 严格 Point-in-Time（PIT）：
   - 回购金额仅采用 `proc in ("完成", "实施", "停止")` 且 `end_date` 非空、`amount > 0` 的已实施累计进度公告，
     绝不使用 `预案`/`股东大会通过`（防 Tushare 事后回填最终完成金额）；生效日取 `max(ann_date, end_date) <= signal_date`，
     并在过去 365 自然日内取单次最大累计进度金额（防同一回购计划逐日进度公告重复累加）；
   - 季报业绩拐点严格过滤 `ann_date <= signal_date`；
   - 波段策略的基本面安全池按月度 `signal_date < trade_date` 滞后刷新，市场宽度仅用当日及之前收盘价计算，次日 09:30 开盘撮合，
     开盘涨停/高开超阈值跳过、跌停/停牌顺延。
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from quant_research.backtest.experimental_stock_strategies import (
    FIN_RE_INDUSTRIES,
    ExperimentalResult,
    prepare_pit_value_records,
)
from quant_research.backtest.high_dividend_momentum import (
    _build_st_lookup,
    _is_st_on_date,
    _prepare_pit_financials,
    dividend_tax_rate,
    is_main_board,
    latest_pit_ni_ocf,
    stamp_duty_rate,
)

# ============================================================================
# 1. 严格 PIT 辅助索引：已完成/实施回购（股东总回报） & 单季业绩加速拐点
# ============================================================================

_VALID_BUYBACK_PROCS = frozenset({"完成", "实施", "停止"})


@lru_cache(maxsize=4096)
def _date_minus_days(ymd: str, days: int) -> str:
    return (pd.Timestamp(ymd) - pd.Timedelta(days=days)).strftime("%Y%m%d")


def build_pit_buyback_lookup(
    repurchase_df: Optional[pd.DataFrame],
) -> Dict[str, List[Tuple[str, float]]]:
    """构造严格 PIT 回购现金查询表：ts_code -> [(eff_date, amount_yuan)]（按 eff_date 升序）。

    防前视要点：
    1. 仅保留 `proc in ("完成", "实施", "停止")` 且 `end_date` 有效、`amount > 0` 的已落地进度行；
       同时纳入 `实施` 与 `停止` 消除仅筛 `完成` 带来的事后完成幸存者偏差；
    2. 生效日 `eff_date = max(ann_date, end_date)`（处理少数周末公告 `end_date > ann_date`）。
    """
    out: Dict[str, List[Tuple[str, float]]] = {}
    if repurchase_df is None or repurchase_df.empty:
        return out
    df = repurchase_df.copy()
    df["proc_str"] = df["proc"].fillna("").astype(str).str.strip()
    df = df[df["proc_str"].isin(_VALID_BUYBACK_PROCS)]
    if df.empty:
        return out
    for r in df.itertuples(index=False):
        sym = str(getattr(r, "ts_code", "") or "")
        if not is_main_board(sym):
            continue
        ann = str(getattr(r, "ann_date", "") or "").strip()
        end_d = str(getattr(r, "end_date", "") or "").strip()
        if len(ann) != 8 or len(end_d) != 8 or ann == "nan" or end_d == "nan":
            continue
        try:
            amt = float(getattr(r, "amount", np.nan))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(amt) or amt <= 0.0:
            continue
        eff = max(ann, end_d)
        out.setdefault(sym, []).append((eff, amt))
    for sym in out:
        out[sym].sort(key=lambda x: x[0])
    return out


def trailing_pit_buyback_yuan(
    buyback_lookup: Dict[str, List[Tuple[str, float]]],
    ts_code: str,
    signal_date: str,
    lookback_days: int = 365,
) -> float:
    """返回截至 signal_date 过去 lookback_days 自然日内已公告执行的最大累计回购金额（元）。

    取 max 而非 sum，避免 Tushare 同一回购计划逐日/逐月进度披露的累计金额被重复相加。
    """
    recs = buyback_lookup.get(ts_code)
    if not recs:
        return 0.0
    cutoff_str = _date_minus_days(signal_date, lookback_days)
    best = 0.0
    for eff, amt in recs:
        if eff > signal_date:
            break
        if eff > cutoff_str and amt > best:
            best = amt
    return best


def build_pit_quarterly_inflection_lookup(
    fina_q_df: Optional[pd.DataFrame],
) -> Dict[str, List[Tuple[str, str, float, float, float]]]:
    """构造严格 PIT 季报业绩拐点索引：ts_code -> [(ann_date, end_date, roe_dt, q_profit_yoy, q_profit_qoq)]。"""
    out: Dict[str, List[Tuple[str, str, float, float, float]]] = {}
    if fina_q_df is None or fina_q_df.empty:
        return out
    df = fina_q_df.copy()
    df["ann_str"] = df["ann_date"].fillna("").astype(str).str.strip()
    df["end_str"] = df["end_date"].fillna("").astype(str).str.strip()
    df = df[(df["ann_str"].str.len() == 8) & (df["end_str"].str.len() == 8)]
    df = df.sort_values(["ts_code", "ann_str", "end_str"])

    def _f(v: Any) -> float:
        try:
            x = float(v)
            return x if math.isfinite(x) else float("nan")
        except (TypeError, ValueError):
            return float("nan")

    for r in df.itertuples(index=False):
        sym = str(getattr(r, "ts_code", "") or "")
        if not is_main_board(sym):
            continue
        roe_dt = _f(getattr(r, "roe_dt", np.nan))
        qyoy = _f(getattr(r, "q_profit_yoy", np.nan))
        qqoq = _f(getattr(r, "q_profit_qoq", np.nan))
        if not (math.isfinite(roe_dt) and math.isfinite(qyoy) and math.isfinite(qqoq)):
            continue
        out.setdefault(sym, []).append((str(r.ann_str), str(r.end_str), roe_dt, qyoy, qqoq))
    return out


def latest_pit_quarterly_inflection(
    q_inf_lookup: Dict[str, List[Tuple[str, str, float, float, float]]],
    ts_code: str,
    signal_date: str,
    max_stale_days: int = 210,
) -> Optional[Tuple[str, float, float, float]]:
    """返回 ann_date <= signal_date 且报告期不超过 max_stale_days 的最新单季业绩指标。"""
    recs = q_inf_lookup.get(ts_code)
    if not recs:
        return None
    best: Optional[Tuple[str, str, float, float, float]] = None
    for rec in recs:
        if rec[0] <= signal_date:
            # 取最新报告期（同报告期以已公告最新为准）
            if best is None or rec[1] >= best[1]:
                best = rec
        else:
            break
    if best is None:
        return None
    if best[1] < _date_minus_days(signal_date, max_stale_days):
        return None
    return (best[1], best[2], best[3], best[4])


# ============================================================================
# 2. Family V2：价值投资 2.0（股东总回报 / 深度低估+业绩加速拐点）
# ============================================================================

@dataclass(frozen=True)
class ValueV2Config:
    name: str = "V2-A 股东总回报+6M趋势(季频Top2)"
    mode: str = "shareholder_yield_trend"  # "shareholder_yield_trend" | "shareholder_yield_left" | "deep_value_inflection"
    top_k: int = 2
    rebalance_every_months: int = 3
    initial_capital: float = 13000.0
    min_years_listed: int = 3
    min_total_mv_yi: float = 50.0
    min_daily_amount_wan: float = 3000.0
    max_stock_price: float = 45.0
    max_pe_ttm: float = 15.0
    max_pb: float = 1.5                # 仅 deep_value_inflection 生效
    max_debt_to_assets: float = 65.0
    max_goodwill_to_equity: float = 0.15
    require_short_debt_covered: bool = True
    exclude_fin_re: bool = True
    # 股东总回报参数
    min_shareholder_yield: float = 0.04  # 股息率 + 回购率 >= 4%
    max_buyback_yield_cap: float = 0.10  # 回购率上限 10%（防极端值）
    max_payout_ratio: float = 1.0
    momentum_months: int = 6
    # 季报业绩拐点参数（仅 deep_value_inflection 生效）
    min_q_profit_yoy: float = 15.0     # 单季归母净利同比 >= +15%
    min_q_profit_qoq: float = 0.0      # 单季归母净利环比 > 0%
    rebalance_buffer_rank: int = 4
    max_per_industry: Optional[int] = 1
    exclude_symbols: Tuple[str, ...] = ()
    commission_rate: float = 0.0000845
    min_commission: float = 5.0
    slippage_bps: float = 10.0
    lot_size: int = 100
    dividend_tax_enabled: bool = True


def select_v2_candidates_pit(
    signal_date: str,
    db_df: pd.DataFrame,
    adj_price_now: Dict[str, float],
    adj_price_prev: Dict[str, float],
    pit_value: Dict[str, List[Dict[str, Any]]],
    buyback_lookup: Dict[str, List[Tuple[str, float]]],
    q_inf_lookup: Dict[str, List[Tuple[str, str, float, float, float]]],
    st_lookup: Dict[str, List[Tuple[str, str, str]]],
    name_map: Dict[str, str],
    ind_map: Dict[str, str],
    list_date_map: Dict[str, str],
    cfg: ValueV2Config,
    daily_amount_qian: Optional[Dict[str, float]] = None,
) -> List[Dict[str, Any]]:
    """严格 PIT 筛选与打分 V2 价值投资候选股。"""
    if db_df is None or db_df.empty:
        return []
    df = db_df[db_df["ts_code"].map(is_main_board)].copy()
    df = df[
        (df["pe_ttm"].fillna(-1.0) > 0.0)
        & (df["pe_ttm"].fillna(9999.0) <= cfg.max_pe_ttm)
        & (df["total_mv"].fillna(0.0) >= cfg.min_total_mv_yi * 1e4)
        & (df["close"].fillna(9999.0) > 0.0)
        & (df["close"].fillna(9999.0) <= cfg.max_stock_price)
    ]
    if cfg.mode == "deep_value_inflection":
        df = df[(df["pb"].fillna(-1.0) > 0.0) & (df["pb"].fillna(9999.0) <= cfg.max_pb)]
    if df.empty:
        return []

    sig_year = int(signal_date[:4])
    min_list_ymd = f"{sig_year - cfg.min_years_listed}{signal_date[4:]}"
    excl_set = set(cfg.exclude_symbols) if cfg.exclude_symbols else set()

    rows: List[Dict[str, Any]] = []
    for r in df.itertuples(index=False):
        code = str(r.ts_code)
        if excl_set and code in excl_set:
            continue
        if _is_st_on_date(code, signal_date, st_lookup, name_map.get(code, "")):
            continue
        ld = list_date_map.get(code, "")
        if ld and ld > min_list_ymd:
            continue
        ind = ind_map.get(code, "")
        if cfg.exclude_fin_re and ind in FIN_RE_INDUSTRIES:
            continue
        if cfg.min_daily_amount_wan > 0 and daily_amount_qian is not None:
            amt_q = daily_amount_qian.get(code, 0.0)
            if not math.isfinite(amt_q) or amt_q < cfg.min_daily_amount_wan * 10.0:
                continue

        recs = [x for x in (pit_value.get(code) or []) if x["ann_date"] <= signal_date]
        if not recs:
            continue
        latest = recs[-1]
        if not math.isfinite(latest["debt_to_assets"]) or latest["debt_to_assets"] > cfg.max_debt_to_assets:
            continue
        if latest["goodwill_to_equity"] > cfg.max_goodwill_to_equity:
            continue
        if cfg.require_short_debt_covered and latest["money_cap"] < latest["short_debt"]:
            continue
        if latest["ni"] <= 0.0 or latest["ocf"] <= 0.0 or latest["ocf"] < latest["ni"] or latest["fcf"] <= 0.0:
            continue

        mv_yuan = float(r.total_mv) * 10000.0
        pe = float(r.pe_ttm)
        pb_raw = float(r.pb) if pd.notna(r.pb) else 99.0
        pb = pb_raw if (math.isfinite(pb_raw) and pb_raw > 0.0) else 99.0
        dv_pct = float(r.dv_ttm) if pd.notna(r.dv_ttm) and math.isfinite(float(r.dv_ttm)) else 0.0
        dv_yield = max(dv_pct, 0.0) / 100.0

        if cfg.mode in ("shareholder_yield_trend", "shareholder_yield_left"):
            implied_div = dv_yield * mv_yuan
            if implied_div / latest["ni"] > cfg.max_payout_ratio:
                continue
            bb_yuan = trailing_pit_buyback_yuan(buyback_lookup, code, signal_date, lookback_days=365)
            bb_yield = min(bb_yuan / mv_yuan, cfg.max_buyback_yield_cap) if mv_yuan > 0 else 0.0
            sh_yield = dv_yield + bb_yield
            if sh_yield < cfg.min_shareholder_yield:
                continue
            mom = 0.0
            if cfg.mode == "shareholder_yield_trend":
                p_now = adj_price_now.get(code)
                p_prev = adj_price_prev.get(code)
                if p_now is None or p_prev is None or p_prev <= 0:
                    continue
                mom = p_now / p_prev - 1.0
                if mom <= 0.0:
                    continue
            rows.append({
                "ts_code": code, "industry": ind, "close": float(r.close),
                "pe_ttm": pe, "pb": pb, "dv_yield_pct": dv_yield * 100.0,
                "buyback_yield_pct": bb_yield * 100.0,
                "shareholder_yield_pct": sh_yield * 100.0,
                "mom": mom,
            })

        elif cfg.mode == "deep_value_inflection":
            qi = latest_pit_quarterly_inflection(q_inf_lookup, code, signal_date)
            if qi is None:
                continue
            _q_end, roe_dt, qyoy, qqoq = qi
            if roe_dt <= 0.0 or qyoy < cfg.min_q_profit_yoy or qqoq <= cfg.min_q_profit_qoq:
                continue
            rows.append({
                "ts_code": code, "industry": ind, "close": float(r.close),
                "pe_ttm": pe, "pb": pb, "inv_pb": 1.0 / pb,
                "q_profit_yoy": min(qyoy, 200.0), "q_profit_qoq": qqoq,
                "roe_dt": roe_dt, "dv_yield_pct": dv_yield * 100.0,
            })

    if not rows:
        return []
    cdf = pd.DataFrame(rows)
    if cfg.mode == "shareholder_yield_trend":
        cdf["score"] = cdf["shareholder_yield_pct"].rank(pct=True) * 0.60 + cdf["mom"].rank(pct=True) * 0.40
    elif cfg.mode == "shareholder_yield_left":
        cdf["score"] = cdf["shareholder_yield_pct"].rank(pct=True)
    elif cfg.mode == "deep_value_inflection":
        cdf["score"] = cdf["inv_pb"].rank(pct=True) * 0.50 + cdf["q_profit_yoy"].rank(pct=True) * 0.50
    cdf = cdf.sort_values("score", ascending=False).reset_index(drop=True)
    return cdf.to_dict("records")


def run_v2_value_backtest(
    div_snap: Dict[str, Any],
    val_snap: Dict[str, Any],
    r5_snap: Dict[str, Any],
    cfg: ValueV2Config,
    start_ym: str = "201901",
    precomputed: Optional[Dict[str, Any]] = None,
) -> ExperimentalResult:
    """运行 V2 价值投资严格 PIT 月度盯市、季频/双月调仓回测（100% 复用 V1-E 撮合与分红税口径）。"""
    month_pairs = div_snap["month_pairs"]
    daily_basic_map = div_snap["daily_basic"]
    daily_map = div_snap["daily"]
    adj_map = div_snap["adj_factor"]
    sb = div_snap["stock_basic"]
    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    ind_map = dict(zip(sb["ts_code"].astype(str), sb.get("industry", pd.Series([""] * len(sb))).astype(str)))
    list_date_map = dict(zip(sb["ts_code"].astype(str), sb.get("list_date", pd.Series([""] * len(sb))).astype(str)))

    if precomputed is not None:
        st_lookup = precomputed["st_lookup"]
        pit_value = precomputed["pit_value"]
        buyback_lookup = precomputed["buyback_lookup"]
        q_inf_lookup = precomputed["q_inf_lookup"]
        adj_close_by_sig = precomputed["adj_close_by_sig"]
    else:
        st_lookup = _build_st_lookup(div_snap["namechange"])
        pit_value = prepare_pit_value_records(
            val_snap.get("income_annual") if isinstance(val_snap.get("income_annual"), pd.DataFrame) and not val_snap["income_annual"].empty else div_snap["income_annual"],
            val_snap["balancesheet_annual"],
            val_snap["cashflow_annual"],
            val_snap["fina_quality_annual"],
        )
        buyback_lookup = build_pit_buyback_lookup(val_snap.get("repurchase"))
        q_inf_lookup = build_pit_quarterly_inflection_lookup(r5_snap.get("fina_indicator_quarterly"))
        adj_close_by_sig = []
        for mp in month_pairs:
            sig_d = mp["signal_date"]
            d_df = daily_map.get(sig_d)
            a_df = adj_map.get(sig_d)
            if d_df is None or a_df is None or d_df.empty or a_df.empty:
                adj_close_by_sig.append({})
                continue
            m = d_df[["ts_code", "close"]].merge(a_df[["ts_code", "adj_factor"]], on="ts_code", how="inner")
            adj_close_by_sig.append(dict(zip(m["ts_code"].astype(str), (m["close"] * m["adj_factor"]).astype(float))))

    cash = float(cfg.initial_capital)
    holds: Dict[str, Dict[str, Any]] = {}
    trade_log: List[Dict[str, Any]] = []
    exit_attr: Dict[str, int] = {}
    total_comm = 0.0
    total_stamp = 0.0
    total_div_tax = 0.0
    total_trades = 0
    periods_in_cash = 0
    nav_dates: List[pd.Timestamp] = []
    nav_vals: List[float] = []
    slip = cfg.slippage_bps / 10000.0
    months_since_rebal = cfg.rebalance_every_months

    for idx, mp in enumerate(month_pairs):
        ym = mp["ym"]
        if ym < start_ym:
            continue
        sig_d = mp["signal_date"]
        exec_d = mp["exec_date"]
        exec_df = daily_map.get(exec_d)
        exec_adj_df = adj_map.get(exec_d)
        if exec_df is None or exec_df.empty:
            continue

        exec_open = dict(zip(exec_df["ts_code"].astype(str), exec_df["open"].astype(float)))
        exec_close = dict(zip(exec_df["ts_code"].astype(str), exec_df["close"].astype(float)))
        exec_adj = (
            dict(zip(exec_adj_df["ts_code"].astype(str), exec_adj_df["adj_factor"].astype(float)))
            if exec_adj_df is not None and not exec_adj_df.empty else {}
        )
        prev_adj_close_map = adj_close_by_sig[idx]

        def _open_ret_vs_prev(sym: str, op_val: float) -> Optional[float]:
            prev_ac = prev_adj_close_map.get(sym)
            af_e = exec_adj.get(sym)
            if prev_ac and prev_ac > 0 and af_e and af_e > 0:
                return (op_val * af_e) / prev_ac - 1.0
            return None

        # 分红除权与差别化红利税
        for sym, pos in list(holds.items()):
            pos["hold_months"] += 1
            cur_af = exec_adj.get(sym)
            prev_af = pos["last_adj_factor"]
            if cur_af and prev_af and cur_af > prev_af * 1.0005:
                ratio = cur_af / prev_af
                if cfg.dividend_tax_enabled:
                    px_ref = exec_open.get(sym) or pos["last_close"]
                    div_val = pos["shares"] * px_ref * (ratio - 1.0)
                    dtax = div_val * dividend_tax_rate(pos["hold_months"])
                    cash -= dtax
                    total_div_tax += dtax
                pos["shares"] = pos["shares"] * ratio
                pos["last_adj_factor"] = cur_af
            if sym in exec_close:
                pos["last_close"] = exec_close[sym]

        do_rebal = (months_since_rebal >= cfg.rebalance_every_months) or (not holds)
        if do_rebal:
            db_df = daily_basic_map.get(sig_d)
            sig_daily = daily_map.get(sig_d)
            amt_map = (
                dict(zip(sig_daily["ts_code"].astype(str), sig_daily["amount"].astype(float)))
                if sig_daily is not None and not sig_daily.empty and "amount" in sig_daily.columns else None
            )
            prev_idx = max(0, idx - cfg.momentum_months)
            cands = select_v2_candidates_pit(
                sig_d, db_df, adj_close_by_sig[idx], adj_close_by_sig[prev_idx],
                pit_value, buyback_lookup, q_inf_lookup, st_lookup, name_map, ind_map,
                list_date_map, cfg, daily_amount_qian=amt_map,
            )
            keep_pool = [c["ts_code"] for c in cands[: cfg.top_k + cfg.rebalance_buffer_rank]]
            targets: List[str] = []
            ind_counts: Dict[str, int] = {}

            def _try_add(sym: str) -> bool:
                if sym in targets or len(targets) >= cfg.top_k:
                    return False
                ind = ind_map.get(sym, "")
                if cfg.max_per_industry is not None and ind and ind_counts.get(ind, 0) >= cfg.max_per_industry:
                    return False
                targets.append(sym)
                if ind:
                    ind_counts[ind] = ind_counts.get(ind, 0) + 1
                return True

            for sym in list(holds.keys()):
                if sym in keep_pool:
                    _try_add(sym)
            for c in cands:
                if len(targets) >= cfg.top_k:
                    break
                _try_add(c["ts_code"])

            s_rate = stamp_duty_rate(exec_d)
            for sym in list(holds.keys()):
                if sym in targets:
                    continue
                op = exec_open.get(sym)
                open_ret = _open_ret_vs_prev(sym, op) if (op and op > 0) else None
                if op is None or op <= 0 or (open_ret is not None and open_ret <= -0.098):
                    exit_attr["limit_down_blocked"] = exit_attr.get("limit_down_blocked", 0) + 1
                    continue
                pos = holds.pop(sym)
                sell_px = op * (1.0 - slip)
                notional = pos["shares"] * sell_px
                comm = max(notional * cfg.commission_rate, cfg.min_commission)
                stamp = notional * s_rate
                cash += notional - comm - stamp
                total_comm += comm
                total_stamp += stamp
                total_trades += 1
                pnl_yuan = (notional - comm - stamp) - pos["entry_cost_yuan"]
                pnl_pct = pnl_yuan / max(pos["entry_cost_yuan"], 1.0) * 100.0
                exit_attr["rebalance"] = exit_attr.get("rebalance", 0) + 1
                trade_log.append({
                    "date": exec_d, "side": "SELL", "symbol": sym,
                    "shares": round(pos["shares"], 1), "price": round(sell_px, 3),
                    "fee": round(comm + stamp, 2), "reason": "rebalance",
                    "hold_days": pos["hold_months"] * 21,
                    "pnl_pct": round(pnl_pct, 2), "pnl_yuan": round(pnl_yuan, 2),
                })

            to_buy = [s for s in targets if s not in holds]
            for j, sym in enumerate(to_buy):
                op = exec_open.get(sym)
                af = exec_adj.get(sym, 1.0)
                open_ret = _open_ret_vs_prev(sym, op) if (op and op > 0) else None
                if op is None or op <= 0 or (open_ret is not None and open_ret >= 0.098):
                    exit_attr["limit_up_or_gap_skipped"] = exit_attr.get("limit_up_or_gap_skipped", 0) + 1
                    continue
                rem = len(to_buy) - j
                budget = cash / max(rem, 1)
                buy_px = op * (1.0 + slip)
                lots = int(max(budget - cfg.min_commission, 0.0) // (buy_px * cfg.lot_size))
                while lots > 0:
                    sh = lots * cfg.lot_size
                    notional = sh * buy_px
                    comm = max(notional * cfg.commission_rate, cfg.min_commission)
                    if notional + comm <= cash:
                        break
                    lots -= 1
                if lots <= 0:
                    continue
                sh = lots * cfg.lot_size
                notional = sh * buy_px
                comm = max(notional * cfg.commission_rate, cfg.min_commission)
                cash -= notional + comm
                total_comm += comm
                total_trades += 1
                holds[sym] = {
                    "shares": float(sh),
                    "entry_cost_yuan": notional + comm,
                    "last_adj_factor": float(af),
                    "hold_months": 0,
                    "last_close": exec_close.get(sym, op),
                }
                trade_log.append({
                    "date": exec_d, "side": "BUY", "symbol": sym,
                    "shares": sh, "price": round(buy_px, 3),
                    "fee": round(comm, 2), "reason": cfg.mode,
                })
            months_since_rebal = 0
        months_since_rebal += 1

        if not holds:
            periods_in_cash += 1

        mark_d = month_pairs[idx + 1]["signal_date"] if idx + 1 < len(month_pairs) else exec_d
        mark_df = daily_map.get(mark_d)
        mark_adj_df = adj_map.get(mark_d)
        mark_close = (
            dict(zip(mark_df["ts_code"].astype(str), mark_df["close"].astype(float)))
            if mark_df is not None and not mark_df.empty else {}
        )
        mark_adj = (
            dict(zip(mark_adj_df["ts_code"].astype(str), mark_adj_df["adj_factor"].astype(float)))
            if mark_adj_df is not None and not mark_adj_df.empty else {}
        )
        val = cash
        for sym, pos in holds.items():
            px = mark_close.get(sym, pos["last_close"])
            af_now = mark_adj.get(sym, pos["last_adj_factor"])
            ratio = (af_now / pos["last_adj_factor"]) if (af_now and pos["last_adj_factor"] > 0) else 1.0
            val += pos["shares"] * ratio * px
        nav_dates.append(pd.Timestamp(mark_d))
        nav_vals.append(round(val, 2))

    eq = pd.Series(nav_vals, index=pd.DatetimeIndex(nav_dates)).sort_index()
    eq = eq[~eq.index.duplicated(keep="last")]
    return ExperimentalResult(
        name=cfg.name,
        equity_curve=eq,
        trade_log=trade_log,
        exit_attribution=exit_attr,
        total_commission=total_comm,
        total_stamp_duty=total_stamp,
        total_div_tax=total_div_tax,
        total_trades=total_trades,
        periods_in_cash=periods_in_cash,
        total_periods=len(nav_vals),
        freq_per_year=12.0,
    )


# ============================================================================
# 3. Family SW：主板基本面安全池 + 逐日波段交易引擎（RSI2回踩 / 恐慌宽度 / 双周敏捷）
# ============================================================================

def select_safe_pool_on_date(
    signal_date: str,
    db_df: Optional[pd.DataFrame],
    pit_value: Dict[str, List[Dict[str, Any]]],
    pit_fin: Dict[str, List[Tuple[str, str, float, float]]],
    st_lookup: Dict[str, List[Tuple[str, str, str]]],
    name_map: Dict[str, str],
    ind_map: Dict[str, str],
    list_date_map: Dict[str, str],
) -> Dict[str, float]:
    """在单一 signal_date 上严格 PIT 筛选主板基本面安全池，返回 {ts_code: value_quality_score}。

    历史回测（`build_monthly_pit_safe_pool`）与前向实盘信号导出（`export_experimental_stock_signal.py`）
    共享此唯一实现，确保选股口径 100% 一致、零漂移。
    """
    sig_d = str(signal_date)
    if db_df is None or db_df.empty:
        return {}
    df = db_df[db_df["ts_code"].map(is_main_board)]
    df = df[
        (df["pe_ttm"].fillna(-1.0) > 0.0)
        & (df["pe_ttm"].fillna(9999.0) <= 20.0)
        & (df["total_mv"].fillna(0.0) >= 50.0 * 1e4)
        & (df["close"].fillna(9999.0) > 0.0)
        & (df["close"].fillna(9999.0) <= 50.0)
    ]
    sig_year = int(sig_d[:4])
    min_list_ymd = f"{sig_year - 3}{sig_d[4:]}"
    rows: List[Tuple[str, float, float, float]] = []
    for r in df.itertuples(index=False):
        code = str(r.ts_code)
        if _is_st_on_date(code, sig_d, st_lookup, name_map.get(code, "")):
            continue
        ld = list_date_map.get(code, "")
        if ld and ld > min_list_ymd:
            continue
        mv_yuan = float(r.total_mv) * 10000.0
        dv = float(r.dv_ttm) if pd.notna(r.dv_ttm) and math.isfinite(float(r.dv_ttm)) else 0.0
        pb_raw = float(r.pb) if pd.notna(r.pb) and math.isfinite(float(r.pb)) and float(r.pb) > 0 else 99.0
        ind = ind_map.get(code, "")

        passed = False
        nc_ratio = 0.0
        if ind not in FIN_RE_INDUSTRIES:
            recs = [x for x in (pit_value.get(code) or []) if x["ann_date"] <= sig_d]
            if recs:
                lt = recs[-1]
                if (
                    math.isfinite(lt["debt_to_assets"]) and lt["debt_to_assets"] <= 60.0
                    and lt["goodwill_to_equity"] <= 0.15
                    and lt["money_cap"] >= lt["short_debt"]
                    and lt["ni"] > 0.0 and lt["ocf"] >= lt["ni"] and lt["fcf"] > 0.0
                ):
                    nc_ratio = max(lt["net_cash"] / mv_yuan, 0.0) if mv_yuan > 0 else 0.0
                    roe_dt = lt["roe_dt"] if math.isfinite(lt["roe_dt"]) else 0.0
                    if dv >= 3.0 or nc_ratio >= 0.10 or roe_dt >= 10.0:
                        passed = True
        if not passed and dv >= 4.0:
            fin = latest_pit_ni_ocf(pit_fin, code, sig_d)
            if fin is not None:
                ni, ocf = fin
                if math.isfinite(ni) and math.isfinite(ocf) and ni > 0.0 and ocf >= ni:
                    if ((dv / 100.0) * mv_yuan) / ni <= 1.0:
                        passed = True
        if passed:
            rows.append((code, max(dv, 0.0), 1.0 / pb_raw, nc_ratio))

    if not rows:
        return {}
    pdf = pd.DataFrame(rows, columns=["ts_code", "dv", "inv_pb", "nc_ratio"])
    pdf["val_score"] = (
        pdf["dv"].rank(pct=True) * 0.40
        + pdf["inv_pb"].rank(pct=True) * 0.30
        + pdf["nc_ratio"].rank(pct=True) * 0.30
    )
    return dict(zip(pdf["ts_code"], pdf["val_score"].astype(float)))


def build_monthly_pit_safe_pool(
    div_snap: Dict[str, Any],
    val_snap: Dict[str, Any],
    pit_value: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    st_lookup: Optional[Dict[str, List[Tuple[str, str, str]]]] = None,
) -> Dict[str, Dict[str, float]]:
    """构建按月刷新的主板基本面安全池：signal_date -> {ts_code: value_quality_score}。"""
    month_pairs = div_snap["month_pairs"]
    daily_basic_map = div_snap["daily_basic"]
    sb = div_snap["stock_basic"]
    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    ind_map = dict(zip(sb["ts_code"].astype(str), sb.get("industry", pd.Series([""] * len(sb))).astype(str)))
    list_date_map = dict(zip(sb["ts_code"].astype(str), sb.get("list_date", pd.Series([""] * len(sb))).astype(str)))
    if st_lookup is None:
        st_lookup = _build_st_lookup(div_snap["namechange"])
    if pit_value is None:
        pit_value = prepare_pit_value_records(
            val_snap.get("income_annual") if isinstance(val_snap.get("income_annual"), pd.DataFrame) and not val_snap["income_annual"].empty else div_snap["income_annual"],
            val_snap["balancesheet_annual"],
            val_snap["cashflow_annual"],
            val_snap["fina_quality_annual"],
        )
    pit_fin = _prepare_pit_financials(div_snap["income_annual"], div_snap["cashflow_annual"])

    pool_by_sig: Dict[str, Dict[str, float]] = {}
    for mp in month_pairs:
        sig_d = str(mp["signal_date"])
        pool_by_sig[sig_d] = select_safe_pool_on_date(
            sig_d, daily_basic_map.get(sig_d), pit_value, pit_fin, st_lookup, name_map, ind_map, list_date_map
        )
    return pool_by_sig


def build_swing_daily_store(
    daily_df: pd.DataFrame,
    csi300_df: pd.DataFrame,
) -> Dict[str, Any]:
    """预处理主板波段逐日矩阵（MA5/10/20/60、RSI2、ATR14、ret_5d/10d/20d/120d 与主板市场宽度）。"""
    df = daily_df.sort_values(["ts_code", "trade_date"]).reset_index(drop=True)
    af = df["adj_factor"].astype(np.float64)
    df["adj_close"] = (df["close"].astype(np.float64) * af).astype(np.float64)
    df["adj_high"] = (df["high"].astype(np.float64) * af).astype(np.float64)
    df["adj_low"] = (df["low"].astype(np.float64) * af).astype(np.float64)
    df["adj_pre_close"] = (df["pre_close"].astype(np.float64) * af).astype(np.float64)

    tr1 = df["adj_high"] - df["adj_low"]
    tr2 = (df["adj_high"] - df["adj_pre_close"]).abs()
    tr3 = (df["adj_low"] - df["adj_pre_close"]).abs()
    df["adj_tr"] = np.maximum(tr1, np.maximum(tr2, tr3))

    g = df.groupby("ts_code", sort=False)
    df["atr14"] = g["adj_tr"].rolling(14, min_periods=14).mean().droplevel(0)
    df["amt_ma20"] = g["amount"].rolling(20, min_periods=15).mean().droplevel(0)
    df["ma5"] = g["adj_close"].rolling(5, min_periods=5).mean().droplevel(0)
    df["ma10"] = g["adj_close"].rolling(10, min_periods=10).mean().droplevel(0)
    df["ma20"] = g["adj_close"].rolling(20, min_periods=20).mean().droplevel(0)
    df["ma60"] = g["adj_close"].rolling(60, min_periods=60).mean().droplevel(0)

    # 向量化 Connors RSI-2（Wilder alpha=0.5，完全在 C 引擎运行，严格无前视）
    delta = df["adj_close"] - g["adj_close"].shift(1)
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.groupby(df["ts_code"], sort=False).ewm(alpha=0.5, adjust=False, min_periods=2).mean().droplevel(0)
    avg_loss = loss.groupby(df["ts_code"], sort=False).ewm(alpha=0.5, adjust=False, min_periods=2).mean().droplevel(0)
    denom = avg_gain + avg_loss
    rsi2 = np.where(denom > 1e-12, 100.0 * avg_gain / denom, 50.0)
    rsi2 = np.where(g.cumcount() < 2, np.nan, rsi2)
    df["rsi2"] = rsi2.astype(np.float64)

    df["ret_5d"] = df["adj_close"] / g["adj_close"].shift(5) - 1.0
    df["ret_10d"] = df["adj_close"] / g["adj_close"].shift(10) - 1.0
    df["ret_20d"] = df["adj_close"] / g["adj_close"].shift(20) - 1.0
    df["ret_120d"] = df["adj_close"] / g["adj_close"].shift(120) - 1.0

    # 每日主板市场宽度：当日有效计算了 MA20 的主板股票中，收盘站上 MA20 的比例（严格当日收盘可见）
    valid_b = df["ma20"].notna()
    df["_above_ma20"] = (df["adj_close"] > df["ma20"]).astype(np.float64)
    breadth_series = df.loc[valid_b].groupby("trade_date")["_above_ma20"].mean()
    breadth_map: Dict[str, float] = {str(k): float(v) for k, v in breadth_series.items()}
    df = df.drop(columns=["_above_ma20"])

    idx = csi300_df.sort_values("trade_date").reset_index(drop=True).copy()
    idx["ma20"] = idx["close"].rolling(20, min_periods=20).mean()
    idx["ma60"] = idx["close"].rolling(60, min_periods=60).mean()
    csi_map: Dict[str, Dict[str, float]] = {}
    for r in idx.itertuples(index=False):
        csi_map[str(r.trade_date)] = {
            "close": float(r.close),
            "ma20": float(r.ma20) if pd.notna(r.ma20) else float("nan"),
            "ma60": float(r.ma60) if pd.notna(r.ma60) else float("nan"),
        }

    dates = sorted(df["trade_date"].astype(str).unique().tolist())
    by_date: Dict[str, pd.DataFrame] = {
        str(dt): grp.set_index("ts_code", drop=False)
        for dt, grp in df.groupby("trade_date", sort=False)
    }
    return {"dates": dates, "by_date": by_date, "csi300": csi_map, "breadth_ma20": breadth_map}


@dataclass(frozen=True)
class SwingConfig:
    name: str = "SW-A 优质基本面趋势回踩RSI2(Top2)"
    mode: str = "pullback_rsi2"        # "pullback_rsi2" | "breadth_panic_left" | "breadth_panic_turn" | "biweekly_valmom_swing"
    top_k: int = 2
    initial_capital: float = 13000.0
    max_stock_price: float = 45.0
    min_amt_ma20_qian: float = 50000.0  # 20 日均成交额 >= 5000 万（千元）
    max_open_gap: float = 0.04         # 次日高开 >4% 或涨停跳过不追
    max_per_industry: Optional[int] = 1
    # 通用风控与持仓周期
    hard_stop_pct: float = 0.08
    trailing_atr_mult: float = 0.0     # >0 时启用 ATR 追踪止损
    max_hold_days: int = 20            # >0 时启用最大持有天数时间止损
    min_hold_for_tp: int = 2           # 止盈最少持有交易日
    # SW-A 回踩参数
    regime_ma: Optional[str] = "ma60"
    entry_rsi2_max: float = 15.0
    entry_ret5d_max: float = -0.02
    exit_rsi2_min: float = 75.0
    # SW-B 市场宽度恐慌参数
    panic_breadth_threshold: float = 0.12
    turn_breadth_floor: float = 0.15
    turn_breadth_rebound: float = 0.03
    exit_breadth_recovery: float = 0.45
    # SW-C 双周敏捷调仓参数
    rebalance_every_days: int = 10
    rebalance_buffer_rank: int = 2
    exclude_symbols: Tuple[str, ...] = ()
    commission_rate: float = 0.0000845
    min_commission: float = 5.0
    slippage_bps: float = 10.0
    lot_size: int = 100
    dividend_tax_enabled: bool = True


def _div_tax_rate_by_trading_days(hold_trading_days: int) -> float:
    """按交易日近似自然月映射 A 股红利差别化个税：≤21 交易日 20%，≤252 交易日 10%，>252 免税。"""
    if hold_trading_days <= 21:
        return 0.20
    if hold_trading_days <= 252:
        return 0.10
    return 0.0


def run_swing_pit_backtest(
    store: Dict[str, Any],
    div_snap: Dict[str, Any],
    safe_pool_by_sig: Dict[str, Dict[str, float]],
    cfg: SwingConfig,
    start_date: str = "20190101",
    st_lookup: Optional[Dict[str, List[Tuple[str, str, str]]]] = None,
) -> ExperimentalResult:
    """严格次日 09:30 开盘撮合的主板基本面安全池波段回测引擎。"""
    dates: List[str] = store["dates"]
    by_date: Dict[str, pd.DataFrame] = store["by_date"]
    csi_map: Dict[str, Dict[str, float]] = store["csi300"]
    breadth_map: Dict[str, float] = store["breadth_ma20"]

    if st_lookup is None:
        st_lookup = _build_st_lookup(div_snap["namechange"])
    sb = div_snap["stock_basic"]
    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    ind_map = dict(zip(sb["ts_code"].astype(str), sb.get("industry", pd.Series([""] * len(sb))).astype(str)))
    delist_map: Dict[str, str] = {}
    if "delist_date" in sb.columns:
        for code_v, dd_v in zip(sb["ts_code"].astype(str), sb["delist_date"].fillna("").astype(str)):
            dd_clean = dd_v.strip()
            if len(dd_clean) == 8 and dd_clean.isdigit():
                delist_map[code_v] = dd_clean
    excl_set = set(cfg.exclude_symbols) if cfg.exclude_symbols else set()

    sig_dates_sorted = sorted(safe_pool_by_sig.keys())

    def _active_safe_pool(td: str) -> Dict[str, float]:
        # 仅使用严格 <= td 的最近一次月末基本面快照（收盘后生成信号、次日开盘成交，绝对无前视）
        pos = bisect.bisect_right(sig_dates_sorted, td)
        if pos <= 0:
            return {}
        return safe_pool_by_sig[sig_dates_sorted[pos - 1]]

    slip = cfg.slippage_bps / 10000.0
    cash = float(cfg.initial_capital)
    holds: Dict[str, Dict[str, Any]] = {}
    pending_sells: Dict[str, str] = {}
    pending_buys: List[str] = []

    trade_log: List[Dict[str, Any]] = []
    exit_attr: Dict[str, int] = {}
    total_comm = 0.0
    total_stamp = 0.0
    total_div_tax = 0.0
    total_trades = 0
    periods_in_cash = 0
    nav_dates: List[pd.Timestamp] = []
    nav_vals: List[float] = []
    breadth_hist: List[float] = []
    days_since_rebal = cfg.rebalance_every_days

    for td in dates:
        b_now = breadth_map.get(td, float("nan"))
        if td < start_date:
            if math.isfinite(b_now):
                breadth_hist.append(b_now)
            continue
        day_df = by_date.get(td)
        if day_df is None or day_df.empty:
            continue

        # --- 09:30 开盘前处理分红除权（复权因子跃升扣除差别化红利税） ---
        for sym, pos in list(holds.items()):
            if sym in day_df.index:
                row = day_df.loc[sym]
                cur_af = float(row["adj_factor"])
                prev_af = pos["last_af"]
                if cur_af > prev_af * 1.0005 and prev_af > 0:
                    ratio = cur_af / prev_af
                    if cfg.dividend_tax_enabled:
                        op_ref = float(row["open"]) if float(row["open"]) > 0 else pos["last_raw_close"]
                        div_val = pos["shares"] * op_ref * (ratio - 1.0)
                        dtax = div_val * _div_tax_rate_by_trading_days(pos["hold_days"])
                        cash -= dtax
                        total_div_tax += dtax
                    pos["shares"] = pos["shares"] * ratio
                    pos["last_af"] = cur_af

        # --- 09:30 开盘撮合昨日收盘挂单（含退市日强制清算释放仓位，零前视） ---
        s_rate = stamp_duty_rate(td)
        for sym in list(holds.keys()):
            dd = delist_map.get(sym)
            if dd and td >= dd and sym not in day_df.index:
                pos = holds.pop(sym)
                pending_sells.pop(sym, None)
                sell_px = pos["last_raw_close"] * (1.0 - slip)
                notional = pos["shares"] * sell_px
                comm = max(notional * cfg.commission_rate, cfg.min_commission)
                stamp = notional * s_rate
                cash += notional - comm - stamp
                total_comm += comm
                total_stamp += stamp
                total_trades += 1
                pnl_yuan = (notional - comm - stamp) - pos["entry_cost_yuan"]
                pnl_pct = pnl_yuan / max(pos["entry_cost_yuan"], 1.0) * 100.0
                exit_attr["delist_settlement"] = exit_attr.get("delist_settlement", 0) + 1
                trade_log.append({
                    "date": td, "side": "SELL", "symbol": sym,
                    "shares": round(pos["shares"], 1), "price": round(sell_px, 3),
                    "fee": round(comm + stamp, 2), "reason": "delist_settlement",
                    "hold_days": pos["hold_days"],
                    "pnl_pct": round(pnl_pct, 2), "pnl_yuan": round(pnl_yuan, 2),
                })

        for sym in list(pending_sells.keys()):
            reason = pending_sells[sym]
            if sym not in holds:
                pending_sells.pop(sym, None)
                continue
            if sym not in day_df.index:
                exit_attr["limit_down_blocked"] = exit_attr.get("limit_down_blocked", 0) + 1
                continue
            row = day_df.loc[sym]
            op = float(row["open"])
            pc = float(row["pre_close"])
            if op <= 0 or (pc > 0 and (op / pc - 1.0) <= -0.098):
                exit_attr["limit_down_blocked"] = exit_attr.get("limit_down_blocked", 0) + 1
                continue
            pos = holds.pop(sym)
            pending_sells.pop(sym, None)
            sell_px = op * (1.0 - slip)
            notional = pos["shares"] * sell_px
            comm = max(notional * cfg.commission_rate, cfg.min_commission)
            stamp = notional * s_rate
            cash += notional - comm - stamp
            total_comm += comm
            total_stamp += stamp
            total_trades += 1
            pnl_yuan = (notional - comm - stamp) - pos["entry_cost_yuan"]
            pnl_pct = pnl_yuan / max(pos["entry_cost_yuan"], 1.0) * 100.0
            exit_attr[reason] = exit_attr.get(reason, 0) + 1
            trade_log.append({
                "date": td, "side": "SELL", "symbol": sym,
                "shares": round(pos["shares"], 1), "price": round(sell_px, 3),
                "fee": round(comm + stamp, 2), "reason": reason,
                "hold_days": pos["hold_days"],
                "pnl_pct": round(pnl_pct, 2), "pnl_yuan": round(pnl_yuan, 2),
            })

        if pending_buys and len(holds) < cfg.top_k:
            slots_free = cfg.top_k - len(holds)
            held_inds = {ind_map.get(s, "") for s in holds}
            actual_cands: List[str] = []
            for sym in pending_buys:
                if sym in holds or sym not in day_df.index:
                    continue
                ind = ind_map.get(sym, "")
                if cfg.max_per_industry is not None and ind and ind in held_inds:
                    continue
                row = day_df.loc[sym]
                op = float(row["open"])
                pc = float(row["pre_close"])
                if op <= 0 or (pc > 0 and ((op / pc - 1.0) >= 0.098 or (op / pc - 1.0) > cfg.max_open_gap)):
                    exit_attr["limit_up_or_gap_skipped"] = exit_attr.get("limit_up_or_gap_skipped", 0) + 1
                    continue
                actual_cands.append(sym)
                if ind:
                    held_inds.add(ind)
                if len(actual_cands) >= slots_free:
                    break

            for j, sym in enumerate(actual_cands):
                row = day_df.loc[sym]
                op = float(row["open"])
                af = float(row["adj_factor"])
                rem = len(actual_cands) - j
                budget = cash / max(rem, 1)
                buy_px = op * (1.0 + slip)
                lots = int(max(budget - cfg.min_commission, 0.0) // (buy_px * cfg.lot_size))
                while lots > 0:
                    sh = lots * cfg.lot_size
                    notional = sh * buy_px
                    comm = max(notional * cfg.commission_rate, cfg.min_commission)
                    if notional + comm <= cash:
                        break
                    lots -= 1
                if lots <= 0:
                    continue
                sh = lots * cfg.lot_size
                notional = sh * buy_px
                comm = max(notional * cfg.commission_rate, cfg.min_commission)
                cash -= notional + comm
                total_comm += comm
                total_trades += 1
                entry_adj_open = buy_px * af
                holds[sym] = {
                    "shares": float(sh),
                    "entry_adj_price": entry_adj_open,
                    "entry_cost_yuan": notional + comm,
                    "peak_adj_close": max(entry_adj_open, float(row["adj_close"])),
                    "hold_days": 0,
                    "last_raw_close": float(row["close"]),
                    "last_af": af,
                }
                trade_log.append({
                    "date": td, "side": "BUY", "symbol": sym,
                    "shares": sh, "price": round(buy_px, 3),
                    "fee": round(comm, 2), "reason": cfg.mode,
                })
        pending_buys = []

        # --- 15:00 收盘盯市 + 检查次日离场信号 ---
        val = cash
        for sym, pos in holds.items():
            pos["hold_days"] += 1
            if sym in day_df.index:
                row = day_df.loc[sym]
                ac = float(row["adj_close"])
                pos["last_raw_close"] = float(row["close"])
                pos["last_af"] = float(row["adj_factor"])
                if ac > pos["peak_adj_close"]:
                    pos["peak_adj_close"] = ac
                ma5 = float(row["ma5"]) if pd.notna(row["ma5"]) else float("nan")
                ma20 = float(row["ma20"]) if pd.notna(row["ma20"]) else float("nan")
                rsi2 = float(row["rsi2"]) if pd.notna(row["rsi2"]) else float("nan")
                atr = float(row["atr14"]) if pd.notna(row["atr14"]) else 0.0

                if sym not in pending_sells:
                    if cfg.hard_stop_pct > 0 and ac <= pos["entry_adj_price"] * (1.0 - cfg.hard_stop_pct):
                        pending_sells[sym] = "hard_stop"
                    elif cfg.trailing_atr_mult > 0 and atr > 0 and ac <= pos["peak_adj_close"] - cfg.trailing_atr_mult * atr:
                        pending_sells[sym] = "atr_trailing_stop"
                    elif cfg.mode == "pullback_rsi2":
                        if (
                            pos["hold_days"] >= cfg.min_hold_for_tp
                            and math.isfinite(ma5) and ac > ma5
                            and math.isfinite(rsi2) and rsi2 >= cfg.exit_rsi2_min
                        ):
                            pending_sells[sym] = "pullback_tp"
                        elif cfg.max_hold_days > 0 and pos["hold_days"] >= cfg.max_hold_days:
                            pending_sells[sym] = "time_stop"
                    elif cfg.mode in ("breadth_panic_left", "breadth_panic_turn"):
                        if math.isfinite(b_now) and b_now >= cfg.exit_breadth_recovery:
                            pending_sells[sym] = "breadth_recovery"
                        elif pos["hold_days"] >= cfg.min_hold_for_tp and math.isfinite(ma20) and ac >= ma20:
                            pending_sells[sym] = "ma20_rebound"
                        elif cfg.max_hold_days > 0 and pos["hold_days"] >= cfg.max_hold_days:
                            pending_sells[sym] = "time_stop"
            else:
                # 停牌期间也按时间止损或市场宽度修复挂卖单，确保复牌首日即退出
                if sym not in pending_sells:
                    if cfg.mode in ("breadth_panic_left", "breadth_panic_turn") and math.isfinite(b_now) and b_now >= cfg.exit_breadth_recovery:
                        pending_sells[sym] = "breadth_recovery"
                    elif cfg.max_hold_days > 0 and pos["hold_days"] >= cfg.max_hold_days:
                        pending_sells[sym] = "time_stop"
            val += pos["shares"] * pos["last_raw_close"]

        if not holds:
            periods_in_cash += 1
        nav_dates.append(pd.Timestamp(td))
        nav_vals.append(round(val, 2))

        # --- 15:00 收盘根据各波段模式生成次日买卖信号 ---
        safe_pool = _active_safe_pool(td)
        if not safe_pool:
            if math.isfinite(b_now):
                breadth_hist.append(b_now)
            days_since_rebal += 1
            continue

        if cfg.mode == "biweekly_valmom_swing":
            do_rebal = (days_since_rebal >= cfg.rebalance_every_days) or (len(holds) - len(pending_sells) < cfg.top_k)
            if do_rebal:
                # 筛选在安全池内且 6M 动量 > 0 的股票
                pool_syms = [s for s in safe_pool.keys() if s in day_df.index and s not in excl_set]
                if pool_syms:
                    sub = day_df.loc[pool_syms]
                    cond = (
                        sub["amt_ma20"].notna()
                        & (sub["amt_ma20"] >= cfg.min_amt_ma20_qian)
                        & (sub["close"] > 0.0)
                        & (sub["close"] <= cfg.max_stock_price)
                        & sub["ret_120d"].notna()
                        & (sub["ret_120d"] > 0.0)
                        & sub["ret_20d"].notna()
                    )
                    sub = sub.loc[cond].copy()
                    if not sub.empty:
                        sub = sub[~sub["ts_code"].map(lambda s: _is_st_on_date(str(s), td, st_lookup, name_map.get(str(s), "")))]
                    if not sub.empty:
                        sub["val_s"] = sub["ts_code"].map(lambda s: safe_pool.get(str(s), 0.0))
                        sub["score"] = sub["val_s"].rank(pct=True) * 0.50 + sub["ret_20d"].rank(pct=True) * 0.50
                        sub = sub.sort_values("score", ascending=False)
                        ranked = [str(s) for s in sub["ts_code"].tolist()]
                        keep_pool = set(ranked[: cfg.top_k + cfg.rebalance_buffer_rank])

                        # 仅在双周到期日执行主动轮换，止损空位平时也可立即补仓
                        if days_since_rebal >= cfg.rebalance_every_days:
                            targets: List[str] = []
                            ind_cnt: Dict[str, int] = {}

                            def _add_t(sym: str) -> bool:
                                if sym in targets or len(targets) >= cfg.top_k:
                                    return False
                                ind = ind_map.get(sym, "")
                                if cfg.max_per_industry is not None and ind and ind_cnt.get(ind, 0) >= cfg.max_per_industry:
                                    return False
                                targets.append(sym)
                                if ind:
                                    ind_cnt[ind] = ind_cnt.get(ind, 0) + 1
                                return True

                            for sym in list(holds.keys()):
                                if sym not in pending_sells and sym in keep_pool:
                                    _add_t(sym)
                            for sym in ranked:
                                if len(targets) >= cfg.top_k:
                                    break
                                _add_t(sym)

                            for sym in list(holds.keys()):
                                if sym not in targets and sym not in pending_sells:
                                    pending_sells[sym] = "biweekly_rebalance"
                            pending_buys = [s for s in targets if s not in holds]
                            days_since_rebal = 0
                        else:
                            # 仅补缺口（例如止损离场后），需大盘未跌破 MA60
                            csi = csi_map.get(td)
                            if csi and math.isfinite(csi.get("ma60", float("nan"))) and csi["close"] > csi["ma60"]:
                                pending_buys = [s for s in ranked if s not in holds][: cfg.top_k * 3]
            days_since_rebal += 1
            if math.isfinite(b_now):
                breadth_hist.append(b_now)
            continue

        # SW-A 与 SW-B 仅在有空仓位时生成买单
        if len(holds) - len(pending_sells) < cfg.top_k:
            trigger_entry = False
            if cfg.mode == "pullback_rsi2":
                if cfg.regime_ma is None:
                    trigger_entry = True
                else:
                    csi = csi_map.get(td)
                    if csi and math.isfinite(csi.get(cfg.regime_ma, float("nan"))) and csi["close"] > csi[cfg.regime_ma]:
                        trigger_entry = True
            elif cfg.mode == "breadth_panic_left":
                trigger_entry = math.isfinite(b_now) and (b_now < cfg.panic_breadth_threshold)
            elif cfg.mode == "breadth_panic_turn":
                if math.isfinite(b_now) and len(breadth_hist) >= 1:
                    prev_b = breadth_hist[-1]
                    recent_min = min(breadth_hist[-3:])
                    if recent_min < cfg.turn_breadth_floor and (b_now - prev_b) >= cfg.turn_breadth_rebound:
                        trigger_entry = True

            if trigger_entry:
                pool_syms = [s for s in safe_pool.keys() if s in day_df.index and s not in holds and s not in excl_set]
                if pool_syms:
                    sub = day_df.loc[pool_syms]
                    base_cond = (
                        sub["amt_ma20"].notna()
                        & (sub["amt_ma20"] >= cfg.min_amt_ma20_qian)
                        & (sub["close"] > 0.0)
                        & (sub["close"] <= cfg.max_stock_price)
                    )
                    if cfg.mode == "pullback_rsi2":
                        cond = (
                            base_cond
                            & sub["ma60"].notna()
                            & (sub["adj_close"] > sub["ma60"])
                            & sub["ma10"].notna()
                            & (sub["adj_close"] <= sub["ma10"])
                            & sub["rsi2"].notna()
                            & (sub["rsi2"] <= cfg.entry_rsi2_max)
                            & sub["ret_5d"].notna()
                            & (sub["ret_5d"] <= cfg.entry_ret5d_max)
                        )
                        cand_df = sub.loc[cond].sort_values("rsi2", ascending=True)
                    else:
                        cond = base_cond & sub["ret_10d"].notna() & (sub["ret_10d"] < 0.0)
                        cand_df = sub.loc[cond].sort_values("ret_10d", ascending=True)

                    picked: List[str] = []
                    for r in cand_df.itertuples(index=False):
                        sym = str(r.ts_code)
                        if _is_st_on_date(sym, td, st_lookup, name_map.get(sym, "")):
                            continue
                        picked.append(sym)
                        if len(picked) >= cfg.top_k * 4:
                            break
                    pending_buys = picked

        if math.isfinite(b_now):
            breadth_hist.append(b_now)

    eq = pd.Series(nav_vals, index=pd.DatetimeIndex(nav_dates)).sort_index()
    eq = eq[~eq.index.duplicated(keep="last")]
    return ExperimentalResult(
        name=cfg.name,
        equity_curve=eq,
        trade_log=trade_log,
        exit_attribution=exit_attr,
        total_commission=total_comm,
        total_stamp_duty=total_stamp,
        total_div_tax=total_div_tax,
        total_trades=total_trades,
        periods_in_cash=periods_in_cash,
        total_periods=len(nav_vals),
        freq_per_year=252.0,
    )
