# -*- coding: utf-8 -*-
"""实验观察轨纯个股多范式严苛 PIT 回测引擎（V1 价值投资 / T1 趋势突破+ATR止损 / S1 事件催化短波段）

硬约束（与主引擎 B1 / C3 100% 同口径，零未来函数）：
1. 严格仅限主板 A 股（600/601/603/605/000/001/002/003），涵盖退市股，按 `namechange` 历史剔除 ST/*ST/退市警示；
2. 资金与成本：¥13,000、100 股整手、华泰不免五最低 ¥5 佣金（万 0.845）、历史真实印花税（2023-08-28 前千一后万五）、
   单边 10bp（双边 0.2%）滑点；
3. 零前视撮合：信号仅用 `<= t` 收盘与 `ann_date <= t` 公告，次日 `t+1` 开盘价撮合；开盘涨停或高开超阈值跳过不追，
   跌停/停牌无法卖出强制顺延；
4. 完整归因输出：胜率、盈亏比、最长连亏、空仓占比、离场归因分布（硬止损/ATR追踪/到期/换仓/跌停锁死/高开跳过）与前 3 大盈利股。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from quant_research.backtest.high_dividend_momentum import (
    _build_st_lookup,
    _is_st_on_date,
    dividend_tax_rate,
    is_main_board,
    stamp_duty_rate,
)

FIN_RE_INDUSTRIES = frozenset({
    "银行", "保险", "证券", "多元金融", "全国地产", "区域地产", "房产服务",
})


@dataclass
class ExperimentalResult:
    name: str
    equity_curve: pd.Series
    trade_log: List[Dict[str, Any]] = field(default_factory=list)
    exit_attribution: Dict[str, int] = field(default_factory=dict)
    total_commission: float = 0.0
    total_stamp_duty: float = 0.0
    total_div_tax: float = 0.0
    total_trades: int = 0
    periods_in_cash: int = 0
    total_periods: int = 0
    freq_per_year: float = 252.0

    def closed_round_trips(self) -> List[Dict[str, Any]]:
        return [t for t in self.trade_log if t.get("side") == "SELL" and t.get("pnl_pct") is not None]

    def top_winners(self, k: int = 3) -> List[Tuple[str, float]]:
        by_sym: Dict[str, float] = {}
        for t in self.closed_round_trips():
            sym = str(t["symbol"])
            by_sym[sym] = by_sym.get(sym, 0.0) + float(t.get("pnl_yuan") or 0.0)
        return sorted(by_sym.items(), key=lambda x: x[1], reverse=True)[:k]

    def summary(self) -> Dict[str, Any]:
        eq = self.equity_curve
        if eq.empty or len(eq) < 2:
            return {
                "name": self.name, "years": 0.0, "final_value": 0.0,
                "cagr_pct": 0.0, "mdd_pct": 0.0, "sharpe": 0.0, "calmar": 0.0,
                "total_trades": 0, "trades_per_year": 0.0, "total_fee": 0.0,
                "win_rate_pct": 0.0, "payoff_ratio": 0.0, "max_consec_losses": 0,
                "avg_hold_days": 0.0, "time_in_market_pct": 0.0,
                "exit_attribution": dict(self.exit_attribution),
                "top3_winners": [],
            }
        days = max((eq.index[-1] - eq.index[0]).days, 1)
        years = days / 365.25
        tot = float(eq.iloc[-1] / eq.iloc[0] - 1.0)
        cagr = (float(eq.iloc[-1] / eq.iloc[0]) ** (1.0 / max(years, 0.25)) - 1.0)
        peak = eq.cummax()
        mdd = float((eq / peak - 1.0).min())
        rets = eq.pct_change().dropna()
        sharpe = float((rets.mean() / rets.std()) * math.sqrt(self.freq_per_year)) if rets.std() > 0 else 0.0
        calmar = float(cagr / abs(mdd)) if mdd < 0 else 0.0

        sells = self.closed_round_trips()
        wins = [float(t["pnl_pct"]) for t in sells if float(t["pnl_pct"]) > 0]
        losses = [float(t["pnl_pct"]) for t in sells if float(t["pnl_pct"]) <= 0]
        win_rate = (len(wins) / len(sells) * 100.0) if sells else 0.0
        avg_win = float(np.mean(wins)) if wins else 0.0
        avg_loss = abs(float(np.mean(losses))) if losses else 0.0
        payoff = (avg_win / avg_loss) if avg_loss > 1e-9 else (99.0 if avg_win > 0 else 0.0)
        max_consec = 0
        cur_consec = 0
        for t in sells:
            if float(t["pnl_pct"]) <= 0:
                cur_consec += 1
                max_consec = max(max_consec, cur_consec)
            else:
                cur_consec = 0
        hold_days_list = [int(t["hold_days"]) for t in sells if t.get("hold_days") is not None]
        avg_hold = float(np.mean(hold_days_list)) if hold_days_list else 0.0
        in_mkt = (
            (1.0 - self.periods_in_cash / self.total_periods) * 100.0
            if self.total_periods > 0 else 0.0
        )

        # 上下半场拆解（2019-01..2022-12 vs 2023-01..end）
        def _sub_cagr(sub: pd.Series) -> Optional[float]:
            if len(sub) < 2 or float(sub.iloc[0]) <= 0:
                return None
            d = max((sub.index[-1] - sub.index[0]).days, 1)
            return round(((float(sub.iloc[-1] / sub.iloc[0]) ** (1.0 / max(d / 365.25, 0.25)) - 1.0) * 100.0), 2)

        first_half = eq.loc[:pd.Timestamp("2022-12-31")]
        second_half = eq.loc[pd.Timestamp("2022-12-31"):]
        yearly: Dict[str, float] = {}
        for yr in sorted({ts.year for ts in eq.index}):
            yr_s = eq[eq.index.year == yr]
            prev_s = eq[eq.index.year < yr]
            base = float(prev_s.iloc[-1]) if not prev_s.empty else float(yr_s.iloc[0])
            if base > 0 and not yr_s.empty:
                yearly[str(yr)] = round((float(yr_s.iloc[-1]) / base - 1.0) * 100.0, 1)

        return {
            "name": self.name,
            "years": round(years, 2),
            "final_value": round(float(eq.iloc[-1]), 2),
            "total_return_pct": round(tot * 100.0, 2),
            "cagr_pct": round(cagr * 100.0, 2),
            "mdd_pct": round(mdd * 100.0, 2),
            "sharpe": round(sharpe, 2),
            "calmar": round(calmar, 2),
            "cagr_2019_2022_pct": _sub_cagr(first_half),
            "cagr_2023_2026_pct": _sub_cagr(second_half),
            "yearly_returns_pct": yearly,
            "total_trades": self.total_trades,
            "trades_per_year": round(self.total_trades / max(years, 0.25), 1),
            "total_fee": round(self.total_commission + self.total_stamp_duty + self.total_div_tax, 2),
            "win_rate_pct": round(win_rate, 1),
            "payoff_ratio": round(payoff, 2),
            "max_consec_losses": max_consec,
            "avg_hold_days": round(avg_hold, 1),
            "time_in_market_pct": round(in_mkt, 1),
            "exit_attribution": dict(self.exit_attribution),
            "top3_winners": [(s, round(p, 1)) for s, p in self.top_winners(3)],
        }


# ============================================================================
# Family 1: V1 价值投资多维 PIT 引擎（自由现金流 / 质量护城河 / 深度低估）
# ============================================================================

@dataclass(frozen=True)
class ValueConfig:
    name: str = "V1_A_3Y稳健FCF"
    mode: str = "fcf_3y"               # "fcf_3y" | "quality_garp" | "fcf_3y_trend" | "deep_net_cash"
    top_k: int = 2
    rebalance_every_months: int = 3    # 季频低换手（极度契合华泰不免五）
    initial_capital: float = 13000.0
    min_years_listed: int = 3          # 至少上市满 3 年（拥有完整 3 年年报）
    min_total_mv_yi: float = 50.0      # 剔除微盘壳股
    min_daily_amount_wan: float = 3000.0
    max_stock_price: float = 45.0      # 100 股适配 ¥6,500 单仓
    max_pe_ttm: float = 25.0
    max_pb: float = 1.5                # 仅 deep_net_cash 生效
    min_roe_dt: float = 10.0           # 扣非 ROE 下限 (%)
    min_roic: float = 10.0             # quality_garp 的 ROIC 下限 (%)
    max_debt_to_assets: float = 60.0   # 资产负债率上限 (%)
    max_goodwill_to_equity: float = 0.15  # 商誉/归母净资产上限（防商誉暴雷）
    require_short_debt_covered: bool = True  # 货币资金 >= 短期有息负债
    exclude_fin_re: bool = True        # 剔除金融地产（FCF 口径不同）
    momentum_months: int = 6           # 仅 fcf_3y_trend 生效
    rebalance_buffer_rank: int = 4     # 季频宽缓冲带减少边界无谓换仓
    max_per_industry: Optional[int] = 1
    exclude_symbols: Tuple[str, ...] = ()
    commission_rate: float = 0.0000845
    min_commission: float = 5.0
    slippage_bps: float = 10.0
    lot_size: int = 100
    dividend_tax_enabled: bool = True


def prepare_pit_value_records(
    income_df: pd.DataFrame,
    balancesheet_df: pd.DataFrame,
    cashflow_df: pd.DataFrame,
    fina_quality_df: pd.DataFrame,
) -> Dict[str, List[Dict[str, Any]]]:
    """按年报报告期合并四表并取各表最晚公告日作为 PIT 可见日 `ann_date`，返回按 end_date 升序记录列表。"""
    def _clean_annual(df: pd.DataFrame, cols: Sequence[str], ann_pref: Sequence[str]) -> pd.DataFrame:
        if df is None or df.empty:
            return pd.DataFrame(columns=["ts_code", "end_date", "eff_ann", *cols])
        sub = df.copy()
        eff = pd.Series([""] * len(sub), index=sub.index, dtype="object")
        for ac in ann_pref:
            if ac in sub.columns:
                cand = sub[ac].fillna("").astype(str).str.strip()
                eff = eff.where(eff != "", cand)
        sub["eff_ann"] = eff
        sub = sub[sub["end_date"].astype(str).str.endswith("1231") & (sub["eff_ann"] != "")]
        keep = ["ts_code", "end_date", "eff_ann"] + [c for c in cols if c in sub.columns]
        sub = sub[keep].sort_values(["ts_code", "end_date", "eff_ann"])
        return sub.drop_duplicates(["ts_code", "end_date"], keep="first")

    inc = _clean_annual(income_df, ["n_income_attr_p"], ("f_ann_date", "ann_date"))
    cf = _clean_annual(cashflow_df, ["n_cashflow_act", "c_pay_acq_const_fiolta"], ("f_ann_date", "ann_date"))
    bs = _clean_annual(
        balancesheet_df,
        ["total_assets", "total_liab", "goodwill", "money_cap", "st_borr", "lt_borr",
         "bond_payable", "non_cur_liab_due_1y", "total_hldr_eqy_exc_min_int"],
        ("f_ann_date", "ann_date"),
    )
    fq = _clean_annual(
        fina_quality_df,
        ["roe", "roe_dt", "roic", "grossprofit_margin", "debt_to_assets"],
        ("ann_date",),
    )
    if inc.empty or cf.empty or bs.empty or fq.empty:
        return {}

    m = inc.merge(cf, on=["ts_code", "end_date"], suffixes=("_inc", "_cf"))
    m = m.merge(bs, on=["ts_code", "end_date"], suffixes=("", "_bs"))
    m = m.merge(fq, on=["ts_code", "end_date"], suffixes=("", "_fq"))
    ann_cols = [c for c in m.columns if c.startswith("eff_ann")]
    m["ann_date"] = m[ann_cols].max(axis=1)
    m = m.sort_values(["ts_code", "end_date"])

    def _f(v: Any, default: float = 0.0) -> float:
        try:
            x = float(v)
            return x if math.isfinite(x) else default
        except (TypeError, ValueError):
            return default

    out: Dict[str, List[Dict[str, Any]]] = {}
    for r in m.itertuples(index=False):
        ni = _f(getattr(r, "n_income_attr_p", np.nan), float("nan"))
        ocf = _f(getattr(r, "n_cashflow_act", np.nan), float("nan"))
        capex = abs(_f(getattr(r, "c_pay_acq_const_fiolta", 0.0), 0.0))
        if not (math.isfinite(ni) and math.isfinite(ocf)):
            continue
        fcf = ocf - capex
        ta = _f(getattr(r, "total_assets", np.nan), float("nan"))
        tl = _f(getattr(r, "total_liab", np.nan), float("nan"))
        eq = _f(getattr(r, "total_hldr_eqy_exc_min_int", np.nan), float("nan"))
        gw = max(_f(getattr(r, "goodwill", 0.0), 0.0), 0.0)
        cash = max(_f(getattr(r, "money_cap", 0.0), 0.0), 0.0)
        st_debt = max(_f(getattr(r, "st_borr", 0.0), 0.0), 0.0) + max(_f(getattr(r, "non_cur_liab_due_1y", 0.0), 0.0), 0.0)
        lt_debt = max(_f(getattr(r, "lt_borr", 0.0), 0.0), 0.0) + max(_f(getattr(r, "bond_payable", 0.0), 0.0), 0.0)
        net_cash = cash - (st_debt + lt_debt)
        dta = _f(getattr(r, "debt_to_assets", np.nan), float("nan"))
        if not math.isfinite(dta) and math.isfinite(ta) and ta > 0 and math.isfinite(tl):
            dta = tl / ta * 100.0
        out.setdefault(str(r.ts_code), []).append({
            "ann_date": str(r.ann_date),
            "end_date": str(r.end_date),
            "ni": ni,
            "ocf": ocf,
            "capex": capex,
            "fcf": fcf,
            "equity": eq,
            "goodwill_to_equity": (gw / eq) if (math.isfinite(eq) and eq > 0) else 9.9,
            "money_cap": cash,
            "short_debt": st_debt,
            "net_cash": net_cash,
            "debt_to_assets": dta,
            "roe": _f(getattr(r, "roe", np.nan), float("nan")),
            "roe_dt": _f(getattr(r, "roe_dt", np.nan), float("nan")),
            "roic": _f(getattr(r, "roic", np.nan), float("nan")),
        })
    return out


def select_value_candidates_pit(
    signal_date: str,
    db_df: pd.DataFrame,
    adj_price_now: Dict[str, float],
    adj_price_prev: Dict[str, float],
    pit_value: Dict[str, List[Dict[str, Any]]],
    st_lookup: Dict[str, List[Tuple[str, str, str]]],
    name_map: Dict[str, str],
    ind_map: Dict[str, str],
    list_date_map: Dict[str, str],
    cfg: ValueConfig,
    daily_amount_qian: Optional[Dict[str, float]] = None,
) -> List[Dict[str, Any]]:
    """严格按 PIT 在 signal_date 上筛选并打分主板价值投资候选股。"""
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
    if cfg.mode in ("deep_net_cash", "deep_net_cash_trend"):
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
        # 资产负债表硬排雷
        if not math.isfinite(latest["debt_to_assets"]) or latest["debt_to_assets"] > cfg.max_debt_to_assets:
            continue
        if latest["goodwill_to_equity"] > cfg.max_goodwill_to_equity:
            continue
        if cfg.require_short_debt_covered and latest["money_cap"] < latest["short_debt"]:
            continue
        if latest["ni"] <= 0 or latest["ocf"] <= 0:
            continue

        mv_yuan = float(r.total_mv) * 10000.0
        pe = float(r.pe_ttm)
        pb = float(r.pb) if math.isfinite(float(r.pb or 0.0)) and float(r.pb or 0.0) > 0 else 99.0
        mom = 0.0
        if cfg.mode in ("fcf_3y_trend", "deep_net_cash_trend"):
            p_now = adj_price_now.get(code)
            p_prev = adj_price_prev.get(code)
            if p_now is None or p_prev is None or p_prev <= 0:
                continue
            mom = p_now / p_prev - 1.0
            if mom <= 0.0:
                continue

        if cfg.mode in ("fcf_3y", "fcf_3y_trend"):
            if len(recs) < 3:
                continue
            last3 = recs[-3:]
            # 连续 3 年自由现金流均为正（防周期股单年顶峰陷阱）
            if any(x["fcf"] <= 0 for x in last3):
                continue
            if latest["ocf"] < latest["ni"]:
                continue
            if not math.isfinite(latest["roe_dt"]) or latest["roe_dt"] < cfg.min_roe_dt:
                continue
            fcf_3y_avg = float(np.mean([x["fcf"] for x in last3]))
            fcf_yield = fcf_3y_avg / mv_yuan
            rows.append({
                "ts_code": code, "industry": ind, "close": float(r.close), "pe_ttm": pe, "pb": pb,
                "fcf_yield": fcf_yield, "roic": latest["roic"], "roe_dt": latest["roe_dt"],
                "mom": mom, "primary_metric": fcf_yield,
            })
        elif cfg.mode == "quality_garp":
            if len(recs) < 3:
                continue
            last3 = recs[-3:]
            roes = [x["roe_dt"] for x in last3]
            if any((not math.isfinite(v)) or v < cfg.min_roe_dt for v in roes):
                continue
            if not math.isfinite(latest["roic"]) or latest["roic"] < cfg.min_roic:
                continue
            if latest["fcf"] <= 0:
                continue
            rows.append({
                "ts_code": code, "industry": ind, "close": float(r.close), "pe_ttm": pe, "pb": pb,
                "roe_3y_avg": float(np.mean(roes)), "roic": latest["roic"],
                "ey": 1.0 / pe, "fcf_yield": latest["fcf"] / mv_yuan,
            })
        elif cfg.mode in ("deep_net_cash", "deep_net_cash_trend"):
            if latest["fcf"] <= 0 or latest["net_cash"] <= 0:
                continue
            nc_ratio = latest["net_cash"] / mv_yuan
            if nc_ratio < 0.15:
                continue
            rows.append({
                "ts_code": code, "industry": ind, "close": float(r.close), "pe_ttm": pe, "pb": pb,
                "nc_ratio": nc_ratio, "inv_pb": 1.0 / pb, "fcf_yield": latest["fcf"] / mv_yuan,
            })

    if not rows:
        return []
    cdf = pd.DataFrame(rows)
    if cfg.mode in ("fcf_3y", "fcf_3y_trend"):
        cdf["score"] = cdf["fcf_yield"].rank(pct=True)
    elif cfg.mode == "quality_garp":
        cdf["score"] = (
            cdf["roic"].rank(pct=True) * 0.35
            + cdf["roe_3y_avg"].rank(pct=True) * 0.35
            + cdf["ey"].rank(pct=True) * 0.30
        )
    elif cfg.mode in ("deep_net_cash", "deep_net_cash_trend"):
        cdf["score"] = cdf["nc_ratio"].rank(pct=True) * 0.55 + cdf["inv_pb"].rank(pct=True) * 0.45
    cdf = cdf.sort_values("score", ascending=False).reset_index(drop=True)
    return cdf.to_dict("records")


def run_value_pit_backtest(
    div_snap: Dict[str, Any],
    val_snap: Dict[str, Any],
    cfg: ValueConfig,
    start_ym: str = "201901",
) -> ExperimentalResult:
    """月度盯市、季频/半年频低换手调仓的主板价值投资严格 PIT 回测。"""
    month_pairs = div_snap["month_pairs"]
    daily_basic_map = div_snap["daily_basic"]
    daily_map = div_snap["daily"]
    adj_map = div_snap["adj_factor"]
    st_lookup = _build_st_lookup(div_snap["namechange"])
    sb = div_snap["stock_basic"]
    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    ind_map = dict(zip(sb["ts_code"].astype(str), sb.get("industry", pd.Series([""] * len(sb))).astype(str)))
    list_date_map = dict(zip(sb["ts_code"].astype(str), sb.get("list_date", pd.Series([""] * len(sb))).astype(str)))

    pit_value = prepare_pit_value_records(
        val_snap.get("income_annual") if isinstance(val_snap.get("income_annual"), pd.DataFrame) and not val_snap["income_annual"].empty else div_snap["income_annual"],
        val_snap["balancesheet_annual"],
        val_snap["cashflow_annual"],
        val_snap["fina_quality_annual"],
    )

    adj_close_by_sig: List[Dict[str, float]] = []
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
    # holds: sym -> {shares, entry_adj_price, entry_raw_price, last_adj_factor, hold_months, last_close}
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
    months_since_rebal = cfg.rebalance_every_months  # 首月立即建仓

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

        # 复权因子跳升视为分红/送股：同口径扣差别化红利个税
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
            cands = select_value_candidates_pit(
                sig_d, db_df, adj_close_by_sig[idx], adj_close_by_sig[prev_idx],
                pit_value, st_lookup, name_map, ind_map, list_date_map, cfg,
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

            # 1. 卖出非目标持仓（开盘跌停或停牌无法卖出则顺延）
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

            # 2. 买入新目标（开盘涨停或停牌跳过）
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

        # 按当月末收盘估值（下一个 month_pair 的 signal_date，或 exec_d）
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
# 共享日频主板矩阵预处理（供 T1 趋势止损与 S1 事件短波段复用，一次构建 <5s）
# ============================================================================

def build_daily_indicator_store(
    daily_df: pd.DataFrame,
    csi300_df: pd.DataFrame,
    breakout_windows: Sequence[int] = (20, 60),
) -> Dict[str, Any]:
    """将主板逐日 parquet 预处理为按日期索引的高效指标字典，严格无前视。"""
    df = daily_df.sort_values(["ts_code", "trade_date"]).reset_index(drop=True)
    # 复权价格（仅用于技术指标与总收益连续性；撮合用原始 open/pre_close）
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
    df["atr14"] = g["adj_tr"].transform(lambda s: s.rolling(14, min_periods=14).mean())
    df["vol_ma20"] = g["vol"].transform(lambda s: s.rolling(20, min_periods=15).mean())
    df["amt_ma20"] = g["amount"].transform(lambda s: s.rolling(20, min_periods=15).mean())
    df["ma20"] = g["adj_close"].transform(lambda s: s.rolling(20, min_periods=20).mean())
    df["ret_5d"] = g["adj_close"].transform(lambda s: s / s.shift(5) - 1.0)
    df["ret_10d"] = g["adj_close"].transform(lambda s: s / s.shift(10) - 1.0)
    df["ret_20d"] = g["adj_close"].transform(lambda s: s / s.shift(20) - 1.0)
    for n in breakout_windows:
        # 前 N 日（不含当日）最高收盘价，当日收盘突破则触发
        df[f"prev_high_{n}"] = g["adj_close"].transform(
            lambda s, win=n: s.shift(1).rolling(win, min_periods=win).max()
        )

    # 沪深 300 大盘择时指标
    idx = csi300_df.sort_values("trade_date").reset_index(drop=True).copy()
    idx["ma20"] = idx["close"].rolling(20, min_periods=20).mean()
    idx["ma60"] = idx["close"].rolling(60, min_periods=60).mean()
    idx["ma120"] = idx["close"].rolling(120, min_periods=120).mean()
    csi_map: Dict[str, Dict[str, float]] = {}
    for r in idx.itertuples(index=False):
        csi_map[str(r.trade_date)] = {
            "close": float(r.close),
            "ma20": float(r.ma20) if pd.notna(r.ma20) else float("nan"),
            "ma60": float(r.ma60) if pd.notna(r.ma60) else float("nan"),
            "ma120": float(r.ma120) if pd.notna(r.ma120) else float("nan"),
        }

    # 按交易日切片，便于日频事件循环 O(1) 查询
    dates = sorted(df["trade_date"].astype(str).unique().tolist())
    by_date: Dict[str, pd.DataFrame] = {
        str(dt): grp.set_index("ts_code", drop=False)
        for dt, grp in df.groupby("trade_date", sort=False)
    }
    return {"dates": dates, "by_date": by_date, "csi300": csi_map}


def build_pit_basic_quality_lookup(
    fina_q_df: pd.DataFrame,
    cashflow_df: pd.DataFrame,
) -> Dict[str, List[Tuple[str, float, float]]]:
    """构造简明 PIT 基本面排雷索引：ts_code -> [(ann_date, roe_dt, ocf)]（仅用于趋势/事件过滤垃圾股）。"""
    ocf_by_sym: Dict[str, List[Tuple[str, float]]] = {}
    if cashflow_df is not None and not cashflow_df.empty:
        cf = cashflow_df.copy()
        cf["eff_ann"] = cf["f_ann_date"].fillna(cf["ann_date"]).astype(str)
        cf = cf.dropna(subset=["ts_code", "n_cashflow_act"]).sort_values(["ts_code", "eff_ann"])
        for r in cf.itertuples(index=False):
            ocf_by_sym.setdefault(str(r.ts_code), []).append((str(r.eff_ann), float(r.n_cashflow_act)))

    out: Dict[str, List[Tuple[str, float, float]]] = {}
    if fina_q_df is None or fina_q_df.empty:
        return out
    fq = fina_q_df.dropna(subset=["ts_code", "ann_date", "roe_dt"]).sort_values(["ts_code", "ann_date", "end_date"])
    for r in fq.itertuples(index=False):
        sym = str(r.ts_code)
        ann = str(r.ann_date)
        roe_dt = float(r.roe_dt)
        # 匹配同日及之前最新年报 OCF（若无则保守记 0.0）
        ocf_val = 0.0
        for o_ann, o_v in ocf_by_sym.get(sym, ()):
            if o_ann <= ann:
                ocf_val = o_v
            else:
                break
        out.setdefault(sym, []).append((ann, roe_dt, ocf_val))
    return out


def _latest_basic_quality(
    q_lookup: Dict[str, List[Tuple[str, float, float]]],
    sym: str,
    as_of: str,
) -> Optional[Tuple[float, float]]:
    recs = q_lookup.get(sym)
    if not recs:
        return None
    best = None
    for ann, roe_dt, ocf in recs:
        if ann <= as_of:
            best = (roe_dt, ocf)
        else:
            break
    return best


# ============================================================================
# Family 2: T1 激进右侧趋势突破 + 硬性 ATR 追踪止损（逐日 OHLCV 真实撮合）
# ============================================================================

@dataclass(frozen=True)
class TrendBreakoutConfig:
    name: str = "T1_A_20日突破_ATR2.5止损"
    top_k: int = 2
    initial_capital: float = 13000.0
    breakout_window: int = 20          # 20 或 60 日新高突破
    min_vol_ratio: float = 1.5         # 放量确认：当日量 >= 1.5×20日均量
    max_ret_5d: float = 0.20           # 5 日涨幅过高不追末端高潮
    min_amt_ma20_qian: float = 100000.0  # 20 日均成交额 >= 1 亿元（Tushare 千元）
    max_stock_price: float = 45.0
    max_open_gap: float = 0.05         # 次日开盘高开 >5% 或涨停跳过不追
    regime_ma: Optional[str] = "ma60"  # "ma20" | "ma60" | "ma120" | None
    hard_stop_pct: float = 0.08        # 硬止损 -8%
    trailing_atr_mult: float = 2.5     # 最高收盘回撤 N×ATR14 追踪止损
    exit_below_ma20: bool = False      # 可选：破 MA20 离场
    require_quality_floor: bool = True # 要求最新 PIT roe_dt > 0 且 ocf > 0
    max_per_industry: Optional[int] = 1
    exclude_symbols: Tuple[str, ...] = ()
    commission_rate: float = 0.0000845
    min_commission: float = 5.0
    slippage_bps: float = 10.0
    lot_size: int = 100


def run_trend_breakout_backtest(
    store: Dict[str, Any],
    div_snap: Dict[str, Any],
    q_lookup: Dict[str, List[Tuple[str, float, float]]],
    cfg: TrendBreakoutConfig,
    start_date: str = "20190101",
) -> ExperimentalResult:
    """严格次日开盘撮合的主板趋势突破 + 每日 ATR 追踪止损回测。"""
    dates: List[str] = store["dates"]
    by_date: Dict[str, pd.DataFrame] = store["by_date"]
    csi_map: Dict[str, Dict[str, float]] = store["csi300"]
    st_lookup = _build_st_lookup(div_snap["namechange"])
    sb = div_snap["stock_basic"]
    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    ind_map = dict(zip(sb["ts_code"].astype(str), sb.get("industry", pd.Series([""] * len(sb))).astype(str)))
    excl_set = set(cfg.exclude_symbols) if cfg.exclude_symbols else set()

    high_col = f"prev_high_{cfg.breakout_window}"
    slip = cfg.slippage_bps / 10000.0
    cash = float(cfg.initial_capital)
    # holds: sym -> {shares, entry_adj_close, entry_af, entry_cost_yuan, peak_adj_close, hold_days, last_raw_close, last_af}
    holds: Dict[str, Dict[str, Any]] = {}
    pending_sells: Dict[str, str] = {}   # sym -> reason
    pending_buys: List[str] = []

    trade_log: List[Dict[str, Any]] = []
    exit_attr: Dict[str, int] = {}
    total_comm = 0.0
    total_stamp = 0.0
    total_trades = 0
    periods_in_cash = 0
    nav_dates: List[pd.Timestamp] = []
    nav_vals: List[float] = []

    for td in dates:
        if td < start_date:
            continue
        day_df = by_date.get(td)
        if day_df is None or day_df.empty:
            continue

        # --- 09:30 开盘撮合昨日收盘发出的卖单与买单 ---
        s_rate = stamp_duty_rate(td)
        for sym in list(pending_sells.keys()):
            reason = pending_sells[sym]
            if sym not in holds:
                pending_sells.pop(sym, None)
                continue
            if sym not in day_df.index:
                exit_attr["limit_down_blocked"] = exit_attr.get("limit_down_blocked", 0) + 1
                continue  # 停牌顺延
            row = day_df.loc[sym]
            op = float(row["open"])
            pc = float(row["pre_close"])
            af = float(row["adj_factor"])
            if op <= 0 or (pc > 0 and (op / pc - 1.0) <= -0.098):
                exit_attr["limit_down_blocked"] = exit_attr.get("limit_down_blocked", 0) + 1
                continue  # 一字跌停卖不出，保留挂单顺延至下一日
            pos = holds.pop(sym)
            pending_sells.pop(sym, None)
            ratio = (af / pos["entry_af"]) if pos["entry_af"] > 0 else 1.0
            sell_px = op * (1.0 - slip)
            notional = pos["shares"] * ratio * sell_px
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
                "shares": round(pos["shares"] * ratio, 1), "price": round(sell_px, 3),
                "fee": round(comm + stamp, 2), "reason": reason,
                "hold_days": pos["hold_days"],
                "pnl_pct": round(pnl_pct, 2), "pnl_yuan": round(pnl_yuan, 2),
            })

        if pending_buys and len(holds) < cfg.top_k:
            slots_free = cfg.top_k - len(holds)
            held_inds = {ind_map.get(s, "") for s in holds}
            actual_cands = []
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
                    "entry_af": af,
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
                    "fee": round(comm, 2), "reason": f"breakout_{cfg.breakout_window}d",
                })
        pending_buys = []

        # --- 15:00 收盘盯市 + 检查次日离场信号（T+1：当日新买须次日收盘后才可出信号？次日开盘已 T+1 可卖！）---
        val = cash
        for sym, pos in holds.items():
            pos["hold_days"] += 1
            if sym in day_df.index:
                row = day_df.loc[sym]
                ac = float(row["adj_close"])
                af = float(row["adj_factor"])
                pos["last_raw_close"] = float(row["close"])
                pos["last_af"] = af
                if ac > pos["peak_adj_close"]:
                    pos["peak_adj_close"] = ac
                atr = float(row["atr14"]) if pd.notna(row["atr14"]) else 0.0
                ma20 = float(row["ma20"]) if pd.notna(row["ma20"]) else 0.0
                if sym not in pending_sells:
                    if ac <= pos["entry_adj_price"] * (1.0 - cfg.hard_stop_pct):
                        pending_sells[sym] = "hard_stop"
                    elif atr > 0 and ac <= pos["peak_adj_close"] - cfg.trailing_atr_mult * atr:
                        pending_sells[sym] = "atr_trailing_stop"
                    elif cfg.exit_below_ma20 and ma20 > 0 and ac < ma20:
                        pending_sells[sym] = "ma_exit"
            ratio = (pos["last_af"] / pos["entry_af"]) if pos["entry_af"] > 0 else 1.0
            val += pos["shares"] * ratio * pos["last_raw_close"]

        if not holds:
            periods_in_cash += 1
        nav_dates.append(pd.Timestamp(td))
        nav_vals.append(round(val, 2))

        # --- 15:00 收盘筛选次日突破候选（仅当大盘处于强势且有空余仓位）---
        if len(holds) - len(pending_sells) >= cfg.top_k:
            continue
        if cfg.regime_ma is not None:
            csi = csi_map.get(td)
            if not csi or not math.isfinite(csi.get(cfg.regime_ma, float("nan"))) or csi["close"] <= csi[cfg.regime_ma]:
                continue

        # 向量化初筛：突破 N 日高点 + 放量 + 流动性 + 股价上限 + 5日未过热
        cond = (
            day_df[high_col].notna()
            & (day_df["adj_close"] > day_df[high_col])
            & day_df["vol_ma20"].notna()
            & (day_df["vol"] >= cfg.min_vol_ratio * day_df["vol_ma20"])
            & day_df["amt_ma20"].notna()
            & (day_df["amt_ma20"] >= cfg.min_amt_ma20_qian)
            & (day_df["close"] > 0.0)
            & (day_df["close"] <= cfg.max_stock_price)
            & day_df["ret_5d"].notna()
            & (day_df["ret_5d"] <= cfg.max_ret_5d)
            & day_df["ret_20d"].notna()
        )
        sub = day_df.loc[cond]
        if sub.empty:
            continue
        sub = sub.sort_values("ret_20d", ascending=False)
        picked: List[str] = []
        for r in sub.itertuples(index=False):
            sym = str(r.ts_code)
            if sym in holds or (excl_set and sym in excl_set):
                continue
            if _is_st_on_date(sym, td, st_lookup, name_map.get(sym, "")):
                continue
            if cfg.require_quality_floor:
                q = _latest_basic_quality(q_lookup, sym, td)
                if q is None or q[0] <= 0.0 or q[1] <= 0.0:
                    continue
            picked.append(sym)
            if len(picked) >= cfg.top_k * 4:
                break
        pending_buys = picked

    eq = pd.Series(nav_vals, index=pd.DatetimeIndex(nav_dates)).sort_index()
    eq = eq[~eq.index.duplicated(keep="last")]
    return ExperimentalResult(
        name=cfg.name,
        equity_curve=eq,
        trade_log=trade_log,
        exit_attribution=exit_attr,
        total_commission=total_comm,
        total_stamp_duty=total_stamp,
        total_trades=total_trades,
        periods_in_cash=periods_in_cash,
        total_periods=len(nav_vals),
        freq_per_year=252.0,
    )


# ============================================================================
# Family 3: S1 激进事件催化短波段（业绩大幅预增 / 高管增持 / 回购，集中 Top-1）
# ============================================================================

@dataclass(frozen=True)
class EventSwingConfig:
    name: str = "S1_A_业绩大幅预增波段"
    event_mode: str = "forecast_jump"  # "forecast_jump" | "insider_buy" | "repurchase" | "event_combo"
    top_k: int = 1                     # 单票集中 ¥13k（华泰 ¥5 佣金占比仅万 3.8）
    initial_capital: float = 13000.0
    max_hold_days: int = 15            # 固定事件窗口退出
    hard_stop_pct: float = 0.08
    trailing_atr_mult: float = 2.5
    max_pre_event_ret_10d: float = 0.15  # 公告前 10 日已暴涨 >15% 跳过（防抢跑）
    max_open_gap: float = 0.05         # 次日开盘高开 >5% 或涨停跳过
    min_amt_ma20_qian: float = 50000.0 # 20 日均成交额 >= 5000 万
    max_stock_price: float = 65.0      # 单票 ¥13k 可买 100 股的上限
    regime_ma: Optional[str] = None    # 可选大盘择时
    min_forecast_pct: float = 80.0     # 预增下限 (%)
    min_last_net_wan: float = 3000.0   # 上年基数净利润 >= 3000 万（防微利基数暴增）
    min_insider_ratio: float = 0.10    # 高管/股东增持比例下限 (%)
    min_repurchase_yuan: float = 5e7   # 回购金额下限 5000 万
    exclude_symbols: Tuple[str, ...] = ()
    commission_rate: float = 0.0000845
    min_commission: float = 5.0
    slippage_bps: float = 10.0
    lot_size: int = 100


def build_event_signal_calendar(
    dates: Sequence[str],
    forecast_df: pd.DataFrame,
    holdertrade_df: pd.DataFrame,
    repurchase_df: pd.DataFrame,
    cfg: EventSwingConfig,
) -> Dict[str, List[Tuple[str, float]]]:
    """将公告事件严格映射到首个 `exec_date > ann_date` 对应的前一日信号槽，保证绝对零前视。"""
    import bisect

    sorted_dates = sorted(set(str(d) for d in dates))

    def _map_to_signal_slot(ann_date: str) -> Optional[str]:
        # 找到第一个严格 > ann_date 的交易日 exec_d；在 exec_d 的前一个交易日收盘放入 pending_buys
        pos = bisect.bisect_right(sorted_dates, ann_date)
        if pos <= 0 or pos >= len(sorted_dates):
            return None
        return sorted_dates[pos - 1]

    out: Dict[str, Dict[str, float]] = {}

    def _add(ann_d: str, sym: str, strength: float) -> None:
        if not is_main_board(sym):
            return
        slot = _map_to_signal_slot(ann_d)
        if slot is None:
            return
        cur = out.setdefault(slot, {})
        if strength > cur.get(sym, -1e18):
            cur[sym] = strength

    if cfg.event_mode == "forecast_jump" and forecast_df is not None and not forecast_df.empty:
        fc = forecast_df[forecast_df["type"].isin(["预增", "略增", "扭亏"])].copy()
        for r in fc.itertuples(index=False):
            ann = str(getattr(r, "ann_date", "") or "")
            sym = str(getattr(r, "ts_code", "") or "")
            pmin = float(getattr(r, "p_change_min", np.nan) or np.nan)
            last_net = float(getattr(r, "last_parent_net", np.nan) or np.nan)
            if not ann or not math.isfinite(pmin) or pmin < cfg.min_forecast_pct:
                continue
            if not math.isfinite(last_net) or last_net < cfg.min_last_net_wan:
                continue
            _add(ann, sym, pmin)

    elif cfg.event_mode == "insider_buy" and holdertrade_df is not None and not holdertrade_df.empty:
        for r in holdertrade_df.itertuples(index=False):
            ann = str(getattr(r, "ann_date", "") or "")
            sym = str(getattr(r, "ts_code", "") or "")
            htype = str(getattr(r, "holder_type", "") or "").upper()
            ratio = float(getattr(r, "change_ratio", np.nan) or np.nan)
            if not ann or htype not in ("G", "C"):
                continue
            if not math.isfinite(ratio) or ratio < cfg.min_insider_ratio:
                continue
            _add(ann, sym, ratio)

    elif cfg.event_mode == "repurchase" and repurchase_df is not None and not repurchase_df.empty:
        # 严格零前视：Tushare repurchase 的预案/股东大会通过行 `amount` 会被事后回填为数月后最终完成金额，
        # 绝不可用于历史筛选或排序！仅使用公告当日确定可见的 `proc == "预案"` 与 `high_limit > 0`。
        for r in repurchase_df.itertuples(index=False):
            ann = str(getattr(r, "ann_date", "") or "")
            sym = str(getattr(r, "ts_code", "") or "")
            proc = str(getattr(r, "proc", "") or "")
            hl = float(getattr(r, "high_limit", np.nan) or np.nan)
            end_d = str(getattr(r, "end_date", "") or "")
            if not ann or proc != "预案" or not (math.isfinite(hl) and hl > 0):
                continue
            if end_d and end_d != "nan" and end_d > ann:
                continue
            _add(ann, sym, 1.0)

    elif cfg.event_mode == "event_combo":
        # 多事件共振（严格零前视）：高管/控股股东增持或回购预案(不用事后amount) + 过去 60 自然日内正面业绩预告
        fc_dates: Dict[str, List[Tuple[str, float]]] = {}
        if forecast_df is not None and not forecast_df.empty:
            fc = forecast_df[forecast_df["type"].isin(["预增", "略增", "扭亏"])]
            for r in fc.itertuples(index=False):
                ann = str(getattr(r, "ann_date", "") or "")
                sym = str(getattr(r, "ts_code", "") or "")
                pmin = float(getattr(r, "p_change_min", np.nan) or np.nan)
                if ann and math.isfinite(pmin) and pmin >= 30.0:
                    fc_dates.setdefault(sym, []).append((ann, pmin))
        for sym in fc_dates:
            fc_dates[sym].sort()

        def _has_recent_fc(sym: str, ann: str) -> float:
            best = 0.0
            for fa, pm in fc_dates.get(sym, ()):
                if fa <= ann and (pd.Timestamp(ann) - pd.Timestamp(fa)).days <= 60:
                    best = max(best, pm)
            return best

        if holdertrade_df is not None and not holdertrade_df.empty:
            for r in holdertrade_df.itertuples(index=False):
                ann = str(getattr(r, "ann_date", "") or "")
                sym = str(getattr(r, "ts_code", "") or "")
                htype = str(getattr(r, "holder_type", "") or "").upper()
                ratio = float(getattr(r, "change_ratio", np.nan) or np.nan)
                if not ann or htype not in ("G", "C") or not math.isfinite(ratio) or ratio < 0.05:
                    continue
                fc_pm = _has_recent_fc(sym, ann)
                if fc_pm > 0:
                    _add(ann, sym, fc_pm + ratio * 100.0)
        if repurchase_df is not None and not repurchase_df.empty:
            for r in repurchase_df.itertuples(index=False):
                ann = str(getattr(r, "ann_date", "") or "")
                sym = str(getattr(r, "ts_code", "") or "")
                proc = str(getattr(r, "proc", "") or "")
                hl = float(getattr(r, "high_limit", np.nan) or np.nan)
                if not ann or proc != "预案" or not (math.isfinite(hl) and hl > 0):
                    continue
                fc_pm = _has_recent_fc(sym, ann)
                if fc_pm > 0:
                    _add(ann, sym, fc_pm)

    return {
        slot: sorted(sym_map.items(), key=lambda x: x[1], reverse=True)
        for slot, sym_map in out.items()
    }


def run_event_swing_backtest(
    store: Dict[str, Any],
    div_snap: Dict[str, Any],
    r5_snap: Dict[str, Any],
    val_snap: Dict[str, Any],
    q_lookup: Dict[str, List[Tuple[str, float, float]]],
    cfg: EventSwingConfig,
    start_date: str = "20190101",
) -> ExperimentalResult:
    """严格公告次日开盘撮合的主板事件催化短波段回测（防抢跑、高开跳过、跌停锁死、硬止损+固定持有窗）。"""
    dates: List[str] = store["dates"]
    by_date: Dict[str, pd.DataFrame] = store["by_date"]
    csi_map: Dict[str, Dict[str, float]] = store["csi300"]
    st_lookup = _build_st_lookup(div_snap["namechange"])
    sb = div_snap["stock_basic"]
    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    excl_set = set(cfg.exclude_symbols) if cfg.exclude_symbols else set()

    event_cal = build_event_signal_calendar(
        dates,
        r5_snap.get("forecast_all", pd.DataFrame()),
        val_snap.get("holdertrade_in", pd.DataFrame()),
        val_snap.get("repurchase", pd.DataFrame()),
        cfg,
    )

    slip = cfg.slippage_bps / 10000.0
    cash = float(cfg.initial_capital)
    holds: Dict[str, Dict[str, Any]] = {}
    pending_sells: Dict[str, str] = {}
    pending_buys: List[str] = []

    trade_log: List[Dict[str, Any]] = []
    exit_attr: Dict[str, int] = {}
    total_comm = 0.0
    total_stamp = 0.0
    total_trades = 0
    periods_in_cash = 0
    nav_dates: List[pd.Timestamp] = []
    nav_vals: List[float] = []

    for td in dates:
        if td < start_date:
            continue
        day_df = by_date.get(td)
        if day_df is None or day_df.empty:
            continue

        s_rate = stamp_duty_rate(td)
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
            af = float(row["adj_factor"])
            if op <= 0 or (pc > 0 and (op / pc - 1.0) <= -0.098):
                exit_attr["limit_down_blocked"] = exit_attr.get("limit_down_blocked", 0) + 1
                continue
            pos = holds.pop(sym)
            pending_sells.pop(sym, None)
            ratio = (af / pos["entry_af"]) if pos["entry_af"] > 0 else 1.0
            sell_px = op * (1.0 - slip)
            notional = pos["shares"] * ratio * sell_px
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
                "shares": round(pos["shares"] * ratio, 1), "price": round(sell_px, 3),
                "fee": round(comm + stamp, 2), "reason": reason,
                "hold_days": pos["hold_days"],
                "pnl_pct": round(pnl_pct, 2), "pnl_yuan": round(pnl_yuan, 2),
            })

        if pending_buys and len(holds) < cfg.top_k:
            slots_free = cfg.top_k - len(holds)
            chosen: List[str] = []
            for sym in pending_buys:
                if sym in holds or sym not in day_df.index:
                    continue
                row = day_df.loc[sym]
                op = float(row["open"])
                pc = float(row["pre_close"])
                if op <= 0 or (pc > 0 and ((op / pc - 1.0) >= 0.098 or (op / pc - 1.0) > cfg.max_open_gap)):
                    exit_attr["limit_up_or_gap_skipped"] = exit_attr.get("limit_up_or_gap_skipped", 0) + 1
                    continue
                chosen.append(sym)
                if len(chosen) >= slots_free:
                    break
            for j, sym in enumerate(chosen):
                row = day_df.loc[sym]
                op = float(row["open"])
                af = float(row["adj_factor"])
                budget = cash / max(len(chosen) - j, 1)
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
                    "entry_af": af,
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
                    "fee": round(comm, 2), "reason": cfg.event_mode,
                })
        pending_buys = []

        # 15:00 收盘盯市 + 检查离场（固定持有窗到期 / 硬止损 / ATR追踪止损）
        val = cash
        for sym, pos in holds.items():
            pos["hold_days"] += 1
            if sym in day_df.index:
                row = day_df.loc[sym]
                ac = float(row["adj_close"])
                af = float(row["adj_factor"])
                pos["last_raw_close"] = float(row["close"])
                pos["last_af"] = af
                if ac > pos["peak_adj_close"]:
                    pos["peak_adj_close"] = ac
                atr = float(row["atr14"]) if pd.notna(row["atr14"]) else 0.0
                if sym not in pending_sells:
                    if ac <= pos["entry_adj_price"] * (1.0 - cfg.hard_stop_pct):
                        pending_sells[sym] = "hard_stop"
                    elif atr > 0 and ac <= pos["peak_adj_close"] - cfg.trailing_atr_mult * atr:
                        pending_sells[sym] = "atr_trailing_stop"
                    elif pos["hold_days"] >= cfg.max_hold_days:
                        pending_sells[sym] = "holding_period_expired"
            ratio = (pos["last_af"] / pos["entry_af"]) if pos["entry_af"] > 0 else 1.0
            val += pos["shares"] * ratio * pos["last_raw_close"]

        if not holds:
            periods_in_cash += 1
        nav_dates.append(pd.Timestamp(td))
        nav_vals.append(round(val, 2))

        # 15:00 检索当日收盘映射到次日开盘的公告事件
        if len(holds) - len(pending_sells) >= cfg.top_k:
            continue
        if cfg.regime_ma is not None:
            csi = csi_map.get(td)
            if not csi or not math.isfinite(csi.get(cfg.regime_ma, float("nan"))) or csi["close"] <= csi[cfg.regime_ma]:
                continue

        ev_list = event_cal.get(td)
        if not ev_list:
            continue
        picked: List[str] = []
        for sym, _strength in ev_list:
            if sym in holds or (excl_set and sym in excl_set) or sym not in day_df.index:
                continue
            if _is_st_on_date(sym, td, st_lookup, name_map.get(sym, "")):
                continue
            row = day_df.loc[sym]
            if float(row["close"]) <= 0 or float(row["close"]) > cfg.max_stock_price:
                continue
            amt20 = float(row["amt_ma20"]) if pd.notna(row["amt_ma20"]) else 0.0
            if amt20 < cfg.min_amt_ma20_qian:
                continue
            ret10 = float(row["ret_10d"]) if pd.notna(row["ret_10d"]) else 0.0
            if ret10 > cfg.max_pre_event_ret_10d:
                exit_attr["pre_runup_skipped"] = exit_attr.get("pre_runup_skipped", 0) + 1
                continue
            if cfg.event_mode in ("insider_buy", "repurchase"):
                q = _latest_basic_quality(q_lookup, sym, td)
                if q is None or q[0] <= 0.0:
                    continue
            picked.append(sym)
            if len(picked) >= 5:
                break
        pending_buys = picked

    eq = pd.Series(nav_vals, index=pd.DatetimeIndex(nav_dates)).sort_index()
    eq = eq[~eq.index.duplicated(keep="last")]
    return ExperimentalResult(
        name=cfg.name,
        equity_curve=eq,
        trade_log=trade_log,
        exit_attribution=exit_attr,
        total_commission=total_comm,
        total_stamp_duty=total_stamp,
        total_trades=total_trades,
        periods_in_cash=periods_in_cash,
        total_periods=len(nav_vals),
        freq_per_year=252.0,
    )
