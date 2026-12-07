# -*- coding: utf-8 -*-
"""多风险档位策略回测引擎（R1 保守固收+ / R4 激进进攻 ETF / R5 四大主板激进个股流派）

设计纪律（严格对齐 ¥13,000 + 华泰不免五最低 ¥5 + 100 股/份整手 + 仅主板个股与场内 ETF 权限）：
1. 零未来函数：
   - R1/R4：t-1 收盘生成信号，t 日开盘价撮合；
   - R5：严格按财报/预告公告日 `ann_date <= signal_date` 截断 PIT 数据，次月首个交易日 09:30 开盘撮合，
     涨跌停闸严格采用开盘涨跌幅 `(open * adj) / prev_adj_close - 1`（杜绝 15:00 收盘前视）。
2. 零幸存者偏差：涵盖退市股票 + `namechange` 动态剔除 ST/*ST/退市风险股 + 上市满 1 年过滤。
3. 真实成本与整手：华泰不免五 `max(notional * 0.0000845, 5.0)` + A 股卖出印花税（2023-08-28 减半）
   + 差别化红利税（20%/10%/0%）+ 双边滑点（默认单边 10bp = 往返 0.2%）+ 100 股/份整手。
4. 零参数扫雷：所有档位均执行预注册固定范式，支持 `exclude_symbols` 做 Leave-Top-K-Out 证伪压测。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from quant_research.backtest.cross_asset_etf import (
    BacktestResult,
    CrossAssetConfig,
    build_price_panel,
    run_cross_asset_backtest,
)
from quant_research.backtest.high_dividend_momentum import (
    HighDivResult,
    _build_st_lookup,
    _is_st_on_date,
    _prepare_pit_financials,
    dividend_tax_rate,
    is_main_board,
    latest_pit_ni_ocf,
    stamp_duty_rate,
)

# R1 保守防御档默认配置：50% 城投债 ETF (~¥1,036/手) + 25% 红利低波 (~¥125/手) + 25% 黄金 (~¥743/手)
DEFAULT_R1_WEIGHTS: Tuple[Tuple[str, float], ...] = (
    ("511220.SH", 0.50),
    ("512890.SH", 0.25),
    ("518880.SH", 0.25),
)

# R4 纯进攻高弹性 ETF 池（刻意不含黄金/豆粕/红利低波/沪深300；普通账户均合法可买）
AGGRESSIVE_OFFENSIVE_ETF_POOL: Tuple[str, ...] = (
    "159915.SZ",  # 创业板ETF (20%)
    "588000.SH",  # 科创50ETF (20%)
    "512480.SH",  # 半导体ETF
    "512880.SH",  # 证券ETF
    "513180.SH",  # 恒生科技ETF
    "513100.SH",  # 纳指ETF
)


@dataclass(frozen=True)
class ConservativeAllWeatherConfig:
    """R1 保守防御档（固收+迷你全天候，阈值再平衡）参数。"""

    target_weights: Tuple[Tuple[str, float], ...] = DEFAULT_R1_WEIGHTS
    initial_capital: float = 13000.0
    drift_threshold: float = 0.08     # 任一资产偏离目标权重超 8% 触发再平衡
    min_trade_yuan: float = 1000.0    # 单笔调仓金额不足 ¥1,000 不动，避免 ¥5 底佣无效磨损
    commission_rate: float = 0.0000845
    min_commission: float = 5.0
    slippage_bps: float = 10.0
    lot_size: int = 100


def build_r4_aggressive_etf_config(
    *,
    initial_capital: float = 13000.0,
    symbols: Tuple[str, ...] = AGGRESSIVE_OFFENSIVE_ETF_POOL,
    ma_filter_days: int = 20,
    vol_adjust: bool = False,
) -> CrossAssetConfig:
    """构造预注册 R4 纯进攻高弹性 ETF 轮动配置（复用 CrossAssetConfig 与回测引擎）。"""
    return CrossAssetConfig(
        symbols=symbols,
        defensive_symbol=None,
        lookback=20,
        top_k=1,
        rebalance_interval=1,
        min_hold_days=3,
        min_score=0.05,
        exit_score=0.0,
        max_score=6.0,
        max_1d_drop=-0.05,
        buffer_abs=0.10,
        buffer_ratio=0.15,
        ma_filter_days=ma_filter_days,
        initial_capital=initial_capital,
        commission_rate=0.0000845,
        min_commission=5.0,
        slippage_bps=10.0,
        lot_size=100,
        park_in_defensive=False,
        vol_adjust=vol_adjust,
    )


def run_conservative_all_weather_backtest(
    feeds: Dict[str, pd.DataFrame],
    cfg: ConservativeAllWeatherConfig,
    start_date: str = "2019-01-01",
    end_date: Optional[str] = None,
) -> BacktestResult:
    """运行 R1 保守防御档（固收+迷你全天候）日频估值 + 月末阈值再平衡回测。

    严格零前视：月末收市（bar i-1）检查权重偏离，若超阈值则在次月首个交易日（bar i）开盘价撮合。
    """
    weights = dict(cfg.target_weights)
    syms = list(weights.keys())
    px_close_raw, px_close_mtm = build_price_panel(
        feeds, syms, price_col="close", start_date=start_date, end_date=end_date
    )
    px_exec_raw, _ = build_price_panel(
        feeds, syms, price_col="open", start_date=start_date, end_date=end_date
    )
    if px_close_raw.empty:
        raise ValueError("R1 feeds 无可用价格数据")
    px_exec_raw = px_exec_raw.reindex(index=px_close_raw.index, columns=px_close_raw.columns)

    # 等全部配置标的都已上市后再开始建仓（例如 512890 于 2019-01-18 上市）
    valid_mask = px_close_raw[syms].notna().all(axis=1)
    if not valid_mask.any():
        raise ValueError("R1 配置标的缺少共同交易区间")
    first_valid_dt = px_close_raw.index[valid_mask][0]
    px_close_raw = px_close_raw.loc[first_valid_dt:]
    px_close_mtm = px_close_mtm.loc[first_valid_dt:]
    px_exec_raw = px_exec_raw.loc[first_valid_dt:]

    dates = px_close_raw.index
    slip = cfg.slippage_bps / 10000.0
    cash = float(cfg.initial_capital)
    holds: Dict[str, int] = {s: 0 for s in syms}
    total_comm = 0.0
    total_slip = 0.0
    total_trades = 0
    ticket_vals: List[float] = []
    trade_log: List[Dict[str, object]] = []
    nav_list: List[float] = []
    initialized = False

    for i, dt in enumerate(dates):
        is_month_start = (i == 0) or (dt.month != dates[i - 1].month)
        should_rebalance = False
        if not initialized:
            should_rebalance = True
        elif is_month_start and i > 0:
            # 严格基于昨日（月末）收盘价计算偏离度
            prev_row = px_close_mtm.iloc[i - 1]
            prev_nav = cash + sum(holds[s] * float(prev_row[s]) for s in syms if holds[s] > 0)
            if prev_nav > 0:
                max_drift = max(
                    abs((holds[s] * float(prev_row[s]) / prev_nav) - weights[s])
                    for s in syms
                )
                if max_drift > cfg.drift_threshold:
                    should_rebalance = True

        if should_rebalance:
            open_row = px_exec_raw.iloc[i]
            close_row = px_close_mtm.iloc[i]
            exec_px: Dict[str, float] = {}
            for s in syms:
                p = float(open_row[s]) if pd.notna(open_row[s]) and float(open_row[s]) > 0 else float(close_row[s])
                exec_px[s] = p

            cur_nav = cash + sum(holds[s] * exec_px[s] for s in syms)
            # 先卖超配项释放现金，再买低配项
            sells: List[Tuple[str, int, float]] = []
            buys: List[Tuple[str, int, float]] = []
            for s in syms:
                target_val = cur_nav * weights[s]
                cur_val = holds[s] * exec_px[s]
                diff_val = target_val - cur_val
                if not initialized:
                    if diff_val > 0:
                        lots = int(diff_val // (exec_px[s] * (1.0 + slip) * cfg.lot_size))
                        if lots > 0:
                            buys.append((s, lots * cfg.lot_size, exec_px[s]))
                else:
                    if diff_val <= -cfg.min_trade_yuan and holds[s] > 0:
                        lots = min(holds[s] // cfg.lot_size, int(abs(diff_val) // (exec_px[s] * cfg.lot_size)))
                        if lots > 0:
                            sells.append((s, lots * cfg.lot_size, exec_px[s]))
                    elif diff_val >= cfg.min_trade_yuan:
                        lots = int(diff_val // (exec_px[s] * (1.0 + slip) * cfg.lot_size))
                        if lots > 0:
                            buys.append((s, lots * cfg.lot_size, exec_px[s]))

            for s, sh, opx in sells:
                fill = opx * (1.0 - slip)
                notional = sh * fill
                comm = max(notional * cfg.commission_rate, cfg.min_commission)
                cash += notional - comm
                holds[s] -= sh
                total_comm += comm
                total_slip += sh * opx * slip
                total_trades += 1
                ticket_vals.append(notional)
                trade_log.append({
                    "date": dt.strftime("%Y-%m-%d"), "symbol": s, "side": "SELL",
                    "shares": sh, "price": round(fill, 4), "comm": round(comm, 2),
                })

            for s, sh, opx in buys:
                fill = opx * (1.0 + slip)
                max_lots = int(max(cash - cfg.min_commission, 0.0) // (fill * cfg.lot_size))
                eff_sh = min(sh, max_lots * cfg.lot_size)
                if eff_sh <= 0:
                    continue
                notional = eff_sh * fill
                comm = max(notional * cfg.commission_rate, cfg.min_commission)
                while eff_sh > 0 and notional + comm > cash:
                    eff_sh -= cfg.lot_size
                    notional = eff_sh * fill
                    comm = max(notional * cfg.commission_rate, cfg.min_commission)
                if eff_sh <= 0:
                    continue
                cash -= notional + comm
                holds[s] += eff_sh
                total_comm += comm
                total_slip += eff_sh * opx * slip
                total_trades += 1
                ticket_vals.append(notional)
                trade_log.append({
                    "date": dt.strftime("%Y-%m-%d"), "symbol": s, "side": "BUY",
                    "shares": eff_sh, "price": round(fill, 4), "comm": round(comm, 2),
                })
            initialized = True

        # 当日收盘估值
        c_row = px_close_mtm.iloc[i]
        nav = cash + sum(holds[s] * float(c_row[s]) for s in syms if holds[s] > 0)
        nav_list.append(nav)

    nav_series = pd.Series(nav_list, index=dates, name="nav")
    days = max((dates[-1] - dates[0]).days, 1)
    years = days / 365.25
    final_val = float(nav_series.iloc[-1])
    total_ret = final_val / cfg.initial_capital - 1.0
    cagr = (final_val / cfg.initial_capital) ** (1.0 / max(years, 0.25)) - 1.0
    peak = nav_series.cummax()
    mdd = float((nav_series / peak - 1.0).min())
    calmar = float(cagr / abs(mdd)) if mdd < 0 else 0.0
    daily_rets = nav_series.pct_change().dropna()
    sharpe = float((daily_rets.mean() / daily_rets.std()) * math.sqrt(252.0)) if daily_rets.std() > 0 else 0.0
    down = daily_rets[daily_rets < 0]
    sortino = float((daily_rets.mean() / down.std()) * math.sqrt(252.0)) if len(down) > 1 and down.std() > 0 else 0.0

    ann_rets: Dict[str, float] = {}
    for yr, grp in nav_series.groupby(nav_series.index.year):
        if len(grp) >= 2:
            prev_idx = nav_series.index.get_loc(grp.index[0])
            base = float(nav_series.iloc[prev_idx - 1]) if isinstance(prev_idx, int) and prev_idx > 0 else float(grp.iloc[0])
            ann_rets[str(yr)] = float(grp.iloc[-1] / base - 1.0) if base > 0 else 0.0

    # 用虚拟 CrossAssetConfig 封装 summary 字段兼容
    proxy_cfg = CrossAssetConfig(
        symbols=tuple(syms),
        initial_capital=cfg.initial_capital,
        commission_rate=cfg.commission_rate,
        min_commission=cfg.min_commission,
        slippage_bps=cfg.slippage_bps,
        lot_size=cfg.lot_size,
    )
    return BacktestResult(
        config=proxy_cfg,
        start_date=dates[0].strftime("%Y-%m-%d"),
        end_date=dates[-1].strftime("%Y-%m-%d"),
        final_value=final_val,
        total_return=total_ret,
        cagr=cagr,
        max_drawdown=mdd,
        calmar=calmar,
        sharpe=sharpe,
        sortino=sortino,
        total_trades=total_trades,
        trades_per_year=total_trades / max(years, 0.25),
        total_commission=total_comm,
        total_slippage=total_slip,
        avg_ticket_value=float(np.mean(ticket_vals)) if ticket_vals else 0.0,
        cash_days_ratio=0.0,
        annual_returns=ann_rets,
        nav_series=nav_series,
        trade_log=trade_log,
    )


# =====================================================================
# R5 四大激进主板个股流派（严格 PIT、零前视开盘闸、¥13k + 华泰 ¥5）
# =====================================================================

@dataclass(frozen=True)
class AggressiveStockConfig:
    """R5 主板激进个股统一回测配置。"""

    paradigm: str = "R5_A"  # "R5_A" | "R5_B" | "R5_C" | "R5_D"
    top_k: int = 2
    initial_capital: float = 13000.0
    max_stock_price: float = 30.0
    min_daily_amount_wan: float = 5000.0
    min_listed_days: int = 365
    rebalance_buffer_rank: int = 3     # 保留前 top_k + buffer（如 Top-5）内的已有持仓
    max_per_industry: Optional[int] = 1
    csi300_ma120_gate: bool = False    # 固定对照开关：信号日 510300.SH < MA120 时空仓防守
    max_open_gap_pct: float = 9.8      # 开盘涨幅拦截阈值（R5_B 默认 7.0 防追一字板见光死）
    exclude_symbols: Tuple[str, ...] = ()
    commission_rate: float = 0.0000845
    min_commission: float = 5.0
    slippage_bps: float = 10.0
    lot_size: int = 100
    dividend_tax_enabled: bool = True


def _prepare_pit_quarterly_indicators(
    fina_df: pd.DataFrame,
) -> Dict[str, List[Tuple[str, str, float, float, float, float, float]]]:
    """按 ts_code 索引季度财务指标：[(ann_date, end_date, roe, netprofit_yoy, q_profit_yoy, q_profit_qoq, ocfps)]。

    同一股票同一报告期仅保留最早公告记录，按 end_date 升序排列。
    """
    if fina_df is None or fina_df.empty:
        return {}
    df = fina_df.copy()
    df["ann_date"] = df["ann_date"].astype(str)
    df["end_date"] = df["end_date"].astype(str)
    df = df.dropna(subset=["ts_code", "ann_date", "end_date"])
    df = df[df["ann_date"].str.len() == 8]
    df = df.sort_values(["ts_code", "end_date", "ann_date"]).drop_duplicates(["ts_code", "end_date"], keep="first")

    out: Dict[str, List[Tuple[str, str, float, float, float, float, float]]] = {}
    for r in df.itertuples(index=False):
        out.setdefault(str(r.ts_code), []).append((
            str(r.ann_date),
            str(r.end_date),
            float(r.roe) if pd.notna(getattr(r, "roe", None)) else float("nan"),
            float(r.netprofit_yoy) if pd.notna(getattr(r, "netprofit_yoy", None)) else float("nan"),
            float(r.q_profit_yoy) if pd.notna(getattr(r, "q_profit_yoy", None)) else float("nan"),
            float(r.q_profit_qoq) if pd.notna(getattr(r, "q_profit_qoq", None)) else float("nan"),
            float(r.ocfps) if pd.notna(getattr(r, "ocfps", None)) else float("nan"),
        ))
    return out


def _prepare_pit_forecasts(
    forecast_df: pd.DataFrame,
) -> Dict[str, List[Tuple[str, str, str, float, float]]]:
    """按 ts_code 索引业绩预告：[(ann_date, end_date, type, p_change_min, p_change_max)]。"""
    if forecast_df is None or forecast_df.empty:
        return {}
    df = forecast_df.copy()
    df["ann_date"] = df["ann_date"].astype(str)
    df["end_date"] = df["end_date"].astype(str)
    df = df.dropna(subset=["ts_code", "ann_date"])
    df = df[df["ann_date"].str.len() == 8]
    df = df.sort_values(["ts_code", "ann_date", "end_date"])
    out: Dict[str, List[Tuple[str, str, str, float, float]]] = {}
    for r in df.itertuples(index=False):
        out.setdefault(str(r.ts_code), []).append((
            str(r.ann_date),
            str(r.end_date),
            str(getattr(r, "type", "") or ""),
            float(r.p_change_min) if pd.notna(getattr(r, "p_change_min", None)) else float("nan"),
            float(r.p_change_max) if pd.notna(getattr(r, "p_change_max", None)) else float("nan"),
        ))
    return out


def _latest_two_pit_quarters(
    pit_q: Dict[str, List[Tuple[str, str, float, float, float, float, float]]],
    ts_code: str,
    as_of_date: str,
) -> Tuple[Optional[Tuple[str, str, float, float, float, float, float]], Optional[Tuple[str, str, float, float, float, float, float]]]:
    """返回 ann_date <= as_of_date 的最新一期季度指标及上一年同期（或前一期）指标。"""
    recs = pit_q.get(ts_code)
    if not recs:
        return None, None
    vis = [rec for rec in recs if rec[0] <= as_of_date]
    if not vis:
        return None, None
    latest = vis[-1]
    # 优先找上一年同报告期（同月日 end_date[4:]，消除季节性）；若无则取前一期
    same_md_prev = [rec for rec in vis[:-1] if rec[1][4:] == latest[1][4:]]
    prev = same_md_prev[-1] if same_md_prev else (vis[-2] if len(vis) >= 2 else None)
    return latest, prev


def _yyyymmdd_to_ord(d: str) -> int:
    try:
        s = d[:8]
        return datetime(int(s[:4]), int(s[4:6]), int(s[6:8])).toordinal()
    except Exception:  # noqa: BLE001
        return -999999


def _days_between_yyyymmdd(d1: str, d2: str) -> int:
    o1 = _yyyymmdd_to_ord(d1)
    o2 = _yyyymmdd_to_ord(d2)
    if o1 < 0 or o2 < 0:
        return 999999
    return o2 - o1


def _build_csi300_ma120_lookup(csi300_df: Optional[pd.DataFrame]) -> Dict[str, bool]:
    """严格 PIT：返回 YYYYMMDD -> (当日收盘 >= 120日均线) 的映射。"""
    if csi300_df is None or csi300_df.empty:
        return {}
    df = csi300_df[["date", "close"]].copy()
    df["date"] = pd.to_datetime(df["date"])
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df.dropna().sort_values("date").reset_index(drop=True)
    df["ma120"] = df["close"].rolling(120, min_periods=60).mean()
    out: Dict[str, bool] = {}
    for r in df.itertuples(index=False):
        if pd.notna(r.ma120):
            out[r.date.strftime("%Y%m%d")] = bool(r.close >= r.ma120)
    return out


def compute_leave_top_k_symbols(trade_log: Sequence[Dict[str, Any]], k: int = 3) -> Tuple[str, ...]:
    """统计每只股票在历史交易流水中的已实现净盈亏贡献，返回贡献最高的前 K 只代码。"""
    buy_cost: Dict[str, float] = {}
    realized_pnl: Dict[str, float] = {}
    for t in trade_log:
        sym = str(t.get("symbol", ""))
        side = str(t.get("side", ""))
        val = float(t.get("shares", 0)) * float(t.get("price", 0.0))
        fee = float(t.get("comm", 0.0)) + float(t.get("stamp", 0.0))
        if side == "BUY":
            buy_cost[sym] = buy_cost.get(sym, 0.0) + val + fee
        elif side == "SELL":
            cost = buy_cost.pop(sym, 0.0)
            realized_pnl[sym] = realized_pnl.get(sym, 0.0) + (val - fee - cost)
    ranked = sorted(realized_pnl.items(), key=lambda x: x[1], reverse=True)
    return tuple(sym for sym, pnl in ranked[:k] if pnl > 0)


def build_r5_pit_cache(
    div_snapshot: Dict[str, Any],
    r5_supplement: Dict[str, Any],
    csi300_df: Optional[pd.DataFrame] = None,
) -> Dict[str, Any]:
    """预构建 R5 PIT 索引缓存，供多流派/压测连续回测复用（避免重复解析 36 万行季报表）。"""
    month_pairs: List[Dict[str, str]] = div_snapshot["month_pairs"]
    daily_map: Dict[str, pd.DataFrame] = div_snapshot["daily"]
    adj_map: Dict[str, pd.DataFrame] = div_snapshot["adj_factor"]
    stock_basic: pd.DataFrame = div_snapshot["stock_basic"]

    warmup_dates: List[str] = list(r5_supplement.get("warmup_2018_dates", []))
    warmup_daily: Dict[str, pd.DataFrame] = r5_supplement.get("warmup_2018_daily", {})
    warmup_adj: Dict[str, pd.DataFrame] = r5_supplement.get("warmup_2018_adj", {})

    def _build_adj_close_dict(dl: Optional[pd.DataFrame], af: Optional[pd.DataFrame]) -> Dict[str, float]:
        if dl is None or af is None or dl.empty or af.empty:
            return {}
        m = dl[["ts_code", "close"]].merge(af[["ts_code", "adj_factor"]], on="ts_code")
        return {
            str(r.ts_code): float(r.close) * float(r.adj_factor)
            for r in m.itertuples(index=False)
            if pd.notna(r.close) and pd.notna(r.adj_factor) and float(r.close) > 0 and float(r.adj_factor) > 0
        }

    all_sig_dates: List[str] = list(warmup_dates) + [mp["signal_date"] for mp in month_pairs]
    sig_adj_close: Dict[str, Dict[str, float]] = {}
    for wd in warmup_dates:
        sig_adj_close[wd] = _build_adj_close_dict(warmup_daily.get(wd), warmup_adj.get(wd))

    exec_open_map: Dict[str, Dict[str, Tuple[float, float, float]]] = {}
    for mp in month_pairs:
        sd = mp["signal_date"]
        ed = mp["exec_date"]
        if sd not in sig_adj_close:
            sig_adj_close[sd] = _build_adj_close_dict(daily_map.get(sd), adj_map.get(sd))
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

    list_date_map = dict(zip(stock_basic["ts_code"].astype(str), stock_basic["list_date"].fillna("99999999").astype(str)))
    list_ord_map = {k: _yyyymmdd_to_ord(v) for k, v in list_date_map.items()}
    return {
        "name_map": dict(zip(stock_basic["ts_code"].astype(str), stock_basic["name"].astype(str))),
        "list_date_map": list_date_map,
        "list_ord_map": list_ord_map,
        "ind_map": (
            dict(zip(stock_basic["ts_code"].astype(str), stock_basic["industry"].fillna("未知").astype(str)))
            if "industry" in stock_basic.columns
            else {}
        ),
        "st_lookup": _build_st_lookup(div_snapshot.get("namechange", pd.DataFrame())),
        "pit_annual": _prepare_pit_financials(div_snapshot["income_annual"], div_snapshot["cashflow_annual"]),
        "pit_q": _prepare_pit_quarterly_indicators(r5_supplement.get("fina_indicator_quarterly", pd.DataFrame())),
        "pit_fc": _prepare_pit_forecasts(r5_supplement.get("forecast_all", pd.DataFrame())),
        "csi300_ok_map": _build_csi300_ma120_lookup(csi300_df),
        "all_sig_dates": all_sig_dates,
        "sig_adj_close": sig_adj_close,
        "exec_open_map": exec_open_map,
    }


def run_aggressive_stock_backtest(
    div_snapshot: Dict[str, Any],
    r5_supplement: Dict[str, Any],
    cfg: AggressiveStockConfig,
    *,
    csi300_df: Optional[pd.DataFrame] = None,
    start_ym: str = "201901",
    end_ym: Optional[str] = None,
    pit_cache: Optional[Dict[str, Any]] = None,
) -> HighDivResult:
    """运行 R5 四大主板激进个股流派 PIT 月频回测。"""
    month_pairs: List[Dict[str, str]] = div_snapshot["month_pairs"]
    daily_basic_map: Dict[str, pd.DataFrame] = div_snapshot["daily_basic"]
    daily_map: Dict[str, pd.DataFrame] = div_snapshot["daily"]
    adj_map: Dict[str, pd.DataFrame] = div_snapshot["adj_factor"]

    cache = pit_cache if pit_cache is not None else build_r5_pit_cache(div_snapshot, r5_supplement, csi300_df)
    name_map = cache["name_map"]
    list_ord_map = cache["list_ord_map"]
    ind_map = cache["ind_map"]
    st_lookup = cache["st_lookup"]
    pit_annual = cache["pit_annual"]
    pit_q = cache["pit_q"]
    pit_fc = cache["pit_fc"]
    csi300_ok_map = cache["csi300_ok_map"] if cfg.csi300_ma120_gate else {}
    all_sig_dates = cache["all_sig_dates"]
    sig_adj_close = cache["sig_adj_close"]
    exec_open_map = cache["exec_open_map"]

    sig_date_pos = {d: i for i, d in enumerate(all_sig_dates)}
    excl_set = set(cfg.exclude_symbols) if cfg.exclude_symbols else set()
    open_gap_cap = min(cfg.max_open_gap_pct, 7.0) if cfg.paradigm == "R5_B" else cfg.max_open_gap_pct

    cash = float(cfg.initial_capital)
    holds: Dict[str, Dict[str, float]] = {}
    slip = cfg.slippage_bps / 10000.0
    total_comm = 0.0
    total_stamp = 0.0
    total_div_tax = 0.0
    total_trades = 0
    months_in_cash = 0
    trade_log: List[Dict[str, Any]] = []
    eq_points: List[Tuple[pd.Timestamp, float]] = []

    for idx, mp in enumerate(month_pairs):
        ym = mp["ym"]
        if ym < start_ym:
            continue
        if end_ym and ym > end_ym:
            break
        sd = mp["signal_date"]
        ed = mp["exec_date"]
        open_book = exec_open_map.get(ed, {})

        # 1. 月初开盘估值
        nav_before = cash
        for sym, h in holds.items():
            if sym in open_book:
                opx, cur_adj, _ = open_book[sym]
                adj_ratio = cur_adj / h["entry_adj"] if h["entry_adj"] > 0 else 1.0
                nav_before += h["shares"] * opx * adj_ratio
            else:
                nav_before += h["shares"] * h["last_px"]
        eq_points.append((pd.Timestamp(ed), nav_before))

        # 2. 确定本月目标持仓（含可选沪深 300 MA120 趋势保护闸）
        if cfg.csi300_ma120_gate and csi300_ok_map and not csi300_ok_map.get(sd, True):
            targets: List[str] = []
            months_in_cash += 1
        else:
            pos_now = sig_date_pos[sd]
            p_now_map = sig_adj_close.get(sd, {})
            p_1m_map = sig_adj_close.get(all_sig_dates[pos_now - 1], {}) if pos_now >= 1 else {}
            p_6m_map = sig_adj_close.get(all_sig_dates[pos_now - 6], {}) if pos_now >= 6 else {}
            trail_12_dates = all_sig_dates[max(0, pos_now - 11): pos_now + 1]

            db_df = daily_basic_map.get(sd, pd.DataFrame())
            dl_sig = daily_map.get(sd, pd.DataFrame())
            amt_map = (
                dict(zip(dl_sig["ts_code"].astype(str), pd.to_numeric(dl_sig["amount"], errors="coerce").fillna(0.0)))
                if (dl_sig is not None and not dl_sig.empty and "amount" in dl_sig.columns)
                else {}
            )

            rows: List[Dict[str, Any]] = []
            sd_ord = _yyyymmdd_to_ord(sd)
            if db_df is not None and not db_df.empty:
                sub = db_df[db_df["ts_code"].map(is_main_board)]
                sub = sub[
                    (sub["close"].fillna(9999.0) > 0.0)
                    & (sub["close"].fillna(9999.0) <= cfg.max_stock_price)
                    & (sub["total_mv"].fillna(0.0) > 0.0)
                ]
                for r in sub.itertuples(index=False):
                    code = str(r.ts_code)
                    if excl_set and code in excl_set:
                        continue
                    if _is_st_on_date(code, sd, st_lookup, name_map.get(code, "")):
                        continue
                    ld_ord = list_ord_map.get(code, 9999999)
                    if ld_ord < 0 or (sd_ord - ld_ord) < cfg.min_listed_days:
                        continue
                    amt_q = amt_map.get(code, 0.0)
                    if not math.isfinite(amt_q) or amt_q < cfg.min_daily_amount_wan * 10.0:
                        continue

                    mv_yi = float(r.total_mv) / 1e4  # 万元 -> 亿元
                    pe = float(r.pe_ttm) if pd.notna(getattr(r, "pe_ttm", None)) else float("nan")
                    pb = float(r.pb) if pd.notna(getattr(r, "pb", None)) else float("nan")
                    p_now = p_now_map.get(code)
                    p_1m = p_1m_map.get(code)
                    if p_now is None or p_now <= 0:
                        continue

                    # 公共 PIT 现金流与最新季报
                    ann_fin = latest_pit_ni_ocf(pit_annual, code, sd)
                    q_latest, q_prev = _latest_two_pit_quarters(pit_q, code, sd)

                    if cfg.paradigm == "R5_A":
                        # 质量成长 + 52 周新高接近度 + 6M-1M 动量
                        if not (50.0 <= mv_yi <= 500.0):
                            continue
                        if not (math.isfinite(pe) and 0.0 < pe < 40.0):
                            continue
                        if ann_fin is None or q_latest is None:
                            continue
                        ni, ocf = ann_fin
                        if not (math.isfinite(ni) and math.isfinite(ocf) and ni > 0 and ocf > 0):
                            continue
                        np_yoy = q_latest[3]
                        if not (math.isfinite(np_yoy) and np_yoy > 15.0):
                            continue
                        p_6m = p_6m_map.get(code)
                        if p_1m is None or p_6m is None or p_6m <= 0:
                            continue
                        mom_6m_skip_1m = p_1m / p_6m - 1.0
                        if mom_6m_skip_1m <= 0.0:
                            continue
                        trail_vals = [sig_adj_close[d].get(code) for d in trail_12_dates]
                        trail_vals = [v for v in trail_vals if v is not None and v > 0]
                        if len(trail_vals) < 6:
                            continue
                        near_52w = p_now / max(trail_vals)
                        rows.append({
                            "ts_code": code,
                            "f1": near_52w,
                            "f2": mom_6m_skip_1m,
                        })

                    elif cfg.paradigm == "R5_B":
                        # 业绩超预期 / 盈利断层 PEAD（严格近 45 天新发预告或季报）
                        if not (30.0 <= mv_yi <= 800.0):
                            continue
                        if not (math.isfinite(pe) and 0.0 < pe < 50.0):
                            continue
                        if ann_fin is None:
                            continue
                        _ni, ocf = ann_fin
                        if not (math.isfinite(ocf) and ocf > 0):
                            continue
                        if p_1m is None or p_1m <= 0:
                            continue
                        mom_1m = p_now / p_1m - 1.0
                        if mom_1m <= 0.0:
                            continue

                        surprise_growth = float("nan")
                        # 渠道 1：近 45 日新发正面业绩预告
                        fcs = pit_fc.get(code) or []
                        for f_ann, _f_end, f_type, p_min, _p_max in reversed(fcs):
                            if f_ann <= sd:
                                gap_days = _days_between_yyyymmdd(f_ann, sd)
                                if gap_days <= 45 and f_type in ("预增", "略增", "扭亏", "续盈"):
                                    if math.isfinite(p_min) and p_min >= 30.0:
                                        surprise_growth = min(p_min, 500.0)
                                        break
                                if gap_days > 45:
                                    break
                        # 渠道 2：近 45 日新发季报单季净利高增且环比加速
                        if not math.isfinite(surprise_growth) and q_latest is not None:
                            q_ann = q_latest[0]
                            if _days_between_yyyymmdd(q_ann, sd) <= 45:
                                q_yoy, q_qoq = q_latest[4], q_latest[5]
                                if math.isfinite(q_yoy) and q_yoy >= 30.0 and math.isfinite(q_qoq) and q_qoq > 0.0:
                                    surprise_growth = min(q_yoy, 500.0)
                        if not math.isfinite(surprise_growth):
                            continue
                        rows.append({
                            "ts_code": code,
                            "f1": surprise_growth,
                            "f2": mom_1m,
                        })

                    elif cfg.paradigm == "R5_C":
                        # 困境反转 + GARP（低 PB + ROE 真实改善 + 低 PEG）
                        if mv_yi < 50.0:
                            continue
                        if not (math.isfinite(pb) and 0.0 < pb < 3.5):
                            continue
                        if not (math.isfinite(pe) and 0.0 < pe < 35.0):
                            continue
                        if ann_fin is None or q_latest is None or q_prev is None:
                            continue
                        _ni, ocf = ann_fin
                        if not (math.isfinite(ocf) and ocf > 0):
                            continue
                        roe_now = q_latest[2]
                        roe_prev = q_prev[2]
                        np_yoy = q_latest[3]
                        if not (math.isfinite(roe_now) and math.isfinite(roe_prev) and math.isfinite(np_yoy)):
                            continue
                        if roe_now <= 5.0 or roe_now <= roe_prev or np_yoy <= 10.0:
                            continue
                        peg = pe / np_yoy
                        if not (0.0 < peg < 1.2):
                            continue
                        rows.append({
                            "ts_code": code,
                            "f1": -pb,
                            "f2": roe_now - roe_prev,
                            "f3": -peg,
                        })

                    elif cfg.paradigm == "R5_D":
                        # 优质中小盘短期错杀反转（1M 超跌 + 强质量排雷 + 年线防崩塌底线）
                        if not (30.0 <= mv_yi <= 300.0):
                            continue
                        if not (math.isfinite(pe) and 0.0 < pe < 25.0):
                            continue
                        if ann_fin is None or q_latest is None:
                            continue
                        ni, ocf = ann_fin
                        if not (math.isfinite(ni) and math.isfinite(ocf) and ni > 0 and ocf >= ni):
                            continue
                        roe_now = q_latest[2]
                        if not (math.isfinite(roe_now) and roe_now > 8.0):
                            continue
                        if p_1m is None or p_1m <= 0:
                            continue
                        mom_1m = p_now / p_1m - 1.0
                        if mom_1m >= -0.03:
                            continue
                        trail_vals = [sig_adj_close[d].get(code) for d in trail_12_dates]
                        trail_vals = [v for v in trail_vals if v is not None and v > 0]
                        if len(trail_vals) < 6:
                            continue
                        ma_12m = float(np.mean(trail_vals))
                        if p_now < 0.85 * ma_12m:
                            continue
                        rows.append({
                            "ts_code": code,
                            "f1": -mom_1m,  # 跌越多得分越高
                            "f2": roe_now,
                        })
                    else:
                        raise ValueError(f"Unknown R5 paradigm: {cfg.paradigm}")

            if rows:
                cand = pd.DataFrame(rows)
                if cfg.paradigm == "R5_C":
                    cand["score"] = (
                        0.35 * cand["f1"].rank(pct=True)
                        + 0.35 * cand["f2"].rank(pct=True)
                        + 0.30 * cand["f3"].rank(pct=True)
                    )
                elif cfg.paradigm == "R5_D":
                    cand["score"] = 0.70 * cand["f1"].rank(pct=True) + 0.30 * cand["f2"].rank(pct=True)
                else:
                    cand["score"] = 0.50 * cand["f1"].rank(pct=True) + 0.50 * cand["f2"].rank(pct=True)
                cand = cand.sort_values("score", ascending=False)
                ranked_codes = cand["ts_code"].tolist()
            else:
                ranked_codes = []

            keep_cutoff = set(ranked_codes[: cfg.top_k + cfg.rebalance_buffer_rank])
            targets = []
            ind_cnt: Dict[str, int] = {}
            for s in list(holds.keys()):
                # PEAD(R5_B) 在非财报真空期允许既有超预期标的继续持有满 2 个月吃完漂移
                hold_m = idx - int(holds[s].get("entry_idx", idx))
                keep_pead_drift = (cfg.paradigm == "R5_B" and hold_m < 2 and len(ranked_codes) < cfg.top_k)
                if (s in keep_cutoff or keep_pead_drift) and len(targets) < cfg.top_k:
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
        sd_rate = stamp_duty_rate(ed)

        # 3. 卖出不在目标内的持仓（09:30 开盘一字跌停/停牌顺延）
        for sym in list(holds.keys()):
            if sym in target_set:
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
                continue
            opx, cur_adj, pct = open_book[sym]
            prev_ac = sig_adj_close.get(sd, {}).get(sym)
            open_pct = ((opx * cur_adj) / prev_ac - 1.0) * 100.0 if (prev_ac and prev_ac > 0) else pct
            if open_pct <= -9.8:
                continue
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

        # 4. 买入新目标（09:30 开盘一字涨停或 R5_B 跳空 >=7% 拒追）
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
                if open_pct >= open_gap_cap:
                    slots_left -= 1
                    continue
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

    # 期末估值
    last_d = div_snapshot.get("last_trade_date")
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
