# -*- coding: utf-8 -*-
"""v6.0 纯个股实验观察轨独立前向纸面验证台账（零干扰核心 60 日验证）

隔离边界（严格遵守 60 日核心代码冻结纪律）：
- 只读消费 `quant_research/output/experimental_stock_latest_signal.json`（不跨项目 import）；
- 独立落盘 `daily_stock_analysis/output/v6_experimental_ledger.json`，绝不读写 `v6_paper_ledger.json`，
  绝不参与 `evaluate_v6_forward_gate()` 核心晋级与 `-20%` 熔断判定；
- 与主引擎 100% 同等严苛摩擦：¥13,000、100 股整手、华泰最低 ¥5、卖出万五印花税、0.2% 往返滑点、
  主板涨跌停/停牌拦截、自然日差别化红利税、盘后 `--mark-only` + `data_as_of >= trade_date` 反前视护栏、
  国内直连 `NO_PROXY` 与本地代理失效直连重试、断网保留既有持仓 `last_price` 防旧价倒灌；
- 核心增强：全自动结构化归因统计（硬止损 / ATR追踪止损 / 季度换仓 / 高开或涨停跳过 / 跌停锁死 / 单笔费税占比），
  支撑满 20–30 交易日后基于真实前向证据的迭代复盘。
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _PROJECT_ROOT.parent
DEFAULT_LEDGER = _PROJECT_ROOT / "output" / "v6_experimental_ledger.json"
DEFAULT_SIGNAL = _REPO_ROOT / "quant_research" / "output" / "experimental_stock_latest_signal.json"

COMM_RATE = 0.0000845
COMM_MIN = 5.0
STAMP_DUTY = 0.0005
SLIPPAGE_FRAC = 0.001
LOT_SIZE = 100
_CN_NO_PROXY_HOSTS = ("api.waditu.com", ".waditu.com", "qt.gtimg.cn")

EXP_SLEEVE_DEFS = (
    ("V1-E_深度净现金_6M动量", "value_candidate", "主板净现金>=15% + 低PB<=1.5 + FCF>0 + 6M正动量（季频Top-2）"),
    ("V1-D_深度净现金_纯左侧", "value_ab_control", "主板净现金>=15% + 低PB<=1.5 + FCF>0 纯左侧A/B对照（季频Top-2）"),
    ("SW-B1_市场宽度极恐慌抄底", "panic_swing_candidate", "主板宽度<12%极恐慌左侧抄底安全池Top-2（宽度>=45%/回MA20/-10%/15日退出）"),
    ("T1-A_20日放量突破_ATR止损", "aggressive_control", "主板20日放量突破 + 沪深300 MA60闸 + -8%硬止损/2.5×ATR追踪（负期望激进对照）"),
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("v6_exp_tracker")


def _ensure_cn_api_no_proxy() -> None:
    raw = ",".join(filter(None, (os.environ.get("NO_PROXY", ""), os.environ.get("no_proxy", ""))))
    cur: List[str] = []
    seen: set[str] = set()
    for part in [*raw.split(","), *_CN_NO_PROXY_HOSTS]:
        p = part.strip()
        if p and p.lower() not in seen:
            cur.append(p)
            seen.add(p.lower())
    merged = ",".join(cur)
    os.environ["NO_PROXY"] = merged
    if os.name != "nt":
        os.environ["no_proxy"] = merged


def _to_tencent_code(sym: str) -> str:
    code, _, exch = sym.upper().partition(".")
    prefix = "sh" if exch == "SH" else "sz"
    return f"{prefix}{code}"


def _urlopen_with_direct_fallback(req: urllib.request.Request, timeout: float = 8.0) -> bytes:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except Exception:  # noqa: BLE001
        if not urllib.request.getproxies():
            raise
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as resp:
            return resp.read()


def fetch_quote_snapshots_tencent(
    symbols: Sequence[str], timeout: float = 8.0
) -> Dict[str, Dict[str, Any]]:
    uniq = sorted({s.upper() for s in symbols if s})
    if not uniq:
        return {}
    code_map = {_to_tencent_code(s): s for s in uniq}
    url = "https://qt.gtimg.cn/q=" + ",".join(code_map.keys())
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = _urlopen_with_direct_fallback(req, timeout=timeout).decode("gbk", errors="ignore")
    except Exception as exc:  # noqa: BLE001
        logger.warning("实验轨腾讯行情抓取失败: %r", exc)
        return {}

    out: Dict[str, Dict[str, Any]] = {}
    for line in raw.strip().splitlines():
        if "~" not in line:
            continue
        parts = line.split("~")
        if len(parts) < 10:
            continue
        raw_code = parts[2].strip()
        sym = next((s for s in uniq if s.startswith(raw_code + ".")), None)
        if not sym:
            continue
        try:
            px = float(parts[3])
        except (TypeError, ValueError):
            continue
        if not (math.isfinite(px) and px > 0):
            continue
        name = parts[1].strip()
        prev_close: Optional[float] = None
        try:
            pc = float(parts[4])
            if math.isfinite(pc) and pc > 0:
                prev_close = pc
        except (TypeError, ValueError):
            prev_close = None
        volume: Optional[float] = None
        try:
            vol = float(parts[6])
            if math.isfinite(vol) and vol >= 0:
                volume = vol
        except (TypeError, ValueError):
            volume = None
        pct_chg = ((px / prev_close - 1.0) * 100.0) if prev_close else None
        limit_pct = 4.8 if "ST" in name.upper() else 9.8
        out[sym] = {
            "price": px,
            "prev_close": prev_close,
            "volume": volume,
            "pct_chg": round(pct_chg, 2) if pct_chg is not None else None,
            "suspended": (volume == 0.0),
            "limit_up": bool(pct_chg is not None and pct_chg >= limit_pct),
            "limit_down": bool(pct_chg is not None and pct_chg <= -limit_pct),
        }
    return out


def _new_sleeve(role: str, desc: str, capital: float) -> Dict[str, Any]:
    cap = round(float(capital), 2)
    return {
        "role": role,
        "desc": desc,
        "cash": cap,
        "positions": {},
        "trades": [],
        "total_fees": 0.0,
        "last_rebalance_quarter": "",
        "equity_peak": cap,
        "attribution_counts": {},
    }


def init_experimental_ledger(initial_capital: float = 13000.0, start_date: Optional[str] = None) -> Dict[str, Any]:
    sd = start_date or date.today().isoformat()
    return {
        "schema_version": "v6_experimental_ledger_v1",
        "initial_capital": round(float(initial_capital), 2),
        "start_date": sd,
        "sleeves": {name: _new_sleeve(role, desc, initial_capital) for name, role, desc in EXP_SLEEVE_DEFS},
        "marks": [],
    }


def load_experimental_ledger(path: Path, initial_capital: float = 13000.0) -> Dict[str, Any]:
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        for name, role, desc in EXP_SLEEVE_DEFS:
            data.setdefault("sleeves", {}).setdefault(name, _new_sleeve(role, desc, data.get("initial_capital") or initial_capital))
        return data
    return init_experimental_ledger(initial_capital=initial_capital)


def save_experimental_ledger(path: Path, ledger: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _sleeve_nav(sleeve: Dict[str, Any], quotes: Dict[str, float]) -> float:
    total = float(sleeve["cash"])
    for sym, pos in (sleeve.get("positions") or {}).items():
        px = quotes.get(sym) or float(pos.get("last_price") or pos.get("avg_cost") or 0.0)
        total += int(pos.get("shares") or 0) * px
    return round(total, 2)


def _inc_attr(sleeve: Dict[str, Any], key: str) -> None:
    ac = sleeve.setdefault("attribution_counts", {})
    ac[key] = int(ac.get(key) or 0) + 1


def _sell_position(
    sleeve: Dict[str, Any],
    sym: str,
    px: float,
    trade_date: str,
    reason: str,
    meta: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    if (meta or {}).get("suspended") or (meta or {}).get("limit_down"):
        _inc_attr(sleeve, "limit_down_blocked")
        return None
    pos = sleeve["positions"].get(sym)
    if not pos or int(pos.get("shares") or 0) <= 0:
        return None
    # A 股 T+1 护栏：当日新买不可当日卖
    if str(pos.get("entry_date") or "") == trade_date:
        return None
    shares = int(pos["shares"])
    fill_px = px * (1.0 - SLIPPAGE_FRAC)
    notional = shares * fill_px
    comm = max(notional * COMM_RATE, COMM_MIN)
    stamp = notional * STAMP_DUTY
    fee = comm + stamp
    entry_cost = float(pos.get("entry_cost_yuan") or (shares * float(pos.get("avg_cost") or fill_px)))
    net_proceeds = notional - fee
    pnl_yuan = net_proceeds - entry_cost
    pnl_pct = (pnl_yuan / max(entry_cost, 1.0)) * 100.0
    sleeve["cash"] = round(float(sleeve["cash"]) + net_proceeds, 2)
    sleeve["total_fees"] = round(float(sleeve["total_fees"]) + fee, 2)
    hold_days = int(pos.get("hold_days") or 0)
    del sleeve["positions"][sym]
    _inc_attr(sleeve, reason)
    rec = {
        "date": trade_date,
        "side": "SELL",
        "symbol": sym,
        "shares": shares,
        "price": round(fill_px, 4),
        "fee": round(fee, 2),
        "fee_ratio_pct": round(fee / max(notional, 1.0) * 100.0, 3),
        "exit_reason": reason,
        "hold_days": hold_days,
        "pnl_pct": round(pnl_pct, 2),
        "pnl_yuan": round(pnl_yuan, 2),
    }
    sleeve["trades"].append(rec)
    return rec


def _buy_position(
    sleeve: Dict[str, Any],
    sym: str,
    px: float,
    budget: float,
    trade_date: str,
    entry_reason: str,
    *,
    industry: str = "",
    atr14_raw: float = 0.0,
    meta: Optional[Dict[str, Any]] = None,
    max_gap_pct: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    pct_chg = (meta or {}).get("pct_chg")
    if (meta or {}).get("suspended") or (meta or {}).get("limit_up"):
        _inc_attr(sleeve, "limit_up_or_gap_skipped")
        return None
    if max_gap_pct is not None and pct_chg is not None and float(pct_chg) > max_gap_pct:
        _inc_attr(sleeve, "limit_up_or_gap_skipped")
        return None
    fill_px = px * (1.0 + SLIPPAGE_FRAC)
    lots = int(max(min(budget, float(sleeve["cash"])) - COMM_MIN, 0.0) // (fill_px * LOT_SIZE))
    while lots > 0:
        sh = lots * LOT_SIZE
        notional = sh * fill_px
        comm = max(notional * COMM_RATE, COMM_MIN)
        if notional + comm <= float(sleeve["cash"]):
            break
        lots -= 1
    if lots <= 0:
        return None
    sh = lots * LOT_SIZE
    notional = sh * fill_px
    comm = max(notional * COMM_RATE, COMM_MIN)
    sleeve["cash"] = round(float(sleeve["cash"]) - notional - comm, 2)
    sleeve["total_fees"] = round(float(sleeve["total_fees"]) + comm, 2)
    sleeve["positions"][sym] = {
        "shares": sh,
        "avg_cost": round(fill_px, 4),
        "entry_cost_yuan": round(notional + comm, 2),
        "last_price": round(px, 4),
        "peak_price": round(max(fill_px, px), 4),
        "entry_date": trade_date,
        "hold_days": 0,
        "industry": industry,
        "entry_reason": entry_reason,
        "atr14_at_entry": round(float(atr14_raw), 4),
    }
    rec = {
        "date": trade_date,
        "side": "BUY",
        "symbol": sym,
        "shares": sh,
        "price": round(fill_px, 4),
        "fee": round(comm, 2),
        "fee_ratio_pct": round(comm / max(notional, 1.0) * 100.0, 3),
        "entry_reason": entry_reason,
    }
    sleeve["trades"].append(rec)
    return rec


def _apply_signal_fallback_quotes(
    quotes: Dict[str, float],
    ledger: Dict[str, Any],
    signal: Optional[Dict[str, Any]],
) -> Dict[str, float]:
    """仅对尚未持有（无既有 last_price）的新建仓标的兜底信号价，严禁断网用旧价倒灌已有持仓。"""
    protected: set[str] = set()
    for sl in (ledger.get("sleeves") or {}).values():
        for sym, pos in (sl.get("positions") or {}).items():
            try:
                if int(pos.get("shares") or 0) > 0 and float(pos.get("last_price") or 0.0) > 0:
                    protected.add(str(sym))
            except (TypeError, ValueError):
                continue

    def _put(sym: Any, raw_px: Any) -> None:
        s = str(sym or "").strip()
        if not s or s in quotes or s in protected or not raw_px:
            return
        try:
            v = float(raw_px)
        except (TypeError, ValueError):
            return
        if math.isfinite(v) and v > 0:
            quotes[s] = v

    if signal:
        for key in ("v1_e", "v1_d"):
            blk = signal.get(key) or {}
            for d in list(blk.get("selected_details") or []) + list(blk.get("top_candidates") or []):
                _put(d.get("symbol"), d.get("close"))
        t1 = signal.get("t1_a") or {}
        for c in t1.get("breakout_candidates") or []:
            _put(c.get("symbol"), c.get("close"))
        sw = signal.get("sw_b1") or {}
        for c in sw.get("panic_candidates") or []:
            _put(c.get("symbol"), c.get("close"))
    return quotes


def _calendar_hold_days(entry_date: str, trade_date: str, fallback: int) -> int:
    try:
        return max((date.fromisoformat(trade_date) - date.fromisoformat(entry_date)).days, 0)
    except Exception:  # noqa: BLE001
        return fallback


def _apply_cash_dividend(sleeve: Dict[str, Any], sym: str, div_per_share: float, trade_date: str) -> None:
    pos = sleeve["positions"].get(sym)
    if not pos or div_per_share <= 0:
        return
    sh = int(pos.get("shares") or 0)
    if sh <= 0:
        return
    gross = sh * div_per_share
    cal_days = _calendar_hold_days(str(pos.get("entry_date") or ""), trade_date, int(pos.get("hold_days") or 0))
    tax_rate = 0.20 if cal_days <= 30 else (0.10 if cal_days <= 365 else 0.0)
    tax = gross * tax_rate
    net = gross - tax
    sleeve["cash"] = round(float(sleeve["cash"]) + net, 2)
    sleeve["total_fees"] = round(float(sleeve["total_fees"]) + tax, 2)
    sleeve["trades"].append({
        "date": trade_date, "side": "DIV", "symbol": sym, "shares": sh,
        "price": round(div_per_share, 4), "fee": round(tax, 2), "net_cash": round(net, 2),
    })


def step_experimental_ledger(
    ledger: Dict[str, Any],
    signal: Optional[Dict[str, Any]],
    quotes: Dict[str, float],
    trade_date: str,
    *,
    dividends: Optional[Dict[str, float]] = None,
    quote_meta: Optional[Dict[str, Dict[str, Any]]] = None,
    mark_only: bool = False,
) -> Dict[str, Any]:
    """幂等推进实验观察轨一个交易日（含结构化离场归因与盘后/同日反前视双保险）。"""
    for name, role, desc in EXP_SLEEVE_DEFS:
        ledger.setdefault("sleeves", {}).setdefault(name, _new_sleeve(role, desc, ledger.get("initial_capital") or 13000.0))

    existing_dates = {m["date"] for m in ledger.get("marks") or []}
    already_marked = trade_date in existing_dates
    meta_map = quote_meta or {}

    # 1. 刷新既有持仓现价、最高价、持仓天数与除息分红
    for sl in ledger["sleeves"].values():
        for sym, pos in sl["positions"].items():
            if sym in quotes:
                px = round(float(quotes[sym]), 4)
                pos["last_price"] = px
                if px > float(pos.get("peak_price") or 0.0):
                    pos["peak_price"] = px
            if not already_marked and pos.get("entry_date") != trade_date:
                pos["hold_days"] = int(pos.get("hold_days") or 0) + 1
            if not already_marked and dividends and sym in dividends:
                _apply_cash_dividend(sl, sym, float(dividends[sym]), trade_date)

    sig_as_of = str((signal or {}).get("data_as_of") or "")[:10]
    same_bar_deferred = bool(sig_as_of and sig_as_of >= trade_date)
    actions: Dict[str, List[Dict[str, Any]]] = {}

    if not already_marked and not mark_only and signal is not None:
        if same_bar_deferred:
            logger.warning(
                "实验轨信号 data_as_of=%s >= trade_date=%s（盘后当日收盘已入库），跳过今日调仓以防同日收盘前视",
                sig_as_of, trade_date,
            )
        else:
            # A. 季频价值赛道：V1-E 与 V1-D
            for sl_name, sig_key in (
                ("V1-E_深度净现金_6M动量", "v1_e"),
                ("V1-D_深度净现金_纯左侧", "v1_d"),
            ):
                sl = ledger["sleeves"][sl_name]
                blk = signal.get(sig_key) or {}
                q_key = str(blk.get("rebalance_quarter") or "")
                targets = list(blk.get("selected") or [])
                detail_map = {str(d["symbol"]): d for d in (blk.get("selected_details") or []) if d.get("symbol")}
                if q_key and (not sl["positions"] or sl.get("last_rebalance_quarter") != q_key):
                    fills: List[Dict[str, Any]] = []
                    target_set = set(targets)
                    for sym in list(sl["positions"].keys()):
                        if sym not in target_set and sym in quotes:
                            rec = _sell_position(sl, sym, quotes[sym], trade_date, "quarterly_rebalance", meta=meta_map.get(sym))
                            if rec:
                                fills.append(rec)
                    to_buy = [s for s in targets if s not in sl["positions"] and s in quotes]
                    for j, sym in enumerate(to_buy):
                        budget = float(sl["cash"]) / max(len(to_buy) - j, 1)
                        ind = str((detail_map.get(sym) or {}).get("industry") or "")
                        rec = _buy_position(sl, sym, quotes[sym], budget, trade_date, sig_key, industry=ind, meta=meta_map.get(sym))
                        if rec:
                            fills.append(rec)
                    if (not targets) or (set(sl["positions"].keys()) == target_set) or bool(fills):
                        sl["last_rebalance_quarter"] = q_key
                    if fills:
                        actions[sl_name] = fills

            # B. 日频激进趋势对照：T1-A（先检查硬止损 / ATR2.5 追踪止损，再在大盘 MA60 开闸时新开仓）
            sl_t1 = ledger["sleeves"]["T1-A_20日放量突破_ATR止损"]
            t1_blk = signal.get("t1_a") or {}
            atr_ref = t1_blk.get("atr_ref") or {}
            t1_fills: List[Dict[str, Any]] = []

            for sym in list(sl_t1["positions"].keys()):
                pos = sl_t1["positions"][sym]
                if str(pos.get("entry_date") or "") == trade_date:
                    continue
                px = quotes.get(sym)
                if not px or px <= 0:
                    continue
                entry_px = float(pos.get("avg_cost") or px)
                peak_px = float(pos.get("peak_price") or entry_px)
                atr_val = float((atr_ref.get(sym) or {}).get("atr14_raw") or pos.get("atr14_at_entry") or 0.0)
                exit_reason: Optional[str] = None
                if px <= entry_px * (1.0 - 0.08):
                    exit_reason = "hard_stop"
                elif atr_val > 0 and px <= peak_px - 2.5 * atr_val:
                    exit_reason = "atr_trailing_stop"
                if exit_reason:
                    rec = _sell_position(sl_t1, sym, px, trade_date, exit_reason, meta=meta_map.get(sym))
                    if rec:
                        t1_fills.append(rec)

            if t1_blk.get("regime_open") and len(sl_t1["positions"]) < 2:
                held_inds = {str(p.get("industry") or "") for p in sl_t1["positions"].values() if p.get("industry")}
                cands = []
                for c in t1_blk.get("breakout_candidates") or []:
                    sym = str(c.get("symbol") or "")
                    if not sym or sym in sl_t1["positions"] or sym not in quotes:
                        continue
                    ind = str(c.get("industry") or "")
                    if ind and ind in held_inds:
                        continue
                    cands.append(c)
                    if ind:
                        held_inds.add(ind)
                    if len(cands) >= (2 - len(sl_t1["positions"])):
                        break
                for j, c in enumerate(cands):
                    sym = str(c["symbol"])
                    budget = float(sl_t1["cash"]) / max(len(cands) - j, 1)
                    rec = _buy_position(
                        sl_t1,
                        sym,
                        quotes[sym],
                        budget,
                        trade_date,
                        "breakout_20d",
                        industry=str(c.get("industry") or ""),
                        atr14_raw=float(c.get("atr14_raw") or 0.0),
                        meta=meta_map.get(sym),
                        max_gap_pct=5.0,
                    )
                    if rec:
                        t1_fills.append(rec)
            if t1_fills:
                actions["T1-A_20日放量突破_ATR止损"] = t1_fills

            # C. 主板市场宽度极恐慌波段狙击：SW-B1（平时空仓休眠，仅宽度 <12% 出手安全池，宽度>=45%/回MA20/-10%/15日退出）
            sl_sw = ledger["sleeves"]["SW-B1_市场宽度极恐慌抄底"]
            sw_blk = signal.get("sw_b1") or {}
            ma20_ref = sw_blk.get("ma20_ref") or {}
            sw_fills: List[Dict[str, Any]] = []

            for sym in list(sl_sw["positions"].keys()):
                pos = sl_sw["positions"][sym]
                if str(pos.get("entry_date") or "") == trade_date:
                    continue
                px = quotes.get(sym)
                if not px or px <= 0:
                    continue
                entry_px = float(pos.get("avg_cost") or px)
                hold_days = int(pos.get("hold_days") or 0)
                ma20_val = float((ma20_ref.get(sym) or {}).get("ma20_raw") or 0.0)
                exit_reason: Optional[str] = None
                if px <= entry_px * (1.0 - 0.10):
                    exit_reason = "hard_stop"
                elif sw_blk.get("breadth_recovered"):
                    exit_reason = "breadth_recovery"
                elif hold_days >= 2 and ma20_val > 0 and px >= ma20_val:
                    exit_reason = "ma20_rebound"
                elif hold_days >= 15:
                    exit_reason = "time_stop"
                if exit_reason:
                    rec = _sell_position(sl_sw, sym, px, trade_date, exit_reason, meta=meta_map.get(sym))
                    if rec:
                        sw_fills.append(rec)

            if sw_blk.get("panic_open") and len(sl_sw["positions"]) < 2:
                held_inds = {str(p.get("industry") or "") for p in sl_sw["positions"].values() if p.get("industry")}
                cands_sw = []
                for c in sw_blk.get("panic_candidates") or []:
                    sym = str(c.get("symbol") or "")
                    if not sym or sym in sl_sw["positions"] or sym not in quotes:
                        continue
                    ind = str(c.get("industry") or "")
                    if ind and ind in held_inds:
                        continue
                    cands_sw.append(c)
                    if ind:
                        held_inds.add(ind)
                    if len(cands_sw) >= (2 - len(sl_sw["positions"])):
                        break
                for j, c in enumerate(cands_sw):
                    sym = str(c["symbol"])
                    budget = float(sl_sw["cash"]) / max(len(cands_sw) - j, 1)
                    rec = _buy_position(
                        sl_sw,
                        sym,
                        quotes[sym],
                        budget,
                        trade_date,
                        "breadth_panic_left",
                        industry=str(c.get("industry") or ""),
                        meta=meta_map.get(sym),
                        max_gap_pct=4.0,
                    )
                    if rec:
                        sw_fills.append(rec)
            if sw_fills:
                actions["SW-B1_市场宽度极恐慌抄底"] = sw_fills

    nav_row: Dict[str, float] = {}
    for name, sl in ledger["sleeves"].items():
        nav = _sleeve_nav(sl, quotes)
        nav_row[name] = nav
        if nav > float(sl.get("equity_peak") or 0.0):
            sl["equity_peak"] = nav

    mark_entry: Dict[str, Any] = {"date": trade_date, "nav": nav_row}
    if mark_only:
        mark_entry["mark_only"] = True
    if same_bar_deferred:
        mark_entry["same_bar_deferred"] = True
    if already_marked:
        ledger["marks"] = [mark_entry if m["date"] == trade_date else m for m in ledger["marks"]]
    else:
        ledger["marks"].append(mark_entry)

    return {
        "trade_date": trade_date,
        "nav": nav_row,
        "actions": actions,
        "mark_only": bool(mark_only),
        "same_bar_deferred": bool(same_bar_deferred),
    }


def fetch_ex_dividends_tushare(symbols: Sequence[str], trade_date: str) -> Dict[str, float]:
    uniq = sorted({s.upper() for s in symbols if s})
    if not uniq:
        return {}
    tok = os.environ.get("TUSHARE_TOKEN", "").strip()
    if not tok:
        env_p = _PROJECT_ROOT / ".env"
        if env_p.exists():
            for line in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("TUSHARE_TOKEN="):
                    tok = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
    if not tok:
        return {}
    _ensure_cn_api_no_proxy()
    ymd = trade_date.replace("-", "")
    out: Dict[str, float] = {}
    try:
        import tushare as ts

        pro = ts.pro_api(tok)
        for sym in uniq:
            df = pro.dividend(ts_code=sym, fields="ts_code,ex_date,cash_div_tax,div_proc")
            if df is None or df.empty:
                continue
            hit = df[(df["ex_date"].astype(str) == ymd) & (df["div_proc"].astype(str) == "实施")]
            if not hit.empty:
                val = float(hit["cash_div_tax"].iloc[0] or 0.0)
                if math.isfinite(val) and val > 0:
                    out[sym] = val
    except Exception as exc:  # noqa: BLE001
        logger.warning("实验轨除息查询失败（忽略）: %r", exc)
    return out


def main(argv: list[str] | None = None) -> int:
    _ensure_cn_api_no_proxy()
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass

    ap = argparse.ArgumentParser(description="v6.0 纯个股实验观察轨独立前向台账更新")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    ap.add_argument("--signal", default=str(DEFAULT_SIGNAL))
    ap.add_argument("--capital", type=float, default=13000.0)
    ap.add_argument("--trade-date", default=date.today().isoformat())
    ap.add_argument("--mark-only", action="store_true", help="仅按当日行情估值记账，不执行调仓")
    args = ap.parse_args(argv)

    ledger_path = Path(args.ledger)
    ledger = load_experimental_ledger(ledger_path, initial_capital=args.capital)
    sig_p = Path(args.signal)
    signal = json.loads(sig_p.read_text(encoding="utf-8")) if sig_p.exists() else None

    syms_needed: set[str] = set()
    for sl in ledger["sleeves"].values():
        syms_needed.update(sl["positions"].keys())
    if signal:
        for k in ("v1_e", "v1_d"):
            syms_needed.update((signal.get(k) or {}).get("selected") or [])
        for c in (signal.get("t1_a") or {}).get("breakout_candidates") or []:
            if c.get("symbol"):
                syms_needed.add(str(c["symbol"]))
        for c in (signal.get("sw_b1") or {}).get("panic_candidates") or []:
            if c.get("symbol"):
                syms_needed.add(str(c["symbol"]))

    quote_snaps = fetch_quote_snapshots_tencent(sorted(syms_needed))
    quotes = {sym: float(s["price"]) for sym, s in quote_snaps.items()}
    _apply_signal_fallback_quotes(quotes, ledger, signal)

    held_all = sorted({sym for sl in ledger["sleeves"].values() for sym in (sl.get("positions") or {}).keys()})
    ex_divs = fetch_ex_dividends_tushare(held_all, args.trade_date) if held_all else {}
    res = step_experimental_ledger(
        ledger, signal, quotes, args.trade_date,
        dividends=ex_divs, quote_meta=quote_snaps, mark_only=args.mark_only,
    )
    save_experimental_ledger(ledger_path, ledger)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
