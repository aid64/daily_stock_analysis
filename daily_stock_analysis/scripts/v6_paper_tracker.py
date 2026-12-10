# -*- coding: utf-8 -*-
"""v6.0 前向纸面验证台账（零真钱、真实摩擦、同口径样本外赛跑）

定位：
面向“暂不实仓、优先验证并横向比较不同方向”的阶段，每日 14:25 使用真实腾讯盘中/收盘价、
真实 IOPV 溢价拦闸、涨跌停/停牌撮合拦截、华泰不免五最低 ¥5 佣金、A 股卖出万五印花税、
Tushare 股票/ETF 除息现金分红与 100 股整手，平行跟踪 8 条 ¥13,000 真实虚拟验证赛道（叠加
`v6_lab_service.py` 合成的 `D_50_50_双引擎(合成)` 共 9 条，覆盖 R0 基准 → R5 激进个股）：
1. `R1_保守固收+_债红金`  ：50% 城投债 511220 + 25% 红利低波 + 25% 黄金（偏离 >8% 且 ≥¥1,000 再平衡）
2. `E_真13k双仓_B1+C低价` ：真实 ¥13k 单账户整手分仓（¥6.5k B1 + ¥6.5k C9M Top-2 ≤28元，各自独立复利）
3. `B1_跨资产ETF_VolAdj`  ：跨资产 9 池波动率风险调整动量 Top-1（读 `cross_asset_v6_latest_signal.json`）
4. `C_主板真高股息9M_Top2`：A 股主板真高股息+流动性≥5000万+9M 正动量 Top-2（读 `satellite_b_v6_latest_signal.json`，月度换仓）
5. `R4_激进进攻ETF(对照)` ：6 只纯进攻高波 ETF 不降波 + MA20 现金闸（读 `r4_aggressive_signal`，观察对照线）
6. `R5_激进高息单吊_Top1` ：主板真高股息 9M 动量单票全仓 Top-1（复用 `satellite_b` 首位，月频）
7. `BENCH_红利低波512890` ：被动买入持有 512890.SH（强标杆）
8. `BENCH_沪深300_510300` ：被动买入持有 510300.SH（A 股 Beta 基线）

硬边界：严格只读 `quant_research/output/*.json` 文件契约，禁止跨项目 Python import。
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import shutil
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _PROJECT_ROOT.parent
DEFAULT_LEDGER = _PROJECT_ROOT / "output" / "v6_paper_ledger.json"
DEFAULT_B1_SIGNAL = _REPO_ROOT / "quant_research" / "output" / "cross_asset_v6_latest_signal.json"
DEFAULT_C_SIGNAL = _REPO_ROOT / "quant_research" / "output" / "satellite_b_v6_latest_signal.json"

COMM_RATE = 0.0000845
COMM_MIN = 5.0
STAMP_SELL_STOCK = 0.0005
SLIPPAGE_FRAC = 0.001  # 单边 10bp（往返 0.2% 保守模拟滑点）
LOT_SIZE = 100

SLEEVE_DEFS = (
    ("R1_保守固收+_债红金", "all_weather", "R1 保守防御：50%城投债511220 + 25%红利低波 + 25%黄金（偏离>8%且≥¥1,000再平衡）"),
    ("E_真13k双仓_B1+C低价", "hybrid", "R2 稳健双仓：真实¥13k单账户整手分仓（¥6.5k B1 + ¥6.5k C9M Top2 ≤28元，各自独立复利）"),
    ("B1_跨资产ETF_VolAdj", "etf", "R3 经典进取：跨资产9池波动率调整动量 Top-1（每日信号+缓冲带+IOPV拦闸）"),
    ("C_主板真高股息9M_Top2", "stock", "R3 经典进取：主板真高股息(OCF>=NI&派息<=1)+成交额≥5000万+9M正动量 Top-2（月频）"),
    ("R4_激进进攻ETF(对照)", "etf", "R4 激进对照：6只纯进攻高波ETF 不降波+MA20（高弹性回撤观察线，不参与晋级）"),
    ("R5_激进高息单吊_Top1", "stock", "R5 激进个股：主板真高股息9M动量 单票全仓 Top-1（月频，唯一通过预注册门禁R5）"),
    ("BENCH_红利低波512890", "etf", "R0 基准：被动买入持有 512890.SH（主动策略必赢标杆）"),
    ("BENCH_沪深300_510300", "etf", "R0 基准：被动买入持有 510300.SH（A 股宽基基准）"),
)

R1_ALL_WEATHER_WEIGHTS: Dict[str, float] = {
    "511220.SH": 0.50,
    "512890.SH": 0.25,
    "518880.SH": 0.25,
}
R1_DRIFT_THRESHOLD = 0.08
R1_MIN_TRADE_YUAN = 1000.0

logger = logging.getLogger("v6_paper_tracker")


def _to_tencent_code(sym: str) -> str:
    code, _, exch = str(sym or "").upper().partition(".")
    if exch == "SH" or (not exch and code.startswith(("5", "6"))):
        return f"sh{code}"
    return f"sz{code}"


_TWENTY_PCT_ETF_CODES = frozenset({"159915", "159949", "159952", "159977"})


def _limit_threshold_pct(symbol: str, name: str = "") -> float:
    """按标的类型返回涨跌停拦截阈值：ST 5%(4.8)，科创/创业板 ETF 20%(19.8)，主板与常规 ETF 10%(9.8)。"""
    u_name = str(name or "").upper()
    if "ST" in u_name:
        return 4.8
    code = str(symbol or "").upper().split(".", 1)[0]
    if code.startswith("588") or code in _TWENTY_PCT_ETF_CODES or ("科创" in name) or ("创业" in name):
        return 19.8
    return 9.8


_CN_NO_PROXY_HOSTS = ("api.waditu.com", ".waditu.com", "qt.gtimg.cn")


def _ensure_cn_api_no_proxy() -> None:
    """为国内直连行情/Tushare 域名补充 NO_PROXY，防止本地系统代理停服（WinError 10061）阻断国内接口。"""
    raw = ",".join(filter(None, (os.environ.get("NO_PROXY", ""), os.environ.get("no_proxy", ""))))
    cur: list[str] = []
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


def _urlopen_with_direct_fallback(req: urllib.request.Request, timeout: float = 8.0) -> bytes:
    """优先走默认 urlopen；若本机配置了代理且连接失败（如本地代理端口停服），自动直连重试一次。"""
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
    """批量拉取腾讯实时/收盘快照（含现价、昨收、成交量与涨跌停/停牌标记，fail-open 返回可用字典）。"""
    uniq = sorted({s.upper() for s in symbols if s})
    if not uniq:
        return {}
    code_map = {_to_tencent_code(s): s for s in uniq}
    url = "https://qt.gtimg.cn/q=" + ",".join(code_map.keys())
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = _urlopen_with_direct_fallback(req, timeout=timeout).decode("gbk", errors="ignore")
    except Exception as exc:  # noqa: BLE001
        logger.warning("腾讯行情抓取失败: %r", exc)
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
        limit_pct = _limit_threshold_pct(sym, name)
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


def fetch_quotes_tencent(symbols: Sequence[str], timeout: float = 8.0) -> Dict[str, float]:
    """批量拉取腾讯实时/收盘现价（股票与 ETF 通用，fail-open 返回可用价格字典）。"""
    return {
        sym: float(snap["price"])
        for sym, snap in fetch_quote_snapshots_tencent(symbols, timeout=timeout).items()
    }


def _new_sleeve_state(asset_type: str, desc: str, initial_capital: float) -> Dict[str, Any]:
    cap = round(float(initial_capital), 2)
    base: Dict[str, Any] = {
        "asset_type": asset_type,
        "desc": desc,
        "cash": cap,
        "positions": {},  # sym -> {"shares": int, "avg_cost": float, "entry_date": str, "hold_days": int}
        "trades": [],
        "total_fees": 0.0,
        "last_rebalance_ym": "",
        "equity_peak": cap,
    }
    if asset_type == "hybrid":
        half = round(cap / 2.0, 2)
        base["sub_b1"] = _new_sleeve_state("etf", "真13k子仓-B1", half)
        base["sub_c"] = _new_sleeve_state("stock", "真13k子仓-C低价", round(cap - half, 2))
    return base


def _sync_hybrid_sleeve(sleeve: Dict[str, Any]) -> None:
    """把混合分仓的两个独立子账本汇总至顶层标准字段，兼容既有成绩单与 Web/API 消费端。"""
    sb = sleeve["sub_b1"]
    sc = sleeve["sub_c"]
    sleeve["cash"] = round(float(sb["cash"]) + float(sc["cash"]), 2)
    sleeve["total_fees"] = round(float(sb["total_fees"]) + float(sc["total_fees"]), 2)
    sleeve["positions"] = {**(sb.get("positions") or {}), **(sc.get("positions") or {})}
    sleeve["trades"] = list(sb.get("trades") or []) + list(sc.get("trades") or [])
    sleeve["last_rebalance_ym"] = str(sc.get("last_rebalance_ym") or "")


def select_low_price_c_targets(
    c_signal: Optional[Dict[str, Any]],
    *,
    max_price: float = 28.0,
    top_k: int = 2,
) -> List[str]:
    """从 Satellite B 月度信号候选中按单股价<=max_price 且单行业<=1 选出适配 ¥6,500 子仓的 Top-K。"""
    if not c_signal:
        return []
    pool = c_signal.get("top_candidates") or c_signal.get("selected_details") or []
    if not pool:
        return list(c_signal.get("selected") or [])[:top_k]
    chosen: List[str] = []
    seen_ind: set[str] = set()
    for row in pool:
        if len(chosen) >= top_k:
            break
        sym = str(row.get("symbol") or "").strip()
        if not sym or sym in chosen:
            continue
        try:
            px = float(row.get("close") or 0.0)
        except (TypeError, ValueError):
            px = 0.0
        if px <= 0 or px > max_price:
            continue
        ind = str(row.get("industry") or "").strip()
        if ind and ind in seen_ind:
            continue
        chosen.append(sym)
        if ind:
            seen_ind.add(ind)
    return chosen


def init_ledger(initial_capital: float = 13000.0, start_date: Optional[str] = None) -> Dict[str, Any]:
    sd = start_date or date.today().isoformat()
    sleeves: Dict[str, Any] = {}
    for name, asset_type, desc in SLEEVE_DEFS:
        sleeves[name] = _new_sleeve_state(asset_type, desc, initial_capital)
    return {
        "schema_version": "v6_paper_ledger_v1",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "start_date": sd,
        "initial_capital": round(float(initial_capital), 2),
        "sleeves": sleeves,
        "marks": [],  # [{"date": "YYYY-MM-DD", "nav": {sleeve: float}, "blocked_premium": [...]}]
    }


def _ensure_all_sleeves(ledger: Dict[str, Any]) -> Dict[str, Any]:
    """向后兼容：加载旧 4 赛道台账时自动补齐新增赛道（如 E_真13k双仓_B1+C低价）。"""
    cap = float(ledger.get("initial_capital") or 13000.0)
    sleeves = ledger.setdefault("sleeves", {})
    for name, asset_type, desc in SLEEVE_DEFS:
        if name not in sleeves:
            sleeves[name] = _new_sleeve_state(asset_type, desc, cap)
    return ledger


def load_ledger(path: Path, initial_capital: float = 13000.0) -> Dict[str, Any]:
    if path.exists():
        try:
            return _ensure_all_sleeves(json.loads(path.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            bak = path.with_suffix(".json.bak")
            if bak.exists():
                return _ensure_all_sleeves(json.loads(bak.read_text(encoding="utf-8")))
            raise
    return init_ledger(initial_capital=initial_capital)


def save_ledger(path: Path, ledger: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_suffix(".json.bak"))
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _dividend_tax_rate_by_days(hold_days: int) -> float:
    """A 股个人现金分红差别化个税：≤30 天 20%、31–365 天 10%、>365 天 0%。"""
    if hold_days <= 30:
        return 0.20
    if hold_days <= 365:
        return 0.10
    return 0.0


def _calendar_hold_days(pos: Dict[str, Any], trade_date: str) -> int:
    """按 A 股红利税法规计算自然日持股天数（缺 entry_date 时回退 hold_days）。"""
    ed = str(pos.get("entry_date") or "").strip()
    if ed and trade_date:
        try:
            return max(0, (date.fromisoformat(trade_date) - date.fromisoformat(ed)).days)
        except ValueError:
            pass
    return int(pos.get("hold_days") or 0)


def apply_cash_dividend(
    sleeve: Dict[str, Any],
    symbol: str,
    cash_per_share: float,
    trade_date: str,
    is_stock: bool = True,
) -> Optional[Dict[str, Any]]:
    """按持仓股数与自然日持股天数登记税后现金分红入账（用于除权除息日真实总收益核算）。"""
    pos = (sleeve.get("positions") or {}).get(symbol)
    if not pos or not math.isfinite(cash_per_share) or cash_per_share <= 0:
        return None
    shares = int(pos.get("shares") or 0)
    if shares <= 0:
        return None
    gross = shares * float(cash_per_share)
    cal_days = _calendar_hold_days(pos, trade_date)
    tax_r = _dividend_tax_rate_by_days(cal_days) if is_stock else 0.0
    tax = gross * tax_r
    net = gross - tax
    sleeve["cash"] = round(float(sleeve["cash"]) + net, 2)
    sleeve["total_fees"] = round(float(sleeve["total_fees"]) + tax, 2)
    rec = {
        "date": trade_date,
        "side": "DIVIDEND",
        "symbol": symbol,
        "shares": shares,
        "price": round(float(cash_per_share), 4),
        "fee": round(tax, 2),
        "net_cash": round(net, 2),
    }
    sleeve.setdefault("trades", []).append(rec)
    return rec


def _sleeve_nav(sleeve: Dict[str, Any], quotes: Dict[str, float]) -> float:
    nav = float(sleeve["cash"])
    for sym, pos in sleeve["positions"].items():
        px = quotes.get(sym, float(pos.get("last_price") or pos.get("avg_cost") or 0.0))
        nav += int(pos["shares"]) * px
    return round(nav, 2)


def _rebalance_sleeve(
    sleeve: Dict[str, Any],
    targets: Sequence[str],
    quotes: Dict[str, float],
    trade_date: str,
    is_stock: bool,
    quote_meta: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """按目标持仓列表执行卖出 + 等权买入（严格 100 股整手 + 涨跌停/停牌拦截 + 华泰最低 ¥5 + 印花税 + 滑点）。"""
    fills: List[Dict[str, Any]] = []
    target_set = set(targets)
    meta_map = quote_meta or {}

    # 1. 先卖出不在目标中的持仓
    for sym in list(sleeve["positions"].keys()):
        if sym in target_set:
            continue
        sym_meta = meta_map.get(sym) or {}
        if sym_meta.get("suspended") or sym_meta.get("limit_down"):
            logger.info("[%s] %s 停牌或跌停不可卖出，保留持仓顺延", trade_date, sym)
            continue
        px = quotes.get(sym)
        if px is None or not math.isfinite(px) or px <= 0:
            continue
        pos = sleeve["positions"].pop(sym)
        shares = int(pos["shares"])
        fill_px = px * (1.0 - SLIPPAGE_FRAC)
        notional = shares * fill_px
        comm = max(notional * COMM_RATE, COMM_MIN)
        stamp = notional * STAMP_SELL_STOCK if is_stock else 0.0
        sleeve["cash"] = round(float(sleeve["cash"]) + notional - comm - stamp, 2)
        sleeve["total_fees"] = round(float(sleeve["total_fees"]) + comm + stamp, 2)
        rec = {
            "date": trade_date, "side": "SELL", "symbol": sym, "shares": shares,
            "price": round(fill_px, 4), "fee": round(comm + stamp, 2),
        }
        sleeve["trades"].append(rec)
        fills.append(rec)

    # 2. 买入缺失目标
    need = [s for s in targets if s not in sleeve["positions"]]
    if need:
        slots_left = len(need)
        for sym in need:
            sym_meta = meta_map.get(sym) or {}
            if sym_meta.get("suspended") or sym_meta.get("limit_up"):
                logger.info("[%s] %s 停牌或涨停不可买入，跳过本次建仓", trade_date, sym)
                slots_left -= 1
                continue
            px = quotes.get(sym)
            if px is None or not math.isfinite(px) or px <= 0:
                slots_left -= 1
                continue
            budget = float(sleeve["cash"]) / max(slots_left, 1)
            fill_px = px * (1.0 + SLIPPAGE_FRAC)
            est_comm = max(budget * COMM_RATE, COMM_MIN)
            lots = int((budget - est_comm) // (fill_px * LOT_SIZE))
            if lots <= 0:
                slots_left -= 1
                continue
            shares = lots * LOT_SIZE
            notional = shares * fill_px
            comm = max(notional * COMM_RATE, COMM_MIN)
            while lots > 0 and notional + comm > float(sleeve["cash"]):
                lots -= 1
                shares = lots * LOT_SIZE
                notional = shares * fill_px
                comm = max(notional * COMM_RATE, COMM_MIN)
            if lots <= 0:
                slots_left -= 1
                continue
            sleeve["cash"] = round(float(sleeve["cash"]) - notional - comm, 2)
            sleeve["total_fees"] = round(float(sleeve["total_fees"]) + comm, 2)
            sleeve["positions"][sym] = {
                "shares": shares,
                "avg_cost": round(fill_px, 4),
                "last_price": round(px, 4),
                "entry_date": trade_date,
                "hold_days": 0,
            }
            rec = {
                "date": trade_date, "side": "BUY", "symbol": sym, "shares": shares,
                "price": round(fill_px, 4), "fee": round(comm, 2),
            }
            sleeve["trades"].append(rec)
            fills.append(rec)
            slots_left -= 1

    return fills


def _rebalance_r1_all_weather(
    sleeve: Dict[str, Any],
    quotes: Dict[str, float],
    trade_date: str,
    quote_meta: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """R1 保守固收+（50% 城投债 + 25% 红利低波 + 25% 黄金）：首次建仓或每月检查偏离 >8% 且单笔 ≥¥1,000 时再平衡。"""
    syms = list(R1_ALL_WEATHER_WEIGHTS.keys())
    if not all(s in quotes and math.isfinite(quotes[s]) and quotes[s] > 0 for s in syms):
        return []
    cur_ym = trade_date[:7].replace("-", "")
    initialized = bool(sleeve.get("positions"))
    if initialized and sleeve.get("last_rebalance_ym") == cur_ym:
        return []

    nav = _sleeve_nav(sleeve, quotes)
    if nav <= 0:
        return []

    if initialized:
        max_drift = max(
            abs((int((sleeve["positions"].get(s) or {}).get("shares") or 0) * quotes[s] / nav) - w)
            for s, w in R1_ALL_WEATHER_WEIGHTS.items()
        )
        sleeve["last_rebalance_ym"] = cur_ym
        if max_drift <= R1_DRIFT_THRESHOLD:
            return []

    meta_map = quote_meta or {}
    fills: List[Dict[str, Any]] = []
    # 1. 先卖超配项释放现金
    for sym, w in R1_ALL_WEATHER_WEIGHTS.items():
        pos = sleeve["positions"].get(sym)
        if not pos:
            continue
        cur_sh = int(pos.get("shares") or 0)
        cur_val = cur_sh * quotes[sym]
        diff = nav * w - cur_val
        if not initialized or diff > -R1_MIN_TRADE_YUAN:
            continue
        if (meta_map.get(sym) or {}).get("suspended") or (meta_map.get(sym) or {}).get("limit_down"):
            continue
        sell_lots = min(cur_sh // LOT_SIZE, int(abs(diff) // (quotes[sym] * LOT_SIZE)))
        if sell_lots <= 0:
            continue
        sell_sh = sell_lots * LOT_SIZE
        fill_px = quotes[sym] * (1.0 - SLIPPAGE_FRAC)
        notional = sell_sh * fill_px
        comm = max(notional * COMM_RATE, COMM_MIN)
        sleeve["cash"] = round(float(sleeve["cash"]) + notional - comm, 2)
        sleeve["total_fees"] = round(float(sleeve["total_fees"]) + comm, 2)
        rem_sh = cur_sh - sell_sh
        if rem_sh > 0:
            pos["shares"] = rem_sh
            pos["last_price"] = round(quotes[sym], 4)
        else:
            sleeve["positions"].pop(sym, None)
        rec = {
            "date": trade_date, "side": "SELL", "symbol": sym, "shares": sell_sh,
            "price": round(fill_px, 4), "fee": round(comm, 2),
        }
        sleeve["trades"].append(rec)
        fills.append(rec)

    # 2. 再买低配项（首次建仓不受 min_trade_yuan 限制）
    for sym, w in R1_ALL_WEATHER_WEIGHTS.items():
        if (meta_map.get(sym) or {}).get("suspended") or (meta_map.get(sym) or {}).get("limit_up"):
            continue
        pos = sleeve["positions"].get(sym)
        cur_sh = int((pos or {}).get("shares") or 0)
        diff = nav * w - cur_sh * quotes[sym]
        if initialized and diff < R1_MIN_TRADE_YUAN:
            continue
        if diff <= 0:
            continue
        fill_px = quotes[sym] * (1.0 + SLIPPAGE_FRAC)
        desired_lots = int(diff // (fill_px * LOT_SIZE))
        avail_lots = int(max(float(sleeve["cash"]) - COMM_MIN, 0.0) // (fill_px * LOT_SIZE))
        lots = min(desired_lots, avail_lots)
        while lots > 0:
            sh = lots * LOT_SIZE
            notional = sh * fill_px
            comm = max(notional * COMM_RATE, COMM_MIN)
            if notional + comm <= float(sleeve["cash"]):
                break
            lots -= 1
        if lots <= 0:
            continue
        buy_sh = lots * LOT_SIZE
        notional = buy_sh * fill_px
        comm = max(notional * COMM_RATE, COMM_MIN)
        sleeve["cash"] = round(float(sleeve["cash"]) - notional - comm, 2)
        sleeve["total_fees"] = round(float(sleeve["total_fees"]) + comm, 2)
        if pos:
            old_sh = int(pos["shares"])
            new_avg = (old_sh * float(pos["avg_cost"]) + notional) / (old_sh + buy_sh)
            pos["shares"] = old_sh + buy_sh
            pos["avg_cost"] = round(new_avg, 4)
            pos["last_price"] = round(quotes[sym], 4)
        else:
            sleeve["positions"][sym] = {
                "shares": buy_sh,
                "avg_cost": round(fill_px, 4),
                "last_price": round(quotes[sym], 4),
                "entry_date": trade_date,
                "hold_days": 0,
            }
        rec = {
            "date": trade_date, "side": "BUY", "symbol": sym, "shares": buy_sh,
            "price": round(fill_px, 4), "fee": round(comm, 2),
        }
        sleeve["trades"].append(rec)
        fills.append(rec)

    if fills or not initialized:
        sleeve["last_rebalance_ym"] = cur_ym
    return fills


def fetch_ex_dividends_tushare(symbols: Sequence[str], trade_date: str) -> Dict[str, float]:
    """查询当日（ex_date == YYYYMMDD）持仓股票（dividend）与场内 ETF（fund_div）的每股/每份税前现金分红（元）。"""
    uniq = sorted({s.upper() for s in symbols if s})
    if not uniq:
        return {}
    stock_syms = [s for s in uniq if not s.startswith(("5", "15"))]
    etf_syms = [s for s in uniq if s.startswith(("5", "15"))]
    tok = ""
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
        for sym in stock_syms:
            df = pro.dividend(ts_code=sym, fields="ts_code,ex_date,cash_div_tax,div_proc")
            if df is None or df.empty:
                continue
            hit = df[(df["ex_date"].astype(str) == ymd) & (df["div_proc"].astype(str) == "实施")]
            if not hit.empty:
                val = float(hit["cash_div_tax"].iloc[0] or 0.0)
                if math.isfinite(val) and val > 0:
                    out[sym] = val
        for sym in etf_syms:
            df = pro.fund_div(ts_code=sym, fields="ts_code,ex_date,div_cash,div_proc")
            if df is None or df.empty:
                continue
            hit = df[(df["ex_date"].astype(str) == ymd) & (df["div_proc"].astype(str) == "实施")]
            if not hit.empty:
                val = float(hit["div_cash"].iloc[0] or 0.0)
                if math.isfinite(val) and val > 0:
                    out[sym] = val
    except Exception as exc:  # noqa: BLE001
        logger.warning("Tushare 除权除息查询失败（忽略）: %r", exc)
    return out


def _refresh_positions_and_dividends(
    sleeve: Dict[str, Any],
    quotes: Dict[str, float],
    trade_date: str,
    already_marked: bool,
    dividends: Optional[Dict[str, float]],
    is_stock: bool,
) -> None:
    for sym, pos in sleeve["positions"].items():
        if sym in quotes:
            pos["last_price"] = round(float(quotes[sym]), 4)
        if not already_marked and pos.get("entry_date") != trade_date:
            pos["hold_days"] = int(pos.get("hold_days") or 0) + 1
        if not already_marked and dividends and sym in dividends:
            apply_cash_dividend(sleeve, sym, float(dividends[sym]), trade_date, is_stock=is_stock)


def step_paper_ledger(
    ledger: Dict[str, Any],
    b1_signal: Optional[Dict[str, Any]],
    c_signal: Optional[Dict[str, Any]],
    quotes: Dict[str, float],
    trade_date: str,
    dividends: Optional[Dict[str, float]] = None,
    quote_meta: Optional[Dict[str, Dict[str, Any]]] = None,
    mark_only: bool = False,
) -> Dict[str, Any]:
    """幂等推进一个交易日：按今日信号更新全部赛道（含真实 ¥13k 双仓分仓与涨跌停/停牌拦截）并写入当日净值 mark。

    反前视双保险：
    - `mark_only=True`（15:00 后休眠补跑）仅按当日行情估值与计息/分红，不执行任何赛道调仓；
    - 即使 `mark_only=False`，若 B1/R4 信号 `data_as_of >= trade_date`（当日收盘 bar 已入库），
      自动跳过对应日频动量赛道调仓，避免同日收盘价既产信号又撮合的前视偏差。
    """
    _ensure_all_sleeves(ledger)
    existing_dates = {m["date"] for m in ledger.get("marks") or []}
    already_marked = trade_date in existing_dates

    # 刷新既有持仓现价与持仓天数；如当日为除息日则先按持股自然日登记税后现金分红（股票差别化扣税，ETF 免税）
    for sleeve in ledger["sleeves"].values():
        if sleeve.get("asset_type") == "hybrid":
            _refresh_positions_and_dividends(sleeve["sub_b1"], quotes, trade_date, already_marked, dividends, is_stock=False)
            _refresh_positions_and_dividends(sleeve["sub_c"], quotes, trade_date, already_marked, dividends, is_stock=True)
            _sync_hybrid_sleeve(sleeve)
        else:
            is_stock = sleeve.get("asset_type") == "stock"
            _refresh_positions_and_dividends(sleeve, quotes, trade_date, already_marked, dividends, is_stock=is_stock)

    b1_as_of = str((b1_signal or {}).get("data_as_of") or "")[:10]
    r4_sig_raw = (b1_signal or {}).get("r4_aggressive_signal")
    r4_as_of = str((r4_sig_raw.get("data_as_of") if isinstance(r4_sig_raw, dict) else None) or b1_as_of)[:10]
    b1_same_bar = bool(b1_as_of and b1_as_of >= trade_date)
    r4_same_bar = bool(r4_as_of and r4_as_of >= trade_date)
    same_bar_deferred = False

    actions_summary: Dict[str, List[Dict[str, Any]]] = {}
    if not already_marked and not mark_only:
        # 1. 被动基准一次性建仓
        for s_name, bench_sym in (
            ("BENCH_红利低波512890", "512890.SH"),
            ("BENCH_沪深300_510300", "510300.SH"),
        ):
            sl = ledger["sleeves"][s_name]
            if not sl["positions"] and bench_sym in quotes:
                actions_summary[s_name] = _rebalance_sleeve(
                    sl, [bench_sym], quotes, trade_date, is_stock=False, quote_meta=quote_meta
                )

        # 2. B1 跨资产 ETF 轮动（每日按信号更新；data_as_of >= trade_date 时禁同日收盘前视成交）
        if b1_signal is not None:
            if b1_same_bar:
                same_bar_deferred = True
                logger.warning(
                    "B1 信号 data_as_of=%s >= trade_date=%s（当日收盘已入库），跳过今日 B1 调仓以防同日收盘前视",
                    b1_as_of, trade_date,
                )
            else:
                sl_b1 = ledger["sleeves"]["B1_跨资产ETF_VolAdj"]
                targets_b1 = list(b1_signal.get("selected") or [])
                fills_b1 = _rebalance_sleeve(
                    sl_b1, targets_b1, quotes, trade_date, is_stock=False, quote_meta=quote_meta
                )
                if fills_b1:
                    actions_summary["B1_跨资产ETF_VolAdj"] = fills_b1

        # 3. C 主板真高股息 + 9M 动量（每月仅调仓一次，首次空仓即建仓；若行情缺失/涨跌停导致未完成调仓则保留次日重试）
        if c_signal is not None:
            sl_c = ledger["sleeves"]["C_主板真高股息9M_Top2"]
            sig_ym = str(c_signal.get("rebalance_ym") or trade_date[:7].replace("-", ""))
            if not sl_c["positions"] or sl_c.get("last_rebalance_ym") != sig_ym:
                targets_c = list(c_signal.get("selected") or [])
                fills_c = _rebalance_sleeve(
                    sl_c, targets_c, quotes, trade_date, is_stock=True, quote_meta=quote_meta
                )
                held_set = set(sl_c["positions"].keys())
                target_set_c = set(targets_c)
                if (not targets_c) or (held_set == target_set_c) or bool(fills_c):
                    sl_c["last_rebalance_ym"] = sig_ym
                if fills_c:
                    actions_summary["C_主板真高股息9M_Top2"] = fills_c

        # 4. E 真实 ¥13k 单账户独立双仓（¥6.5k B1 + ¥6.5k C9M Top2 ≤28元，两子仓各自独立复利）
        sl_e = ledger["sleeves"].get("E_真13k双仓_B1+C低价")
        if sl_e is not None and sl_e.get("asset_type") == "hybrid":
            e_fills: List[Dict[str, Any]] = []
            if b1_signal is not None and not b1_same_bar:
                e_fills.extend(
                    _rebalance_sleeve(
                        sl_e["sub_b1"], list(b1_signal.get("selected") or []),
                        quotes, trade_date, is_stock=False, quote_meta=quote_meta,
                    )
                )
            if c_signal is not None:
                sc = sl_e["sub_c"]
                sig_ym = str(c_signal.get("rebalance_ym") or trade_date[:7].replace("-", ""))
                if not sc["positions"] or sc.get("last_rebalance_ym") != sig_ym:
                    low_targets = select_low_price_c_targets(c_signal, max_price=28.0, top_k=2)
                    fills_ec = _rebalance_sleeve(
                        sc, low_targets, quotes, trade_date, is_stock=True, quote_meta=quote_meta
                    )
                    if (not low_targets) or (set(sc["positions"].keys()) == set(low_targets)) or bool(fills_ec):
                        sc["last_rebalance_ym"] = sig_ym
                    e_fills.extend(fills_ec)
            _sync_hybrid_sleeve(sl_e)
            if e_fills:
                actions_summary["E_真13k双仓_B1+C低价"] = e_fills

        # 5. R1 保守防御固收+（50% 城投债 511220 + 25% 红利低波 + 25% 黄金，月度偏离 >8% 且 ≥¥1,000 再平衡）
        sl_r1 = ledger["sleeves"].get("R1_保守固收+_债红金")
        if sl_r1 is not None:
            fills_r1 = _rebalance_r1_all_weather(sl_r1, quotes, trade_date, quote_meta=quote_meta)
            if fills_r1:
                actions_summary["R1_保守固收+_债红金"] = fills_r1

        # 6. R4 激进纯进攻 ETF 观察对照（消费 cross_asset_v6_latest_signal.json 增量 r4_aggressive_signal）
        sl_r4 = ledger["sleeves"].get("R4_激进进攻ETF(对照)")
        r4_sig = (b1_signal or {}).get("r4_aggressive_signal")
        if sl_r4 is not None and isinstance(r4_sig, dict):
            if r4_same_bar:
                same_bar_deferred = True
                logger.warning(
                    "R4 信号 data_as_of=%s >= trade_date=%s（当日收盘已入库），跳过今日 R4 调仓以防同日收盘前视",
                    r4_as_of, trade_date,
                )
            else:
                targets_r4 = list(r4_sig.get("selected") or [])
                fills_r4 = _rebalance_sleeve(
                    sl_r4, targets_r4, quotes, trade_date, is_stock=False, quote_meta=quote_meta
                )
                if fills_r4:
                    actions_summary["R4_激进进攻ETF(对照)"] = fills_r4

        # 7. R5 激进高息单吊 Top-1（月频复用 Satellite B 信号首位 selected[0]）
        sl_r5 = ledger["sleeves"].get("R5_激进高息单吊_Top1")
        if sl_r5 is not None and c_signal is not None:
            sig_ym = str(c_signal.get("rebalance_ym") or trade_date[:7].replace("-", ""))
            if not sl_r5["positions"] or sl_r5.get("last_rebalance_ym") != sig_ym:
                targets_r5 = list(c_signal.get("selected") or [])[:1]
                fills_r5 = _rebalance_sleeve(
                    sl_r5, targets_r5, quotes, trade_date, is_stock=True, quote_meta=quote_meta
                )
                if (not targets_r5) or (set(sl_r5["positions"].keys()) == set(targets_r5)) or bool(fills_r5):
                    sl_r5["last_rebalance_ym"] = sig_ym
                if fills_r5:
                    actions_summary["R5_激进高息单吊_Top1"] = fills_r5

    # 计算并落盘当日净值 mark
    nav_row: Dict[str, float] = {}
    for name, sleeve in ledger["sleeves"].items():
        nav = _sleeve_nav(sleeve, quotes)
        nav_row[name] = nav
        if nav > float(sleeve.get("equity_peak") or 0.0):
            sleeve["equity_peak"] = nav

    mark_entry: Dict[str, Any] = {
        "date": trade_date,
        "nav": nav_row,
        "blocked_high_premium": (b1_signal or {}).get("blocked_high_premium") or [],
    }
    if (b1_signal or {}).get("blocked_missing_premium"):
        mark_entry["blocked_missing_premium"] = (b1_signal or {}).get("blocked_missing_premium") or []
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
        "actions": actions_summary,
        "mark_only": bool(mark_only),
        "same_bar_deferred": bool(same_bar_deferred),
    }


def render_scorecard_markdown(ledger: Dict[str, Any]) -> str:
    """输出简洁清晰的前向纸面验证成绩单 Markdown。"""
    cap = float(ledger.get("initial_capital") or 13000.0)
    marks = ledger.get("marks") or []
    latest = marks[-1] if marks else None
    latest_date = latest["date"] if latest else "尚未记录"
    navs = (latest or {}).get("nav") or {}
    bench_div_ret = (float(navs.get("BENCH_红利低波512890", cap)) / cap - 1.0) * 100.0

    lines = [
        f"## 🧪 v6.0 前向纸面验证成绩单（{len(SLEEVE_DEFS)} 真实赛道 ｜ 起始 {ledger.get('start_date')} ｜ 最新 {latest_date} ｜ 共 {len(marks)} 交易日）",
        f"- **统一口径**：每赛道 ¥{cap:,.0f}，华泰不免五最低 ¥5 佣金 + 股票卖出万五印花税 + 0.2% 往返滑点 + 100 股整手",
        "",
        "| 赛道 | 最新净值 | 累计收益 | 相对红利低波超额 | 当前回撤 | 累计交易 | 累计税费 | 当前持仓 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for name, _, _ in SLEEVE_DEFS:
        sl = ledger["sleeves"][name]
        nav = float(navs.get(name, sl["cash"]))
        ret = (nav / cap - 1.0) * 100.0
        excess = ret - bench_div_ret
        peak = max(float(sl.get("equity_peak") or cap), cap)
        dd = (nav / peak - 1.0) * 100.0
        holds = ", ".join(f"{s}×{p['shares']}" for s, p in sl["positions"].items()) or "空仓现金"
        lines.append(
            f"| {name} | ¥{nav:,.2f} | `{ret:+.2f}%` | `{excess:+.2f}%` | `{dd:.2f}%` | "
            f"{len(sl['trades'])} | ¥{float(sl['total_fees']):.1f} | {holds} |"
        )
    return "\n".join(lines) + "\n"


def export_b1_paper_portfolio(ledger: Dict[str, Any], out_path: Path) -> Dict[str, Any]:
    """将纸面账本中 B1 赛道的虚拟持仓与资金导出为 portfolio-json，使 B1 换仓缓冲带和冷却期真实生效。"""
    sl = ledger["sleeves"]["B1_跨资产ETF_VolAdj"]
    nav = float((ledger["marks"][-1]["nav"].get("B1_跨资产ETF_VolAdj") if ledger.get("marks") else sl["cash"]))
    positions = {
        sym: {
            "shares": int(pos["shares"]),
            "avg_cost": float(pos["avg_cost"]),
            "hold_days": int(pos.get("hold_days") or 0),
        }
        for sym, pos in sl["positions"].items()
    }
    payload = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "account_name": "v6_paper_B1",
        "total_cash": round(float(sl["cash"]), 2),
        "total_equity": round(nav, 2),
        "capital": round(nav, 2),
        "positions": positions,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def _held_symbols_with_valid_last_price(ledger: Dict[str, Any]) -> set[str]:
    """返回账本中已持有且已有有效 last_price 的标的集合（防止断网时被过时月度信号价倒灌覆盖）。"""
    held: set[str] = set()
    for sl in (ledger.get("sleeves") or {}).values():
        buckets = [sl]
        if sl.get("asset_type") == "hybrid":
            buckets.extend([sl.get("sub_b1") or {}, sl.get("sub_c") or {}])
        for bucket in buckets:
            for sym, pos in (bucket.get("positions") or {}).items():
                try:
                    sh = int(pos.get("shares") or 0)
                    lp = float(pos.get("last_price") or 0.0)
                except (TypeError, ValueError):
                    continue
                if sh > 0 and math.isfinite(lp) and lp > 0:
                    held.add(str(sym))
    return held


def _apply_signal_fallback_quotes(
    quotes: Dict[str, float],
    ledger: Dict[str, Any],
    b1_sig: Optional[Dict[str, Any]],
    c_sig: Optional[Dict[str, Any]],
) -> Dict[str, float]:
    """仅对尚未持有（无既有 last_price）的新建仓标的用信号参考价兜底；已有持仓断网时保留原 last_price。"""
    protected_held = _held_symbols_with_valid_last_price(ledger)

    def _put(sym: Any, raw_px: Any) -> None:
        s = str(sym or "").strip()
        if not s or s in quotes or s in protected_held or not raw_px:
            return
        try:
            val = float(raw_px)
        except (TypeError, ValueError):
            return
        if math.isfinite(val) and val > 0:
            quotes[s] = val

    if b1_sig:
        for o in b1_sig.get("actionable_orders") or []:
            _put(o.get("symbol"), o.get("ref_price"))
        r4_sig = b1_sig.get("r4_aggressive_signal")
        if isinstance(r4_sig, dict):
            for sym, px in (r4_sig.get("selected_ref_prices") or {}).items():
                _put(sym, px)
    if c_sig:
        for d in list(c_sig.get("selected_details") or []) + list(c_sig.get("top_candidates") or []):
            _put(d.get("symbol"), d.get("close"))
    return quotes


def main(argv: list[str] | None = None) -> int:
    _ensure_cn_api_no_proxy()
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass

    ap = argparse.ArgumentParser(description="v6.0 前向纸面验证台账更新与成绩单输出（8 真实赛道 + 合成双引擎）")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER))
    ap.add_argument("--b1-signal", default=str(DEFAULT_B1_SIGNAL))
    ap.add_argument("--c-signal", default=str(DEFAULT_C_SIGNAL))
    ap.add_argument("--capital", type=float, default=13000.0)
    ap.add_argument("--trade-date", default=date.today().isoformat())
    ap.add_argument("--report-only", action="store_true", help="仅打印当前成绩单，不拉行情也不写台账")
    ap.add_argument("--mark-only", action="store_true", help="仅按当日行情估值写净值 mark，不执行任何调仓成交（防盘后补跑前视）")
    args = ap.parse_args(argv)

    ledger_path = Path(args.ledger)
    ledger = load_ledger(ledger_path, initial_capital=args.capital)
    if args.report_only:
        print(render_scorecard_markdown(ledger))
        return 0

    b1_p = Path(args.b1_signal)
    c_p = Path(args.c_signal)
    b1_sig = json.loads(b1_p.read_text(encoding="utf-8")) if b1_p.exists() else None
    c_sig = json.loads(c_p.read_text(encoding="utf-8")) if c_p.exists() else None

    # 收集所有涉及标的（基准 + R1 固收+ + 既有持仓 + 本日目标），一次抓齐腾讯行情
    syms_needed = {"512890.SH", "510300.SH", "511220.SH", "518880.SH"}
    for sl in ledger["sleeves"].values():
        syms_needed.update(sl["positions"].keys())
    if b1_sig:
        syms_needed.update(b1_sig.get("selected") or [])
        r4_sig = b1_sig.get("r4_aggressive_signal")
        if isinstance(r4_sig, dict):
            syms_needed.update(r4_sig.get("selected") or [])
    if c_sig:
        syms_needed.update(c_sig.get("selected") or [])
        syms_needed.update(select_low_price_c_targets(c_sig, max_price=28.0, top_k=2))

    quote_snaps = fetch_quote_snapshots_tencent(sorted(syms_needed))
    quotes = {sym: float(s["price"]) for sym, s in quote_snaps.items()}
    # 兜底：若腾讯缺某标的，仅对尚未持有（无既有 last_price）的新目标使用信号参考价，避免旧月度价倒灌持仓
    _apply_signal_fallback_quotes(quotes, ledger, b1_sig, c_sig)

    held_all = sorted({
        sym for sl in ledger["sleeves"].values()
        for sym in (sl.get("positions") or {}).keys()
    })
    ex_divs = fetch_ex_dividends_tushare(held_all, args.trade_date) if held_all else {}
    step_paper_ledger(
        ledger, b1_sig, c_sig, quotes,
        trade_date=args.trade_date, dividends=ex_divs, quote_meta=quote_snaps,
        mark_only=args.mark_only,
    )
    save_ledger(ledger_path, ledger)
    print(render_scorecard_markdown(ledger))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
