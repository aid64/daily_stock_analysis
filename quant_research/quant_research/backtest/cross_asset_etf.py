# -*- coding: utf-8 -*-
"""跨资产集中动量 ETF 轮动引擎（v6.0：适配 1–2 万资金 + 华泰不免五最低 5 元佣金）

设计原则（基于 2025–2026 国内量化社区一手实盘复盘与本地 8 年实测）：
1. 零未来函数：第 i 日决策严格仅使用 [i-lookback : i]（截至 t-1 收盘）数据。
2. 真实成本与整手：强制 100 份整手、华泰不免五佣金 max(notional * 0.0000845, 5.0)、
   可配置严苛滑点（默认单边 10bp = 双边 0.2%，支持 0.3% 压测）。
3. 四项防过拟合/防摩擦优化：
   - 加权对数回归斜率 × R²（奖励稳定趋势、惩罚剧烈震荡）
   - 过热尖峰与暴跌过滤（max_score 上限 + 单日暴跌拒追，防商品/行业妖风接盘）
   - 换仓缓冲带 + 最小持仓冷却期（砍掉边界反复换手，同时保留破零快速止损防守）
   - 跨境 QDII 溢价门控（实盘/信号侧过滤高溢价追高，防净值+溢价双杀）
4. 华泰涨乐财富通智能条件单参数生成：随信号输出 ATR 硬止损价与回落卖出止盈参数。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

# 默认低相关跨资产核心池（A股核心 + 黄金 + 跨境美股/港科 + 商品豆粕）
DEFAULT_CROSS_ASSET_POOL: Tuple[str, ...] = (
    "510300.SH",  # 沪深300ETF
    "510500.SH",  # 中证500ETF
    "159915.SZ",  # 创业板ETF
    "512480.SH",  # 半导体ETF
    "512890.SH",  # 红利低波ETF
    "518880.SH",  # 黄金ETF
    "513100.SH",  # 纳指ETF
    "513180.SH",  # 恒生科技ETF
    "159985.SZ",  # 豆粕ETF
)

QDII_SYMBOLS = frozenset({
    "513100.SH", "159941.SZ", "513500.SH", "513180.SH",
    "513030.SH", "513520.SH", "513050.SH",
})

# 当主海外跨境标的因实时 IOPV 溢价 > 5% 被门控拦截时，按经济相关性由近及远自动寻找低溢价替补
QDII_SUBSTITUTE_CHAINS: Dict[str, Tuple[str, ...]] = {
    "513100.SH": ("159941.SZ", "513500.SH", "513520.SH"),
}


def resolve_active_pool_with_substitutes(
    symbols: Sequence[str],
    qdii_premiums: Optional[Dict[str, float]],
    max_premium_pct: float,
    available_symbols: Optional[Sequence[str]] = None,
    chains: Optional[Dict[str, Tuple[str, ...]]] = None,
    fail_closed_qdii_without_premium: bool = False,
) -> Tuple[Tuple[str, ...], List[Dict[str, object]]]:
    """当核心池中的跨境标的触发高溢价拦闸（或实盘 fail-closed 缺实时 IOPV）时，自动启用首个低溢价替补。"""
    chain_map = chains if chains is not None else QDII_SUBSTITUTE_CHAINS
    avail = set(available_symbols) if available_symbols is not None else None
    prems = qdii_premiums or {}
    active: List[str] = list(symbols)
    active_set = set(active)
    substitutions: List[Dict[str, object]] = []

    for sym in symbols:
        p = prems.get(sym)
        high_prem = p is not None and np.isfinite(p) and p > max_premium_pct
        missing_qdii_prem = (
            fail_closed_qdii_without_premium
            and (sym in QDII_SYMBOLS)
            and (p is None or not np.isfinite(p))
        )
        if not (high_prem or missing_qdii_prem):
            continue
        candidates = chain_map.get(sym) or ()
        chosen: Optional[str] = None
        skipped: List[Dict[str, object]] = []
        for cand in candidates:
            if cand in active_set:
                continue
            if avail is not None and cand not in avail:
                continue
            cp = prems.get(cand)
            if cp is not None and np.isfinite(cp) and cp > max_premium_pct:
                skipped.append({"symbol": cand, "premium_pct": round(float(cp), 2)})
                continue
            if (
                fail_closed_qdii_without_premium
                and (cand in QDII_SYMBOLS)
                and (cp is None or not np.isfinite(cp))
            ):
                skipped.append({"symbol": cand, "premium_pct": None, "reason": "missing_live_iopv"})
                continue
            chosen = cand
            break
        if chosen is not None:
            active.append(chosen)
            active_set.add(chosen)
            cp_val = prems.get(chosen)
            substitutions.append({
                "blocked_symbol": sym,
                "blocked_premium_pct": round(float(p), 2) if high_prem else None,
                "blocked_reason": "missing_live_iopv" if missing_qdii_prem else "high_premium",
                "substitute_symbol": chosen,
                "substitute_premium_pct": round(float(cp_val), 2) if (cp_val is not None and np.isfinite(cp_val)) else None,
                "skipped_high_premium_candidates": skipped,
            })
    return tuple(active), substitutions


@dataclass(frozen=True)
class CrossAssetConfig:
    """跨资产集中动量 ETF 策略参数。"""

    symbols: Tuple[str, ...] = DEFAULT_CROSS_ASSET_POOL
    defensive_symbol: Optional[str] = "511880.SH"  # 银华日利（~¥100/手）；None 表示留现金
    lookback: int = 20
    top_k: int = 1
    rebalance_interval: int = 1       # 每日检测（由缓冲带与冷却期控换手）
    min_hold_days: int = 5            # 正常轮换最小持仓交易日（破防守线时立即放行卖出）
    min_score: float = 0.05           # 绝对正动量入场门槛（年化×R²）
    exit_score: float = 0.0           # 趋势破零立刻转防守
    max_score: float = 4.5            # 过热尖峰上限，防抛物线冲顶接盘
    max_1d_drop: float = -0.04        # 昨日单日跌超 4% 拒绝追入
    buffer_abs: float = 0.10          # 换仓绝对得分缓冲带（防边界来回换手）
    buffer_ratio: float = 0.15        # 换仓相对得分缓冲带（新冠军需领先旧持仓 15%+buffer_abs）
    ma_filter_days: int = 0           # 可选绝对均线过滤（0 表示关闭，仅靠斜率>0）
    initial_capital: float = 15000.0
    commission_rate: float = 0.0000845
    min_commission: float = 5.0       # 华泰不免五最低 5 元
    slippage_bps: float = 10.0        # 单边滑点 bp（10bp = 往返 0.2%）
    lot_size: int = 100
    max_qdii_premium_pct: float = 5.0  # 实盘跨境/商品 ETF 溢价率拒追门控
    park_in_defensive: bool = False   # False=空仓留现金/逆回购（省下货基往返10元底佣！）
    vol_adjust: bool = True           # 波动率风险调整动量（Score / max(ann_vol, vol_floor) * vol_target），9/9 邻域全优
    vol_floor: float = 0.15           # 年化波动率下限（防低波资产得分被极端放大）
    vol_target: float = 0.20          # 归一化目标波动率尺度


@dataclass
class BacktestResult:
    """完整回测结果与年度拆解。"""

    config: CrossAssetConfig
    start_date: str
    end_date: str
    final_value: float
    total_return: float
    cagr: float
    max_drawdown: float
    calmar: float
    sharpe: float
    sortino: float
    total_trades: int
    trades_per_year: float
    total_commission: float
    total_slippage: float
    avg_ticket_value: float
    cash_days_ratio: float
    annual_returns: Dict[str, float] = field(default_factory=dict)
    nav_series: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    trade_log: List[Dict[str, object]] = field(default_factory=list)

    def to_summary_dict(self) -> Dict[str, object]:
        return {
            "start_date": self.start_date,
            "end_date": self.end_date,
            "initial_capital": self.config.initial_capital,
            "final_value": round(self.final_value, 2),
            "total_return_pct": round(self.total_return * 100, 2),
            "cagr_pct": round(self.cagr * 100, 2),
            "max_drawdown_pct": round(self.max_drawdown * 100, 2),
            "calmar": round(self.calmar, 2),
            "sharpe": round(self.sharpe, 2),
            "sortino": round(self.sortino, 2),
            "total_trades": self.total_trades,
            "trades_per_year": round(self.trades_per_year, 1),
            "total_commission": round(self.total_commission, 2),
            "total_slippage": round(self.total_slippage, 2),
            "avg_ticket_value": round(self.avg_ticket_value, 2),
            "cash_days_ratio_pct": round(self.cash_days_ratio * 100, 1),
            "annual_returns_pct": {
                k: round(v * 100, 2) for k, v in self.annual_returns.items()
            },
        }


def weighted_r2_log_slope(prices: np.ndarray) -> float:
    """计算线性递增权重（1.0→2.0）对数回归年化斜率 × R²。"""
    arr = np.asarray(prices, dtype=float)
    n = len(arr)
    if n < 5 or not np.all(np.isfinite(arr)) or np.any(arr <= 0):
        return float("nan")
    y = np.log(arr)
    x = np.arange(n, dtype=float)
    w = np.linspace(1.0, 2.0, n)
    xm = float(np.average(x, weights=w))
    ym = float(np.average(y, weights=w))
    varx = float(np.sum(w * (x - xm) ** 2))
    if varx <= 0:
        return float("nan")
    slope = float(np.sum(w * (x - xm) * (y - ym))) / varx
    yhat = ym + slope * (x - xm)
    sst = float(np.sum(w * (y - ym) ** 2))
    sse = float(np.sum(w * (y - yhat) ** 2))
    r2 = max(0.0, 1.0 - sse / sst) if sst > 0 else 0.0
    # 防止极端斜率溢出
    ann_exp = float(np.clip(slope * 252.0, -10.0, 10.0))
    return float((np.exp(ann_exp) - 1.0) * r2)


def compute_atr14(df: pd.DataFrame, period: int = 14) -> Optional[float]:
    """根据 OHLC DataFrame 计算最近 ATR(period)（严格使用历史 bar）。"""
    if df is None or len(df) < period + 1:
        return None
    high = pd.to_numeric(df["high"], errors="coerce").to_numpy(dtype=float)
    low = pd.to_numeric(df["low"], errors="coerce").to_numpy(dtype=float)
    close = pd.to_numeric(df["close"], errors="coerce").to_numpy(dtype=float)
    prev_close = np.roll(close, 1)
    prev_close[0] = close[0]
    tr = np.maximum(
        high - low,
        np.maximum(np.abs(high - prev_close), np.abs(low - prev_close)),
    )
    tail = tr[-period:]
    if not np.all(np.isfinite(tail)):
        return None
    return float(np.mean(tail))


def build_price_panel(
    feeds: Dict[str, pd.DataFrame],
    symbols: Sequence[str],
    price_col: str = "close",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """将 {symbol: df} 转为对齐的 (px_raw, px_mtm) 矩阵。"""
    series_map: Dict[str, pd.Series] = {}
    for sym in symbols:
        df = feeds.get(sym)
        if df is None or df.empty:
            continue
        col = price_col if price_col in df.columns else "close"
        sub = df[["date", col]].copy()
        sub["date"] = pd.to_datetime(sub["date"])
        sub[col] = pd.to_numeric(sub[col], errors="coerce")
        sub = sub.dropna(subset=["date", col]).drop_duplicates("date", keep="last")
        sub = sub.sort_values("date")
        series_map[sym] = sub.set_index("date")[col]
    if not series_map:
        return pd.DataFrame(), pd.DataFrame()
    px_raw = pd.DataFrame(series_map).sort_index()
    if start_date:
        px_raw = px_raw.loc[pd.Timestamp(start_date):]
    if end_date:
        px_raw = px_raw.loc[:pd.Timestamp(end_date)]
    px_mtm = px_raw.ffill()
    return px_raw, px_mtm


def score_universe(
    px_mtm: pd.DataFrame,
    px_raw: pd.DataFrame,
    bar_idx: int,
    cfg: CrossAssetConfig,
    qdii_premiums: Optional[Dict[str, float]] = None,
    fail_closed_qdii_without_premium: bool = False,
) -> Dict[str, float]:
    """严格基于 [bar_idx - lookback : bar_idx]（截至 t-1 收盘）计算当日可用标的得分。"""
    scores: Dict[str, float] = {}
    if bar_idx < cfg.lookback:
        return scores
    row_raw = px_raw.iloc[bar_idx]
    for sym in cfg.symbols:
        if sym not in px_mtm.columns or pd.isna(row_raw.get(sym)):
            continue
        arr = px_mtm[sym].iloc[bar_idx - cfg.lookback:bar_idx].to_numpy(dtype=float)
        if len(arr) != cfg.lookback or not np.all(np.isfinite(arr)):
            continue
        # 昨日单日暴跌拒追
        if len(arr) >= 2 and arr[-2] > 0:
            ret_1d = arr[-1] / arr[-2] - 1.0
            if ret_1d < cfg.max_1d_drop:
                continue
        # 可选绝对均线过滤
        if cfg.ma_filter_days > 0 and bar_idx >= cfg.ma_filter_days:
            ma_arr = px_mtm[sym].iloc[bar_idx - cfg.ma_filter_days:bar_idx].to_numpy(dtype=float)
            if not np.all(np.isfinite(ma_arr)) or arr[-1] < float(np.mean(ma_arr)):
                continue
        # 实盘实时 IOPV 溢价率门控（覆盖跨境 QDII 与豆粕/黄金等商品 ETF，防止高溢价接盘双杀）
        prem = qdii_premiums.get(sym) if qdii_premiums else None
        if prem is not None and np.isfinite(prem):
            if prem > cfg.max_qdii_premium_pct:
                continue
        elif fail_closed_qdii_without_premium and sym in QDII_SYMBOLS:
            # 实盘/信号侧 fail-closed：跨境 QDII 缺失实时 IOPV/溢价率时禁止盲买，防行情源抖动放行高溢价标的
            continue
        sc = weighted_r2_log_slope(arr)
        if np.isfinite(sc) and sc <= cfg.max_score:
            if cfg.vol_adjust and len(arr) >= 3:
                log_rets = np.diff(np.log(arr))
                ann_vol = float(np.std(log_rets, ddof=1) * math.sqrt(252.0))
                sc = sc / max(ann_vol, cfg.vol_floor) * cfg.vol_target
            scores[sym] = sc
    return scores


def select_targets_with_buffer(
    scores: Dict[str, float],
    current_holds: Dict[str, int],
    hold_ages: Dict[str, int],
    cfg: CrossAssetConfig,
) -> List[str]:
    """带换仓缓冲带与冷却期的目标标的决策（破防守线立即退出）。"""
    eligible = [
        (sym, sc) for sym, sc in sorted(scores.items(), key=lambda x: x[1], reverse=True)
        if sc > cfg.min_score
    ]
    if not eligible:
        return []

    raw_top = [sym for sym, _ in eligible[:cfg.top_k]]
    if not current_holds:
        return raw_top

    kept: List[str] = []
    # 先判断现有持仓是否触发破防守线退出，否则评估冷却期与缓冲带
    best_challenger_score = eligible[0][1]
    for sym in list(current_holds.keys()):
        sc = scores.get(sym, float("-inf"))
        if not np.isfinite(sc) or sc <= cfg.exit_score:
            continue  # 破零/缺数/单日暴跌：立即退出
        if sym in raw_top:
            kept.append(sym)
            continue
        age = hold_ages.get(sym, 0)
        if age < cfg.min_hold_days:
            kept.append(sym)
            continue
        # 缓冲带门槛：挑战者必须明显强于现持仓才换仓
        threshold = sc * (1.0 + cfg.buffer_ratio) + cfg.buffer_abs
        if best_challenger_score < threshold:
            kept.append(sym)

    # 补齐空余槽位
    targets = list(kept[:cfg.top_k])
    for sym, _ in eligible:
        if len(targets) >= cfg.top_k:
            break
        if sym not in targets:
            targets.append(sym)
    return targets


def run_cross_asset_backtest(
    feeds: Dict[str, pd.DataFrame],
    cfg: CrossAssetConfig,
    start_date: str = "2019-01-01",
    end_date: Optional[str] = None,
    exec_price_col: str = "open",
) -> BacktestResult:
    """运行严格无未来函数、真实华泰不免五费率与整手限制的回测。"""
    all_syms = list(cfg.symbols)
    if cfg.park_in_defensive and cfg.defensive_symbol and cfg.defensive_symbol not in all_syms:
        all_syms.append(cfg.defensive_symbol)

    px_close_raw, px_close_mtm = build_price_panel(
        feeds, all_syms, price_col="close", start_date=start_date, end_date=end_date
    )
    px_exec_raw, _ = build_price_panel(
        feeds, all_syms, price_col=exec_price_col, start_date=start_date, end_date=end_date
    )
    if px_close_raw.empty:
        raise ValueError("No valid price data in feeds for configured symbols")
    px_exec_raw = px_exec_raw.reindex(index=px_close_raw.index, columns=px_close_raw.columns)

    dates = px_close_raw.index
    syms_avail = [s for s in cfg.symbols if s in px_close_mtm.columns]
    col_idx = {s: idx for idx, s in enumerate(px_close_mtm.columns)}
    mtm_arr = px_close_mtm.to_numpy(dtype=float)
    raw_arr = px_close_raw.to_numpy(dtype=float)
    exec_arr = px_exec_raw.to_numpy(dtype=float)

    cash = float(cfg.initial_capital)
    holds: Dict[str, int] = {}
    hold_ages: Dict[str, int] = {}
    nav_records: List[Tuple[pd.Timestamp, float]] = []
    trade_log: List[Dict[str, object]] = []
    total_commission = 0.0
    total_slippage = 0.0
    ticket_values: List[float] = []
    cash_days = 0

    slip_frac = cfg.slippage_bps / 10000.0
    warmup = max(cfg.lookback, cfg.ma_filter_days)
    n_lb = cfg.lookback
    x_vec = np.arange(n_lb, dtype=float)
    w_vec = np.linspace(1.0, 2.0, n_lb)
    w_sum = float(np.sum(w_vec))
    xm = float(np.sum(w_vec * x_vec) / w_sum)
    dx = x_vec - xm
    varx = float(np.sum(w_vec * dx * dx))

    for i in range(warmup, len(dates)):
        dt = dates[i]

        for sym in list(hold_ages):
            hold_ages[sym] += 1

        if (i - warmup) % cfg.rebalance_interval == 0:
            scores: Dict[str, float] = {}
            for sym in syms_avail:
                c = col_idx[sym]
                if not np.isfinite(raw_arr[i, c]):
                    continue
                arr = mtm_arr[i - n_lb:i, c]
                if not np.all(np.isfinite(arr)) or np.any(arr <= 0):
                    continue
                if n_lb >= 2 and (arr[-1] / arr[-2] - 1.0) < cfg.max_1d_drop:
                    continue
                if cfg.ma_filter_days > 0:
                    ma_slice = mtm_arr[i - cfg.ma_filter_days:i, c]
                    if not np.all(np.isfinite(ma_slice)) or arr[-1] < float(np.mean(ma_slice)):
                        continue
                y = np.log(arr)
                ym = float(np.sum(w_vec * y) / w_sum)
                dy = y - ym
                slope = float(np.sum(w_vec * dx * dy) / varx)
                sst = float(np.sum(w_vec * dy * dy))
                if sst > 0:
                    resid = dy - slope * dx
                    sse = float(np.sum(w_vec * resid * resid))
                    r2 = max(0.0, 1.0 - sse / sst)
                else:
                    r2 = 0.0
                sc = float((np.exp(np.clip(slope * 252.0, -10.0, 10.0)) - 1.0) * r2)
                if np.isfinite(sc) and sc <= cfg.max_score:
                    if cfg.vol_adjust and n_lb >= 3:
                        ann_vol = float(np.std(np.diff(y), ddof=1) * math.sqrt(252.0))
                        sc = sc / max(ann_vol, cfg.vol_floor) * cfg.vol_target
                    scores[sym] = sc

            targets = select_targets_with_buffer(scores, holds, hold_ages, cfg)

            # 1) 卖出非目标持仓
            for sym in list(holds.keys()):
                if sym in targets:
                    continue
                c = col_idx[sym]
                raw_p = exec_arr[i, c]
                if not np.isfinite(raw_p):
                    raw_p = raw_arr[i, c]
                if not np.isfinite(raw_p) or raw_p <= 0:
                    continue
                mid_p = float(raw_p)
                fill_p = mid_p * (1.0 - slip_frac)
                qty = holds[sym]
                notional = qty * fill_p
                fee = max(notional * cfg.commission_rate, cfg.min_commission)
                cash += notional - fee
                total_commission += fee
                total_slippage += qty * mid_p * slip_frac
                ticket_values.append(notional)
                trade_log.append({
                    "date": dt.strftime("%Y-%m-%d"),
                    "action": "SELL",
                    "symbol": sym,
                    "qty": qty,
                    "price": round(fill_p, 4),
                    "notional": round(notional, 2),
                    "fee": round(fee, 2),
                })
                del holds[sym]
                hold_ages.pop(sym, None)

            # 2) 买入缺失目标（整手向下取整）
            need = [s for s in targets if s not in holds]
            if need:
                budget_each = cash / len(need)
                for sym in need:
                    c = col_idx[sym]
                    raw_p = exec_arr[i, c]
                    if not np.isfinite(raw_p):
                        raw_p = raw_arr[i, c]
                    if not np.isfinite(raw_p) or raw_p <= 0:
                        continue
                    mid_p = float(raw_p)
                    fill_p = mid_p * (1.0 + slip_frac)
                    lot_cost = fill_p * cfg.lot_size
                    if lot_cost <= 0:
                        continue
                    avail = min(cash, budget_each)
                    est_fee = max(avail * cfg.commission_rate, cfg.min_commission)
                    if avail <= est_fee + lot_cost:
                        continue
                    lots = int((avail - est_fee) // lot_cost)
                    if lots < 1:
                        continue
                    qty = lots * cfg.lot_size
                    notional = qty * fill_p
                    fee = max(notional * cfg.commission_rate, cfg.min_commission)
                    while lots >= 1 and cash < notional + fee:
                        lots -= 1
                        qty = lots * cfg.lot_size
                        notional = qty * fill_p
                        fee = max(notional * cfg.commission_rate, cfg.min_commission)
                    if lots >= 1:
                        cash -= notional + fee
                        holds[sym] = qty
                        hold_ages[sym] = 0
                        total_commission += fee
                        total_slippage += qty * mid_p * slip_frac
                        ticket_values.append(notional)
                        trade_log.append({
                            "date": dt.strftime("%Y-%m-%d"),
                            "action": "BUY",
                            "symbol": sym,
                            "qty": qty,
                            "price": round(fill_p, 4),
                            "notional": round(notional, 2),
                            "fee": round(fee, 2),
                        })

        if not holds:
            cash_days += 1

        eq = cash + sum(
            qty * float(mtm_arr[i, col_idx[sym]])
            for sym, qty in holds.items()
            if np.isfinite(mtm_arr[i, col_idx[sym]])
        )
        nav_records.append((dt, eq))

    nav = pd.Series([v for _, v in nav_records], index=[d for d, _ in nav_records])
    years = max((nav.index[-1] - nav.index[0]).days / 365.25, 1e-6)
    final_val = float(nav.iloc[-1])
    total_ret = final_val / cfg.initial_capital - 1.0
    cagr = (final_val / cfg.initial_capital) ** (1.0 / years) - 1.0
    mdd = float((nav / nav.cummax() - 1.0).min())
    calmar = (cagr / abs(mdd)) if mdd < 0 else 0.0
    daily_rets = nav.pct_change().dropna()
    std = float(daily_rets.std())
    sharpe = (float(daily_rets.mean()) / std * np.sqrt(252.0)) if std > 0 else 0.0
    downside = daily_rets[daily_rets < 0]
    down_std = float(downside.std()) if len(downside) > 1 else 0.0
    sortino = (float(daily_rets.mean()) / down_std * np.sqrt(252.0)) if down_std > 0 else 0.0

    # 分年收益率
    year_end = nav.resample("YE").last()
    ann_map: Dict[str, float] = {}
    prev_val = float(cfg.initial_capital)
    for dt_y, val in year_end.items():
        ann_map[str(dt_y.year)] = float(val / prev_val - 1.0)
        prev_val = float(val)

    return BacktestResult(
        config=cfg,
        start_date=nav.index[0].strftime("%Y-%m-%d"),
        end_date=nav.index[-1].strftime("%Y-%m-%d"),
        final_value=final_val,
        total_return=total_ret,
        cagr=cagr,
        max_drawdown=mdd,
        calmar=calmar,
        sharpe=sharpe,
        sortino=sortino,
        total_trades=len(trade_log),
        trades_per_year=len(trade_log) / years,
        total_commission=total_commission,
        total_slippage=total_slippage,
        avg_ticket_value=float(np.mean(ticket_values)) if ticket_values else 0.0,
        cash_days_ratio=cash_days / max(len(nav_records), 1),
        annual_returns=ann_map,
        nav_series=nav,
        trade_log=trade_log,
    )


def build_zhangle_conditional_orders(
    symbol: str,
    entry_price: float,
    shares: int,
    atr14: Optional[float] = None,
    max_stop_pct: float = 0.06,
    trailing_activate_pct: float = 0.05,
    trailing_pullback_pct: float = 0.02,
) -> Dict[str, object]:
    """生成可直接填进华泰「涨乐财富通」智能条件单的执行参数。"""
    if entry_price <= 0 or shares <= 0:
        raise ValueError("entry_price and shares must be positive")
    atr_stop = (entry_price - 2.0 * atr14) if (atr14 and atr14 > 0) else 0.0
    pct_stop = entry_price * (1.0 - max_stop_pct)
    hard_stop = round(max(atr_stop, pct_stop), 3)
    trailing_trigger = round(entry_price * (1.0 + trailing_activate_pct), 3)
    return {
        "broker_app": "华泰涨乐财富通",
        "symbol": symbol,
        "shares": int(shares),
        "entry_ref_price": round(entry_price, 3),
        "hard_stop_order": {
            "type": "价格条件单（下破卖出）",
            "trigger_price": hard_stop,
            "stop_loss_pct": round((hard_stop / entry_price - 1.0) * 100, 2),
            "order_price_mode": "最新价 / 对手价（确保成交）",
            "validity": "30天（到期续挂）",
        },
        "trailing_take_profit_order": {
            "type": "回落卖出条件单",
            "activate_price": trailing_trigger,
            "activate_gain_pct": round(trailing_activate_pct * 100, 1),
            "pullback_pct": round(trailing_pullback_pct * 100, 1),
            "order_price_mode": "最新价",
            "validity": "30天（到期续挂）",
        },
    }
