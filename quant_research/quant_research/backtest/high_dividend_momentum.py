# -*- coding: utf-8 -*-
"""Satellite B：真高股息 + 中期动量 + 财报月避险（A 股主板 100 股整手 PIT 回测引擎）

设计纪律（面向 ¥13,000 华泰证券不免五 + 仅主板权限实盘约束）：
1. 严格主板范围：仅 `60*.SH` / `00*.SZ`（排除科创 688*、创业 30*、北交 .BJ，小资金无权限）。
2. 零幸存者偏差：涵盖退市股票；按 `namechange` 严格在信号日剔除 ST / *ST / 退市风险警示股。
3. 严格 Point-in-Time（PIT）：财报仅使用 `ann_date <= signal_date` 的最新一期年报数据，杜绝未来函数。
4. 真高股息两道硬闸（源自国内聚宽社区实盘共识）：
   - `OCF / NetIncome >= min_ocf_to_ni`（默认 1.0，剔除纸面利润/应收账款陷阱）；
   - `div_cash / NetIncome <= max_payout_ratio`（默认 1.0，剔除借债分红/不可持续伪高股息）。
5. 动量过滤防价值陷阱：使用前复权总收益价（`close * adj_factor`）计算过去 N 个月收益率，避免“股价暴跌导致的伪高股息”。
6. 真实小资金交易摩擦：
   - 月末信号日选股 → 次月首个交易日开盘价成交（跌停/停牌无法卖出则持有顺延，涨停/停牌不买入）；
   - 华泰不免五最低 ¥5 佣金 + 卖出印花税（2023-08-28 前千一、之后万五）+ 双边滑点；
   - 严格 100 股整手 + 股价上限过滤（确保单票 1 手适合 ¥13,000 Top-2/Top-3 仓位）。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd


@dataclass(frozen=True)
class HighDivConfig:
    top_k: int = 2
    initial_capital: float = 13000.0
    min_dv_ttm: float = 4.0            # 最低滚动股息率 (%)
    max_pe_ttm: float = 20.0           # 最高 PE-TTM
    min_total_mv_yi: float = 50.0      # 最低总市值（亿元），排除微盘壳股
    min_daily_amount_wan: float = 5000.0  # 最低信号日成交额（万元，Tushare daily.amount=千元），排除低流动性标的
    max_stock_price: float = 45.0      # 最高单股价格（元），确保 100 股适配 1.3 万 Top-2/3
    require_true_cash_div: bool = True # 开启 OCF>=NI & 分红<=归母净利润硬闸
    min_ocf_to_ni: float = 1.0
    max_payout_ratio: float = 1.0
    momentum_months: int = 3           # 中期动量窗口（月数，0 表示不做动量过滤/排序）
    require_pos_momentum: bool = True  # 要求动量 > 0（防下跌飞刀）
    rank_mode: str = "dv_plus_mom"     # "dv_only" | "dv_plus_mom" | "mom_in_top_dv"
    cash_months: Tuple[int, ...] = ()  # 财报月空仓月份，例如 (1, 4) 或 (1, 4, 7, 10)
    rebalance_buffer_rank: int = 2     # 持仓缓冲：已持有且仍在候选前 top_k + buffer 名内则不换出
    max_per_industry: Optional[int] = 1  # 单行业最多持仓只数（防双煤/双银行单一行业黑天鹅；None 表示不限）
    exclude_symbols: Tuple[str, ...] = ()  # 剔除列表（用于 Leave-Top-K-Out 证伪压测，默认空）
    commission_rate: float = 0.0000845
    min_commission: float = 5.0
    slippage_bps: float = 10.0         # 单边滑点 bps（10 = 双边 0.2%，15 = 双边 0.3%）
    lot_size: int = 100
    dividend_tax_enabled: bool = True  # 按 A 股实盘分红个税扣减：持股≤1月 20%、1月~1年 10%、>1年 0%


@dataclass
class HighDivResult:
    equity_curve: pd.Series
    trade_log: List[Dict[str, Any]] = field(default_factory=list)
    total_commission: float = 0.0
    total_stamp_duty: float = 0.0
    total_div_tax: float = 0.0
    total_trades: int = 0
    months_in_cash: int = 0

    def summary(self) -> Dict[str, float]:
        eq = self.equity_curve
        if eq.empty or len(eq) < 2:
            return {"cagr_pct": 0.0, "total_return_pct": 0.0, "mdd_pct": 0.0, "sharpe": 0.0, "calmar": 0.0}
        days = max((eq.index[-1] - eq.index[0]).days, 1)
        years = days / 365.25
        tot = float(eq.iloc[-1] / eq.iloc[0] - 1.0)
        cagr = (float(eq.iloc[-1] / eq.iloc[0]) ** (1.0 / max(years, 0.25)) - 1.0)
        peak = eq.cummax()
        dd = eq / peak - 1.0
        mdd = float(dd.min())
        rets = eq.pct_change().dropna()
        # 月度净值序列按 12 期年化
        sharpe = float((rets.mean() / rets.std()) * math.sqrt(12.0)) if rets.std() > 0 else 0.0
        calmar = float(cagr / abs(mdd)) if mdd < 0 else 0.0
        return {
            "years": round(years, 2),
            "final_value": round(float(eq.iloc[-1]), 2),
            "total_return_pct": round(tot * 100.0, 2),
            "cagr_pct": round(cagr * 100.0, 2),
            "mdd_pct": round(mdd * 100.0, 2),
            "sharpe": round(sharpe, 2),
            "calmar": round(calmar, 2),
            "trades_per_year": round(self.total_trades / max(years, 0.25), 1),
            "total_trades": self.total_trades,
            "total_fee": round(self.total_commission + self.total_stamp_duty, 2),
            "total_div_tax": round(self.total_div_tax, 2),
            "months_in_cash": self.months_in_cash,
        }


def dividend_tax_rate(hold_months: int) -> float:
    """A 股个人红利差别化个税：持股 ≤1 个月 20%，1 个月~1 年 10%，>1 年免税。"""
    if hold_months <= 1:
        return 0.20
    if hold_months <= 12:
        return 0.10
    return 0.0


def is_main_board(ts_code: str) -> bool:
    code = str(ts_code or "")
    return code.startswith(("600", "601", "603", "605", "000", "001", "002", "003"))


def stamp_duty_rate(trade_date: str) -> float:
    """2023-08-28 起 A 股印花税减半为万分之五，之前为千分之一。"""
    return 0.0005 if str(trade_date) >= "20230828" else 0.001


def _build_st_lookup(namechange: pd.DataFrame) -> Dict[str, List[Tuple[str, str, str]]]:
    out: Dict[str, List[Tuple[str, str, str]]] = {}
    if namechange is None or namechange.empty:
        return out
    for row in namechange.itertuples(index=False):
        code = str(getattr(row, "ts_code", "") or "")
        nm = str(getattr(row, "name", "") or "")
        sd = str(getattr(row, "start_date", "") or "00000000")
        ed = str(getattr(row, "end_date", "") or "99999999")
        if ed == "None" or not ed or ed == "nan":
            ed = "99999999"
        out.setdefault(code, []).append((sd, ed, nm))
    return out


def _is_st_on_date(ts_code: str, dt: str, st_lookup: Dict[str, List[Tuple[str, str, str]]], fallback_name: str = "") -> bool:
    recs = st_lookup.get(ts_code)
    if recs:
        for sd, ed, nm in recs:
            if sd <= dt <= ed:
                u = nm.upper()
                return ("ST" in u) or ("退" in nm)
    u = fallback_name.upper()
    return ("ST" in u) or ("退" in fallback_name)


def _prepare_pit_financials(
    income_df: pd.DataFrame, cashflow_df: pd.DataFrame
) -> Dict[str, List[Tuple[str, str, float, float]]]:
    """合并年报归母净利润与经营现金流，返回 ts_code -> [(ann_date, end_date, ni, ocf)]（按 end_date 升序）。"""
    if income_df is None or income_df.empty or cashflow_df is None or cashflow_df.empty:
        return {}
    inc = income_df.copy()
    cf = cashflow_df.copy()
    inc["eff_ann"] = inc["f_ann_date"].fillna(inc["ann_date"]).astype(str)
    cf["eff_ann"] = cf["f_ann_date"].fillna(cf["ann_date"]).astype(str)
    inc = inc.dropna(subset=["ts_code", "end_date", "n_income_attr_p"]).sort_values(["ts_code", "end_date", "eff_ann"])
    cf = cf.dropna(subset=["ts_code", "end_date", "n_cashflow_act"]).sort_values(["ts_code", "end_date", "eff_ann"])
    # 同一股票同一报告期只保留最早正式公告的口径
    inc = inc.drop_duplicates(["ts_code", "end_date"], keep="first")
    cf = cf.drop_duplicates(["ts_code", "end_date"], keep="first")
    merged = inc[["ts_code", "end_date", "eff_ann", "n_income_attr_p"]].merge(
        cf[["ts_code", "end_date", "eff_ann", "n_cashflow_act"]],
        on=["ts_code", "end_date"],
        suffixes=("_inc", "_cf"),
    )
    merged["ann_date"] = merged[["eff_ann_inc", "eff_ann_cf"]].max(axis=1)
    merged = merged.sort_values(["ts_code", "end_date"])
    out: Dict[str, List[Tuple[str, str, float, float]]] = {}
    for r in merged.itertuples(index=False):
        out.setdefault(str(r.ts_code), []).append(
            (str(r.ann_date), str(r.end_date), float(r.n_income_attr_p), float(r.n_cashflow_act))
        )
    return out


def latest_pit_ni_ocf(
    pit_fin: Dict[str, List[Tuple[str, str, float, float]]],
    ts_code: str,
    as_of_date: str,
) -> Optional[Tuple[float, float]]:
    """严格 PIT：返回 ann_date <= as_of_date 中最新报告期的 (net_income, ocf)。"""
    recs = pit_fin.get(ts_code)
    if not recs:
        return None
    best = None
    for ann_d, _end_d, ni, ocf in recs:
        if ann_d <= as_of_date:
            best = (ni, ocf)
    return best


def select_candidates_pit(
    signal_date: str,
    db_df: pd.DataFrame,
    adj_price_now: Dict[str, float],
    adj_price_prev: Dict[str, float],
    pit_fin: Dict[str, List[Tuple[str, str, float, float]]],
    st_lookup: Dict[str, List[Tuple[str, str, str]]],
    name_map: Dict[str, str],
    cfg: HighDivConfig,
    daily_amount_qian: Optional[Dict[str, float]] = None,
) -> List[Dict[str, Any]]:
    """在 signal_date 上严格按 PIT 筛选并排序主板真高股息候选列表。"""
    if db_df is None or db_df.empty:
        return []
    df = db_df.copy()
    df = df[df["ts_code"].map(is_main_board)]
    df = df[
        (df["dv_ttm"].fillna(0.0) >= cfg.min_dv_ttm)
        & (df["pe_ttm"].fillna(-1.0) > 0.0)
        & (df["pe_ttm"].fillna(9999.0) <= cfg.max_pe_ttm)
        & (df["total_mv"].fillna(0.0) >= cfg.min_total_mv_yi * 1e4)  # Tushare total_mv 单位为万元
        & (df["close"].fillna(9999.0) > 0.0)
        & (df["close"].fillna(9999.0) <= cfg.max_stock_price)
    ]
    if df.empty:
        return []

    excl_set = set(cfg.exclude_symbols) if cfg.exclude_symbols else set()
    rows: List[Dict[str, Any]] = []
    for r in df.itertuples(index=False):
        code = str(r.ts_code)
        if excl_set and code in excl_set:
            continue
        if _is_st_on_date(code, signal_date, st_lookup, name_map.get(code, "")):
            continue
        if cfg.min_daily_amount_wan > 0 and daily_amount_qian is not None:
            amt_q = daily_amount_qian.get(code, 0.0)
            if not math.isfinite(amt_q) or amt_q < cfg.min_daily_amount_wan * 10.0:
                continue
        dv = float(r.dv_ttm)
        mv_yuan = float(r.total_mv) * 10000.0
        if cfg.require_true_cash_div:
            fin = latest_pit_ni_ocf(pit_fin, code, signal_date)
            if fin is None:
                continue
            ni, ocf = fin
            if not (math.isfinite(ni) and math.isfinite(ocf)) or ni <= 0.0:
                continue
            if ocf / ni < cfg.min_ocf_to_ni:
                continue
            implied_div_yuan = (dv / 100.0) * mv_yuan
            if implied_div_yuan / ni > cfg.max_payout_ratio:
                continue

        mom = 0.0
        if cfg.momentum_months > 0:
            p_now = adj_price_now.get(code)
            p_prev = adj_price_prev.get(code)
            if p_now is None or p_prev is None or p_prev <= 0:
                continue
            mom = p_now / p_prev - 1.0
            if cfg.require_pos_momentum and mom <= 0.0:
                continue

        rows.append({
            "ts_code": code,
            "dv_ttm": dv,
            "pe_ttm": float(r.pe_ttm),
            "close": float(r.close),
            "total_mv_yi": mv_yuan / 1e8,
            "mom": mom,
        })

    if not rows:
        return []

    cand = pd.DataFrame(rows)
    if cfg.rank_mode == "dv_only" or cfg.momentum_months <= 0:
        cand = cand.sort_values("dv_ttm", ascending=False)
    elif cfg.rank_mode == "mom_in_top_dv":
        # 先取股息率前 20 名，再按中期动量排序
        cand = cand.sort_values("dv_ttm", ascending=False).head(max(20, cfg.top_k * 5))
        cand = cand.sort_values("mom", ascending=False)
    else:
        # dv_plus_mom：等权百分位综合排名（50% 股息率 + 50% 动量）
        cand["r_dv"] = cand["dv_ttm"].rank(pct=True)
        cand["r_mom"] = cand["mom"].rank(pct=True)
        cand["combo"] = 0.5 * cand["r_dv"] + 0.5 * cand["r_mom"]
        cand = cand.sort_values("combo", ascending=False)

    return cand.to_dict("records")


def run_high_dividend_backtest(
    snapshot: Dict[str, Any],
    cfg: HighDivConfig,
    start_ym: str = "201901",
    end_ym: Optional[str] = None,
) -> HighDivResult:
    """运行月度 PIT 真高股息+动量回测（次月首日开盘成交、100 股整手、华泰最低 ¥5 + 印花税）。"""
    month_pairs: List[Dict[str, str]] = snapshot["month_pairs"]
    daily_basic_map: Dict[str, pd.DataFrame] = snapshot["daily_basic"]
    daily_map: Dict[str, pd.DataFrame] = snapshot["daily"]
    adj_map: Dict[str, pd.DataFrame] = snapshot["adj_factor"]
    stock_basic: pd.DataFrame = snapshot["stock_basic"]

    name_map = dict(zip(stock_basic["ts_code"].astype(str), stock_basic["name"].astype(str)))
    ind_map = (
        dict(zip(stock_basic["ts_code"].astype(str), stock_basic["industry"].fillna("未知").astype(str)))
        if "industry" in stock_basic.columns
        else {}
    )
    st_lookup = _build_st_lookup(snapshot.get("namechange", pd.DataFrame()))
    pit_fin = _prepare_pit_financials(snapshot["income_annual"], snapshot["cashflow_annual"])

    # 预构建每个信号日的复权收盘价字典（用于总收益动量与分红再投资估值）
    sig_adj_close: Dict[str, Dict[str, float]] = {}
    exec_open_map: Dict[str, Dict[str, Tuple[float, float, float]]] = {}  # td -> {code: (open, adj, pct_chg)}
    for mp in month_pairs:
        sd = mp["signal_date"]
        ed = mp["exec_date"]
        if sd not in sig_adj_close:
            dl = daily_map.get(sd)
            af = adj_map.get(sd)
            if dl is not None and af is not None and not dl.empty and not af.empty:
                m = dl[["ts_code", "close"]].merge(af[["ts_code", "adj_factor"]], on="ts_code")
                sig_adj_close[sd] = dict(zip(m["ts_code"], m["close"] * m["adj_factor"]))
            else:
                sig_adj_close[sd] = {}
        if ed not in exec_open_map:
            dl = daily_map.get(ed)
            af = adj_map.get(ed)
            if dl is not None and af is not None and not dl.empty and not af.empty:
                m = dl[["ts_code", "open", "pct_chg"]].merge(af[["ts_code", "adj_factor"]], on="ts_code")
                exec_open_map[ed] = {
                    str(r.ts_code): (float(r.open), float(r.adj_factor), float(r.pct_chg))
                    for r in m.itertuples(index=False)
                    if pd.notna(r.open) and float(r.open) > 0 and pd.notna(r.adj_factor)
                }
            else:
                exec_open_map[ed] = {}

    cash = float(cfg.initial_capital)
    # holds: ts_code -> {"shares": int, "entry_adj": float, "last_px": float}
    # 关键：当股票分红送股时，adj_factor 跳升，等效总收益市值 = shares * raw_px * (cur_adj / entry_adj)
    # 这样现金分红（扣除红利税前总收益口径）被无偏计入，同时下单股数和佣金按真实名义价与 100 股整手计算。
    holds: Dict[str, Dict[str, float]] = {}
    slip = cfg.slippage_bps / 10000.0
    total_comm = 0.0
    total_stamp = 0.0
    total_div_tax = 0.0
    total_trades = 0
    months_in_cash = 0
    trade_log: List[Dict[str, Any]] = []
    eq_points: List[Tuple[pd.Timestamp, float]] = []

    sig_dates_seq = [mp["signal_date"] for mp in month_pairs]

    for idx, mp in enumerate(month_pairs):
        ym = mp["ym"]
        if ym < start_ym:
            continue
        if end_ym and ym > end_ym:
            break
        sd = mp["signal_date"]
        ed = mp["exec_date"]
        month_num = int(ym[4:6])
        open_book = exec_open_map.get(ed, {})

        # 1. 先按 exec_date 开盘价重估当前净值（并处理分红现金流进入总市值）
        nav_before = cash
        for sym, h in holds.items():
            if sym in open_book:
                opx, cur_adj, _ = open_book[sym]
                adj_ratio = cur_adj / h["entry_adj"] if h["entry_adj"] > 0 else 1.0
                nav_before += h["shares"] * opx * adj_ratio
            else:
                nav_before += h["shares"] * h["last_px"]
        eq_points.append((pd.Timestamp(ed), nav_before))

        # 2. 确定目标持仓
        if month_num in cfg.cash_months:
            targets: List[str] = []
            months_in_cash += 1
        else:
            prev_sd = sig_dates_seq[idx - cfg.momentum_months] if idx >= cfg.momentum_months else sd
            dl_sig = daily_map.get(sd)
            amt_map = (
                dict(zip(dl_sig["ts_code"].astype(str), pd.to_numeric(dl_sig["amount"], errors="coerce").fillna(0.0)))
                if (dl_sig is not None and not dl_sig.empty and "amount" in dl_sig.columns)
                else None
            )
            cands = select_candidates_pit(
                signal_date=sd,
                db_df=daily_basic_map.get(sd, pd.DataFrame()),
                adj_price_now=sig_adj_close.get(sd, {}),
                adj_price_prev=sig_adj_close.get(prev_sd, {}),
                pit_fin=pit_fin,
                st_lookup=st_lookup,
                name_map=name_map,
                cfg=cfg,
                daily_amount_qian=amt_map,
            )
            ranked_codes = [c["ts_code"] for c in cands]
            keep_cutoff = set(ranked_codes[: cfg.top_k + cfg.rebalance_buffer_rank])
            # 缓冲带 + 单行业上限（优先保留在缓冲带内且不超行业配额的既有持仓）
            targets = []
            ind_cnt: Dict[str, int] = {}
            for s in list(holds.keys()):
                if s in keep_cutoff and len(targets) < cfg.top_k:
                    ind = ind_map.get(s)
                    if cfg.max_per_industry is None or not ind or ind_cnt.get(ind, 0) < cfg.max_per_industry:
                        targets.append(s)
                        if ind:
                            ind_cnt[ind] = ind_cnt.get(ind, 0) + 1
            for code in ranked_codes:
                if len(targets) >= cfg.top_k:
                    break
                if code in targets:
                    continue
                ind = ind_map.get(code)
                if cfg.max_per_industry is not None and ind and ind_cnt.get(ind, 0) >= cfg.max_per_industry:
                    continue
                targets.append(code)
                if ind:
                    ind_cnt[ind] = ind_cnt.get(ind, 0) + 1
            if not targets:
                months_in_cash += 1

        target_set = set(targets)

        # 3. 先卖不在目标内的持仓（停牌无法卖出则保留顺延）
        sd_rate = stamp_duty_rate(ed)
        for sym in list(holds.keys()):
            if sym in target_set:
                # 同步刷新未卖出持仓的分红因子：将已获分红按实盘差别化税率折成税后现金落袋
                if sym in open_book:
                    opx, cur_adj, _ = open_book[sym]
                    if cur_adj > holds[sym]["entry_adj"] and holds[sym]["entry_adj"] > 0:
                        gross_div = holds[sym]["shares"] * opx * (cur_adj / holds[sym]["entry_adj"] - 1.0)
                        hold_m = max(1, idx - int(holds[sym].get("entry_idx", idx)))
                        tax_r = dividend_tax_rate(hold_m) if cfg.dividend_tax_enabled else 0.0
                        div_tax = gross_div * tax_r
                        cash += gross_div - div_tax
                        total_div_tax += div_tax
                        holds[sym]["entry_adj"] = cur_adj
                    holds[sym]["last_px"] = opx
                continue
            if sym not in open_book:
                continue  # 停牌顺延
            opx, cur_adj, pct = open_book[sym]
            prev_ac = sig_adj_close.get(sd, {}).get(sym)
            open_pct = ((opx * cur_adj) / prev_ac - 1.0) * 100.0 if (prev_ac and prev_ac > 0) else pct
            if open_pct <= -9.8:
                continue  # 开盘一字跌停卖不出，顺延（仅用 09:30 开盘价，杜绝 15:00 收盘前视）
            h = holds.pop(sym)
            adj_ratio = cur_adj / h["entry_adj"] if h["entry_adj"] > 0 else 1.0
            gross_div = h["shares"] * opx * max(adj_ratio - 1.0, 0.0)
            hold_m = max(1, idx - int(h.get("entry_idx", idx)))
            tax_r = dividend_tax_rate(hold_m) if cfg.dividend_tax_enabled else 0.0
            div_tax = gross_div * tax_r
            div_cash = gross_div - div_tax
            total_div_tax += div_tax
            fill_px = opx * (1.0 - slip)
            notional = h["shares"] * fill_px
            comm = max(notional * cfg.commission_rate, cfg.min_commission)
            stamp = notional * sd_rate
            cash += notional + div_cash - comm - stamp
            total_comm += comm
            total_stamp += stamp
            total_trades += 1
            trade_log.append({
                "date": ed, "symbol": sym, "side": "SELL", "shares": int(h["shares"]),
                "price": round(fill_px, 3), "comm": round(comm, 2), "stamp": round(stamp, 2),
            })

        # 4. 买入新目标（等分可用资金，100 股整手，涨停/停牌跳过）
        to_buy = [s for s in targets if s not in holds]
        if to_buy:
            slots_left = len(to_buy)
            for sym in to_buy:
                if sym not in open_book:
                    slots_left -= 1
                    continue
                opx, cur_adj, pct = open_book[sym]
                prev_ac = sig_adj_close.get(sd, {}).get(sym)
                open_pct = ((opx * cur_adj) / prev_ac - 1.0) * 100.0 if (prev_ac and prev_ac > 0) else pct
                if open_pct >= 9.8:
                    slots_left -= 1
                    continue  # 开盘一字涨停买不到（仅用 09:30 开盘价，杜绝 15:00 收盘前视）
                budget = cash / max(slots_left, 1)
                fill_px = opx * (1.0 + slip)
                est_comm = max(budget * cfg.commission_rate, cfg.min_commission)
                lots = int((budget - est_comm) // (fill_px * cfg.lot_size))
                if lots <= 0:
                    slots_left -= 1
                    continue
                shares = lots * cfg.lot_size
                notional = shares * fill_px
                comm = max(notional * cfg.commission_rate, cfg.min_commission)
                if notional + comm > cash:
                    lots -= 1
                    if lots <= 0:
                        slots_left -= 1
                        continue
                    shares = lots * cfg.lot_size
                    notional = shares * fill_px
                    comm = max(notional * cfg.commission_rate, cfg.min_commission)
                cash -= notional + comm
                total_comm += comm
                total_trades += 1
                holds[sym] = {
                    "shares": float(shares),
                    "entry_adj": cur_adj,
                    "last_px": opx,
                    "entry_idx": float(idx),
                }
                trade_log.append({
                    "date": ed, "symbol": sym, "side": "BUY", "shares": int(shares),
                    "price": round(fill_px, 3), "comm": round(comm, 2), "stamp": 0.0,
                })
                slots_left -= 1

    # 期末估值（snapshot 最后一个交易日收盘）
    last_d = snapshot.get("last_trade_date")
    if last_d and last_d in daily_map and last_d in adj_map:
        dl = daily_map[last_d]
        af = adj_map[last_d]
        m = dl[["ts_code", "close"]].merge(af[["ts_code", "adj_factor"]], on="ts_code")
        last_book = {str(r.ts_code): (float(r.close), float(r.adj_factor)) for r in m.itertuples(index=False)}
        final_nav = cash
        for sym, h in holds.items():
            if sym in last_book:
                cpx, cur_adj = last_book[sym]
                adj_ratio = cur_adj / h["entry_adj"] if h["entry_adj"] > 0 else 1.0
                final_nav += h["shares"] * cpx * adj_ratio
            else:
                final_nav += h["shares"] * h["last_px"]
        if not eq_points or eq_points[-1][0] < pd.Timestamp(last_d):
            eq_points.append((pd.Timestamp(last_d), final_nav))

    eq_series = pd.Series(
        [v for _, v in eq_points],
        index=pd.DatetimeIndex([d for d, _ in eq_points]),
        name="equity",
    )
    return HighDivResult(
        equity_curve=eq_series,
        trade_log=trade_log,
        total_commission=total_comm,
        total_stamp_duty=total_stamp,
        total_div_tax=total_div_tax,
        total_trades=total_trades,
        months_in_cash=months_in_cash,
    )
