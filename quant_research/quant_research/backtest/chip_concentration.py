# -*- coding: utf-8 -*-
"""股东户数筹码集中度（stk_holdernumber）8 年严苛 PIT 回测引擎

针对旧对比盘 `M_筹码集中度`（短期 37 日正收益但缺乏 8 年严格 PIT 证伪审计）建立与 v6.0 双引擎
100% 同口径的零前视回测：
1. 严格按 `ann_date <= signal_date` 可见性读取每只主板股票最新两个已披露季度报告期（或全部已披露截面）的股东户数变化率；
   严禁偷看 `ann_date > signal_date` 的延后财报或事后更正记录；
2. 统一 ¥13,000 起步 + 华泰不免五最低 ¥5 佣金 + 历史真实印花税 + 差别化红利税 + 0.2% 往返滑点 + 100 股整手 +
   09:30 零前视开盘涨跌停闸；
3. 支持无基本面锚的原始筹码集中度（复刻旧 `M_筹码集中度`）与叠加 PIT 盈利/现金流/估值/动量锚的结构对照。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pandas as pd

from quant_research.backtest.experimental_stock_strategies import ExperimentalResult
from quant_research.backtest.high_dividend_momentum import (
    _build_st_lookup,
    _is_st_on_date,
    dividend_tax_rate,
    is_main_board,
    stamp_duty_rate,
)

_QUARTER_ENDS = ("0331", "0630", "0930", "1231")


def _prev_quarter_end(end_date: str) -> str:
    yr = int(end_date[:4])
    mmdd = end_date[4:8]
    if mmdd == "1231":
        return f"{yr}0930"
    if mmdd == "0930":
        return f"{yr}0630"
    if mmdd == "0630":
        return f"{yr}0331"
    return f"{yr - 1}1231"


@dataclass(frozen=True)
class ChipConcentrationConfig:
    name: str = "chip_concentration"
    mode: str = "raw_quarterly_drop"  # raw_deck_m5 | raw_top2 | quality_top2 | quality_trend_top2
    top_k: int = 2
    rebalance_every_months: int = 3
    rebalance_buffer_rank: int = 2
    max_holder_chg_pct: float = -10.0  # 股东户数环比降幅门槛（<= -10%）
    quarterly_only: bool = True        # True=严格对比相邻法定季报截面，消除旬度自愿披露选择偏差
    min_daily_amount_wan: float = 3000.0
    min_total_mv_yi: float = 30.0
    max_stock_price: float = 45.0
    max_per_industry: Optional[int] = 1
    require_quality: bool = False
    min_roe_dt: float = 8.0
    max_pe_ttm: float = 25.0
    require_pos_momentum: bool = False
    momentum_months: int = 6
    exclude_symbols: Tuple[str, ...] = ()
    initial_capital: float = 13000.0
    commission_rate: float = 0.0000845
    min_commission: float = 5.0
    round_trip_slippage: float = 0.002
    lot_size: int = 100
    dividend_tax_enabled: bool = True


def prepare_pit_holder_lookup(holder_df: pd.DataFrame) -> Dict[str, List[Tuple[str, str, float]]]:
    """构建每只主板股票按 ann_date 升序排列的 (ann_date, end_date, holder_num) PIT 序列。"""
    out: Dict[str, List[Tuple[str, str, float]]] = {}
    if holder_df is None or holder_df.empty:
        return out
    df = holder_df.copy()
    df["ts_code"] = df["ts_code"].astype(str)
    df = df[df["ts_code"].map(is_main_board)]
    df["ann_date"] = df["ann_date"].fillna("").astype(str)
    df["end_date"] = df["end_date"].fillna("").astype(str)
    df["holder_num"] = pd.to_numeric(df["holder_num"], errors="coerce")
    df = df.dropna(subset=["holder_num"])
    df = df[(df["holder_num"] > 0) & (df["ann_date"].str.len() == 8) & (df["end_date"].str.len() == 8)]
    df = df.sort_values(["ts_code", "ann_date", "end_date"], kind="stable")
    for row in df.itertuples(index=False):
        out.setdefault(str(row.ts_code), []).append((str(row.ann_date), str(row.end_date), float(row.holder_num)))
    return out


def _approx_days_yyyymmdd(d_str: str) -> int:
    return int(d_str[:4]) * 365 + int(d_str[4:6]) * 30 + int(d_str[6:8])


def compute_pit_holder_change_pct(
    records: Sequence[Tuple[str, str, float]],
    signal_date: str,
    *,
    quarterly_only: bool = True,
    max_staleness_days: int = 200,
) -> Optional[Tuple[float, str, str]]:
    """严格基于 `ann_date <= signal_date` 计算最新可观测股东户数环比变化率 (%)。

    Returns:
        (chg_pct, latest_end_date, prev_end_date) 或 None（无有效相邻报告期或数据陈旧）。
    """
    if not records:
        return None
    by_end: Dict[str, float] = {}
    for ann_d, end_d, h_num in records:
        if ann_d > signal_date:
            break
        if quarterly_only and end_d[4:8] not in _QUARTER_ENDS:
            continue
        # 同一 end_date 按 ann_date 升序后覆盖，自动取截至 signal_date 的最新修订值
        by_end[end_d] = h_num
    if len(by_end) < 2:
        return None
    ends_sorted = sorted(by_end.keys())
    latest_end = ends_sorted[-1]
    # 防止退市/长期停牌旧报残留在数年后被当成“最新报告期”
    try:
        gap = _approx_days_yyyymmdd(signal_date) - _approx_days_yyyymmdd(latest_end)
    except ValueError:
        return None
    if gap < 0 or gap > max_staleness_days:
        return None

    if quarterly_only:
        prev_end = _prev_quarter_end(latest_end)
        if prev_end not in by_end:
            return None
    else:
        prev_end = ends_sorted[-2]
    prev_val = by_end[prev_end]
    cur_val = by_end[latest_end]
    if prev_val <= 0 or cur_val <= 0:
        return None
    return ((cur_val / prev_val - 1.0) * 100.0, latest_end, prev_end)


def select_chip_candidates_pit(
    signal_date: str,
    db_df: Optional[pd.DataFrame],
    adj_price_now: Dict[str, float],
    adj_price_prev: Dict[str, float],
    holder_lookup: Dict[str, List[Tuple[str, str, float]]],
    quality_lookup: Dict[str, List[Tuple[str, float, float]]],
    st_lookup: Dict[str, List[Tuple[str, str, str]]],
    name_map: Dict[str, str],
    ind_map: Dict[str, str],
    cfg: ChipConcentrationConfig,
    *,
    daily_amount_qian: Optional[Dict[str, float]] = None,
) -> List[Dict[str, Any]]:
    """在 signal_date 严格零前视筛选筹码集中度候选池。"""
    if db_df is None or db_df.empty:
        return []
    excl = set(cfg.exclude_symbols)
    cands: List[Dict[str, Any]] = []
    for row in db_df.itertuples(index=False):
        sym = str(row.ts_code)
        if sym in excl or not is_main_board(sym):
            continue
        nm = name_map.get(sym, "")
        if _is_st_on_date(sym, signal_date, st_lookup, nm):
            continue
        px = float(getattr(row, "close", 0.0) or 0.0)
        if px <= 0.0 or px > cfg.max_stock_price:
            continue
        mv_wan = float(getattr(row, "total_mv", 0.0) or 0.0)
        if cfg.min_total_mv_yi > 0 and mv_wan < cfg.min_total_mv_yi * 10000.0:
            continue
        if daily_amount_qian is not None and cfg.min_daily_amount_wan > 0:
            amt_qian = float(daily_amount_qian.get(sym, 0.0) or 0.0)
            if amt_qian < cfg.min_daily_amount_wan * 10.0:
                continue

        h_res = compute_pit_holder_change_pct(
            holder_lookup.get(sym, ()),
            signal_date,
            quarterly_only=cfg.quarterly_only,
        )
        if h_res is None:
            continue
        chg_pct, latest_end, prev_end = h_res
        if chg_pct > cfg.max_holder_chg_pct:
            continue

        if cfg.require_quality:
            pe = float(getattr(row, "pe_ttm", float("nan")) or float("nan"))
            if not (0.0 < pe <= cfg.max_pe_ttm):
                continue
            q_recs = quality_lookup.get(sym, ())
            best_q = None
            for ann_d, roe_dt, ocf in q_recs:
                if ann_d <= signal_date:
                    best_q = (roe_dt, ocf)
                else:
                    break
            if best_q is None or best_q[0] < cfg.min_roe_dt or best_q[1] <= 0.0:
                continue

        mom = 0.0
        if cfg.require_pos_momentum:
            p_now = adj_price_now.get(sym, 0.0)
            p_prev = adj_price_prev.get(sym, 0.0)
            if p_now <= 0.0 or p_prev <= 0.0:
                continue
            mom = p_now / p_prev - 1.0
            if mom <= 0.0:
                continue

        cands.append({
            "ts_code": sym,
            "industry": ind_map.get(sym, ""),
            "close": px,
            "holder_chg_pct": chg_pct,
            "latest_end": latest_end,
            "prev_end": prev_end,
            "mom": mom,
        })

    # 按股东户数降幅从深到浅（chg_pct 越负越优先）稳定排序
    cands.sort(key=lambda c: (c["holder_chg_pct"], c["ts_code"]))
    return cands


def run_chip_concentration_backtest(
    div_snap: Dict[str, Any],
    holder_lookup: Dict[str, List[Tuple[str, str, float]]],
    quality_lookup: Dict[str, List[Tuple[str, float, float]]],
    cfg: ChipConcentrationConfig,
    *,
    start_ym: str = "201901",
) -> ExperimentalResult:
    """运行 2019–2026 主板股东户数筹码集中度 PIT 回测（与 C3 / V1-E 完全同口径）。"""
    month_pairs = div_snap["month_pairs"]
    daily_basic_map = div_snap["daily_basic"]
    daily_map = div_snap["daily"]
    adj_map = div_snap["adj_factor"]
    sb = div_snap["stock_basic"]

    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    ind_map = (
        dict(zip(sb["ts_code"].astype(str), sb["industry"].fillna("").astype(str)))
        if "industry" in sb.columns else {}
    )
    st_lookup = _build_st_lookup(div_snap.get("namechange", pd.DataFrame()))

    adj_close_by_sig: List[Dict[str, float]] = []
    for mp in month_pairs:
        sd = mp["signal_date"]
        d_df = daily_map.get(sd)
        a_df = adj_map.get(sd)
        if d_df is None or d_df.empty or a_df is None or a_df.empty:
            adj_close_by_sig.append({})
            continue
        m = d_df[["ts_code", "close"]].merge(a_df[["ts_code", "adj_factor"]], on="ts_code", how="inner")
        adj_close_by_sig.append(
            dict(zip(m["ts_code"].astype(str), (m["close"].astype(float) * m["adj_factor"].astype(float))))
        )

    cash = float(cfg.initial_capital)
    holds: Dict[str, Dict[str, Any]] = {}
    slip = cfg.round_trip_slippage / 2.0
    total_comm = 0.0
    total_stamp = 0.0
    total_div_tax = 0.0
    total_trades = 0
    periods_in_cash = 0
    total_periods = 0
    months_since_rebal = cfg.rebalance_every_months
    exit_attr: Dict[str, int] = {}
    trade_log: List[Dict[str, Any]] = []
    nav_dates: List[pd.Timestamp] = []
    nav_vals: List[float] = []

    started = False
    for idx, mp in enumerate(month_pairs):
        ym = str(mp["ym"])
        if ym < start_ym:
            continue
        sig_d = str(mp["signal_date"])
        exec_d = str(mp["exec_date"])
        if not started:
            nav_dates.append(pd.Timestamp(sig_d))
            nav_vals.append(round(cash, 2))
            started = True
        total_periods += 1

        exec_df = daily_map.get(exec_d)
        exec_adj_df = adj_map.get(exec_d)
        exec_open = (
            dict(zip(exec_df["ts_code"].astype(str), exec_df["open"].astype(float)))
            if exec_df is not None and not exec_df.empty else {}
        )
        exec_close = (
            dict(zip(exec_df["ts_code"].astype(str), exec_df["close"].astype(float)))
            if exec_df is not None and not exec_df.empty else {}
        )
        exec_adj = (
            dict(zip(exec_adj_df["ts_code"].astype(str), exec_adj_df["adj_factor"].astype(float)))
            if exec_adj_df is not None and not exec_adj_df.empty else {}
        )
        sig_adj_close = adj_close_by_sig[idx]

        def _open_ret_vs_prev(sym: str, op_val: float) -> Optional[float]:
            prev_ac = sig_adj_close.get(sym)
            af_e = exec_adj.get(sym)
            if prev_ac and prev_ac > 0 and af_e and af_e > 0:
                return (op_val * af_e) / prev_ac - 1.0
            return None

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
            cands = select_chip_candidates_pit(
                sig_d, db_df, adj_close_by_sig[idx], adj_close_by_sig[prev_idx],
                holder_lookup, quality_lookup, st_lookup, name_map, ind_map, cfg,
                daily_amount_qian=amt_map,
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
        total_periods=total_periods,
        freq_per_year=12.0,
    )
