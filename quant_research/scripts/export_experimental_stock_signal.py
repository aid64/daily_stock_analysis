# -*- coding: utf-8 -*-
"""导出纯个股实验观察轨最新信号契约 experimental_stock_latest_signal.json（schema: experimental_stock_signal_v1）

覆盖 4 条完全隔离于核心 60 日冻结门禁的实验观察赛道：
1. `V1-E_深度净现金_6M动量`（季频主板 Top-2，深度净现金低 PB + 6M 正动量）
2. `V1-D_深度净现金_纯左侧`（季频主板 Top-2，纯左侧深度净现金安全边际 A/B 对照）
3. `SW-B1_市场宽度极恐慌抄底`（日频主板 Top-2，全主板宽度 <12% 极恐慌时抄底真现金流安全池，宽度 >=45%/反抽 MA20/-10%/15日退出）
4. `T1-A_20日放量突破_ATR止损`（日频主板 Top-2，MA60 大盘闸 + 20 日放量突破 + 2.5×ATR14 追踪止损负期望对照）

契约路径（已登记于 docs/agents/domain.md）：
- 输出：`quant_research/output/experimental_stock_latest_signal.json`
- 消费方：`daily_stock_analysis/scripts/v6_experimental_tracker.py` 与 `src/services/v6_lab_service.py`（零跨项目 import）
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pickle
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _QUANT_ROOT.parent
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.backtest.experimental_stock_strategies import (  # noqa: E402
    ValueConfig,
    build_daily_indicator_store,
    build_pit_basic_quality_lookup,
    prepare_pit_value_records,
    select_value_candidates_pit,
)
from quant_research.backtest.high_dividend_momentum import (  # noqa: E402
    _build_st_lookup,
    _is_st_on_date,
    _prepare_pit_financials,
    is_main_board,
)
from quant_research.backtest.value_swing_strategies import (  # noqa: E402
    select_safe_pool_on_date,
)
from quant_research.core.tushare_pagination import (  # noqa: E402
    call_with_retry,
    fetch_tushare_paginated,
)

OUT_DIR = _QUANT_ROOT / "output"
SIGNAL_OUT = OUT_DIR / "experimental_stock_latest_signal.json"
TAIL_CACHE_PATH = OUT_DIR / "experimental_daily_tail_cache.parquet"
_TAIL_WINDOW_DAYS = 75
_TAIL_CACHE_KEEP_DAYS = 85
_CN_NO_PROXY_HOSTS = ("api.waditu.com", ".waditu.com", "qt.gtimg.cn")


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


def _load_tushare_token() -> str:
    tok = os.environ.get("TUSHARE_TOKEN", "").strip()
    if tok:
        return tok
    env_p = _REPO_ROOT / "daily_stock_analysis" / ".env"
    if env_p.exists():
        for line in env_p.read_text(encoding="utf-8").splitlines():
            if line.startswith("TUSHARE_TOKEN="):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val:
                    return val
    return ""


def _ts_call(fn: Callable[..., Any], *args: Any, attempts: int = 3, delay_s: float = 0.8, **kwargs: Any) -> Any:
    return call_with_retry(fn, *args, attempts=attempts, sleep_s=0.12, backoff_s=delay_s, **kwargs)


def _quarter_key(ymd: str) -> str:
    yr = ymd[:4]
    m = int(ymd[4:6])
    q = (m - 1) // 3 + 1
    return f"{yr}Q{q}"


def _pick_top_with_buffer_and_industry(
    cands: List[Dict[str, Any]],
    current_holds: Sequence[str],
    top_k: int = 2,
    buffer_rank: int = 4,
    max_per_industry: int = 1,
) -> List[str]:
    keep_pool = [c["ts_code"] for c in cands[: top_k + buffer_rank]]
    ind_by_sym = {c["ts_code"]: str(c.get("industry") or "") for c in cands}
    targets: List[str] = []
    ind_cnt: Dict[str, int] = {}

    def _try_add(sym: str) -> None:
        if sym in targets or len(targets) >= top_k:
            return
        ind = ind_by_sym.get(sym, "")
        if ind and ind_cnt.get(ind, 0) >= max_per_industry:
            return
        targets.append(sym)
        if ind:
            ind_cnt[ind] = ind_cnt.get(ind, 0) + 1

    for h in current_holds:
        if h in keep_pool:
            _try_add(h)
    for c in cands:
        if len(targets) >= top_k:
            break
        _try_add(c["ts_code"])
    return targets


def build_experimental_signal_payload(
    *,
    signal_date: str,
    rebalance_date: Optional[str] = None,
    db_df: pd.DataFrame,
    adj_now: Dict[str, float],
    adj_prev_6m: Dict[str, float],
    amt_map: Dict[str, float],
    daily_tail_df: pd.DataFrame,
    csi300_tail_df: pd.DataFrame,
    div_snap: Dict[str, Any],
    r5_snap: Dict[str, Any],
    val_snap: Dict[str, Any],
    v1_e_holds: Sequence[str] = (),
    v1_d_holds: Sequence[str] = (),
    t1_a_holds: Sequence[str] = (),
    sw_b1_holds: Sequence[str] = (),
    source_tag: str = "snapshot_offline",
) -> Dict[str, Any]:
    """纯函数构建实验观察轨最新信号载荷（离线单测与实盘共享唯一逻辑）。"""
    sb = div_snap["stock_basic"]
    name_map = dict(zip(sb["ts_code"].astype(str), sb["name"].astype(str)))
    ind_map = dict(zip(sb["ts_code"].astype(str), sb.get("industry", pd.Series([""] * len(sb))).astype(str)))
    ld_map = dict(zip(sb["ts_code"].astype(str), sb.get("list_date", pd.Series([""] * len(sb))).astype(str)))
    st_lookup = _build_st_lookup(div_snap["namechange"])

    inc_df = (
        val_snap.get("income_annual")
        if isinstance(val_snap.get("income_annual"), pd.DataFrame) and not val_snap["income_annual"].empty
        else div_snap["income_annual"]
    )
    pit_val = prepare_pit_value_records(
        inc_df, val_snap["balancesheet_annual"], val_snap["cashflow_annual"], val_snap["fina_quality_annual"]
    )

    def _run_v1(mode: str, holds: Sequence[str]) -> Dict[str, Any]:
        cfg = ValueConfig(
            name=mode, mode=mode, top_k=2, rebalance_every_months=3,
            max_pe_ttm=15.0, max_pb=1.5, momentum_months=6,
        )
        cands = select_value_candidates_pit(
            signal_date, db_df, adj_now, adj_prev_6m, pit_val, st_lookup,
            name_map, ind_map, ld_map, cfg, daily_amount_qian=amt_map,
        )
        selected = _pick_top_with_buffer_and_industry(cands, holds, top_k=2, buffer_rank=4, max_per_industry=1)

        def _fmt(c: Dict[str, Any]) -> Dict[str, Any]:
            sym = str(c["ts_code"])
            return {
                "symbol": sym,
                "name": name_map.get(sym, sym),
                "industry": str(c.get("industry") or ""),
                "close": round(float(c["close"]), 3),
                "pe_ttm": round(float(c["pe_ttm"]), 2),
                "pb": round(float(c["pb"]), 2),
                "net_cash_ratio_pct": round(float(c.get("nc_ratio", 0.0)) * 100.0, 2),
                "fcf_yield_pct": round(float(c.get("fcf_yield", 0.0)) * 100.0, 2),
            }

        by_sym = {str(c["ts_code"]): _fmt(c) for c in cands}
        eff_rebalance_date = str(rebalance_date or signal_date).replace("-", "")
        return {
            "rebalance_quarter": _quarter_key(eff_rebalance_date),
            "selected": selected,
            "selected_details": [by_sym[s] for s in selected if s in by_sym],
            "top_candidates": [by_sym[str(c["ts_code"])] for c in cands[:10]],
        }

    v1_e_out = _run_v1("deep_net_cash_trend", v1_e_holds)
    v1_d_out = _run_v1("deep_net_cash", v1_d_holds)

    # T1-A：基于最近 65 日主板逐日 K 线计算 20 日放量突破 + 沪深 300 MA60 闸 + 持仓/候选 ATR14
    store = build_daily_indicator_store(daily_tail_df, csi300_tail_df, breakout_windows=(20,))
    latest_td = store["dates"][-1] if store["dates"] else signal_date
    day_df = store["by_date"].get(latest_td, pd.DataFrame())
    csi = store["csi300"].get(latest_td) or {}
    csi_close = float(csi.get("close") or 0.0)
    csi_ma60 = float(csi.get("ma60") or float("nan"))
    regime_open = bool(math.isfinite(csi_ma60) and csi_close > csi_ma60)

    q_lookup = build_pit_basic_quality_lookup(
        r5_snap.get("fina_indicator_quarterly", pd.DataFrame()),
        val_snap.get("cashflow_annual", pd.DataFrame()),
    )

    breakout_cands: List[Dict[str, Any]] = []
    if regime_open and not day_df.empty:
        cond = (
            day_df["prev_high_20"].notna()
            & (day_df["adj_close"] > day_df["prev_high_20"])
            & day_df["vol_ma20"].notna()
            & (day_df["vol"] >= 1.5 * day_df["vol_ma20"])
            & day_df["amt_ma20"].notna()
            & (day_df["amt_ma20"] >= 100000.0)
            & (day_df["close"] > 0.0)
            & (day_df["close"] <= 45.0)
            & day_df["ret_5d"].notna()
            & (day_df["ret_5d"] <= 0.20)
            & day_df["ret_20d"].notna()
        )
        sub = day_df.loc[cond].sort_values("ret_20d", ascending=False)
        for r in sub.itertuples(index=False):
            sym = str(r.ts_code)
            if _is_st_on_date(sym, latest_td, st_lookup, name_map.get(sym, "")):
                continue
            # PIT 基本面排雷（roe_dt > 0 且 ocf > 0）
            recs = q_lookup.get(sym)
            q_ok = False
            if recs:
                best = None
                for ann, roe_dt, ocf in recs:
                    if ann <= latest_td:
                        best = (roe_dt, ocf)
                    else:
                        break
                q_ok = bool(best and best[0] > 0.0 and best[1] > 0.0)
            if not q_ok:
                continue
            af = float(r.adj_factor) if float(r.adj_factor) > 0 else 1.0
            raw_atr = (float(r.atr14) / af) if pd.notna(r.atr14) else 0.0
            breakout_cands.append({
                "symbol": sym,
                "name": name_map.get(sym, sym),
                "industry": ind_map.get(sym, ""),
                "close": round(float(r.close), 3),
                "atr14_raw": round(raw_atr, 4),
                "ret_20d_pct": round(float(r.ret_20d) * 100.0, 2),
                "vol_ratio": round(float(r.vol) / max(float(r.vol_ma20), 1.0), 2),
            })
            if len(breakout_cands) >= 8:
                break

    # 为 T1-A 现有持仓与突破候选输出前一日真实收盘与名义 ATR14（供独立纸面台账精准评估 ATR2.5 追踪止损与 -8% 硬止损）
    t1_atr_map: Dict[str, Dict[str, float]] = {}
    symbols_for_atr = list(dict.fromkeys([*t1_a_holds, *(c["symbol"] for c in breakout_cands)]))
    if not day_df.empty:
        for sym in symbols_for_atr:
            if sym in day_df.index:
                r = day_df.loc[sym]
                af = float(r["adj_factor"]) if float(r["adj_factor"]) > 0 else 1.0
                raw_atr = (float(r["atr14"]) / af) if pd.notna(r["atr14"]) else 0.0
                t1_atr_map[sym] = {
                    "prev_close": round(float(r["close"]), 4),
                    "atr14_raw": round(raw_atr, 4),
                    "adj_factor": round(af, 6),
                }

    # SW-B1：主板市场宽度（% > MA20）极恐慌左侧抄底安全池波段（与 T1-A 共用同一 75 日主板日线缓存，零额外拉取）
    pit_fin = _prepare_pit_financials(
        div_snap.get("income_annual", pd.DataFrame()),
        div_snap.get("cashflow_annual", val_snap.get("cashflow_annual", pd.DataFrame())),
    )
    safe_pool = select_safe_pool_on_date(
        signal_date, db_df, pit_val, pit_fin, st_lookup, name_map, ind_map, ld_map
    )
    breadth_ma20 = float("nan")
    if not day_df.empty and "ma20" in day_df.columns:
        valid_b = day_df["ma20"].notna()
        if bool(valid_b.any()):
            breadth_ma20 = float((day_df.loc[valid_b, "adj_close"] > day_df.loc[valid_b, "ma20"]).mean())
    panic_open = bool(math.isfinite(breadth_ma20) and breadth_ma20 < 0.12)
    breadth_recovered = bool(math.isfinite(breadth_ma20) and breadth_ma20 >= 0.45)

    panic_cands: List[Dict[str, Any]] = []
    if panic_open and safe_pool and not day_df.empty:
        pool_syms = [s for s in safe_pool.keys() if s in day_df.index]
        if pool_syms:
            sub_sw = day_df.loc[pool_syms]
            sw_cond = (
                sub_sw["amt_ma20"].notna()
                & (sub_sw["amt_ma20"] >= 50000.0)
                & (sub_sw["close"] > 0.0)
                & (sub_sw["close"] <= 45.0)
                & sub_sw["ret_10d"].notna()
                & (sub_sw["ret_10d"] < 0.0)
            )
            for r in sub_sw.loc[sw_cond].sort_values("ret_10d", ascending=True).itertuples(index=False):
                sym = str(r.ts_code)
                if _is_st_on_date(sym, latest_td, st_lookup, name_map.get(sym, "")):
                    continue
                af = float(r.adj_factor) if float(r.adj_factor) > 0 else 1.0
                ma20_raw = (float(r.ma20) / af) if pd.notna(r.ma20) else 0.0
                panic_cands.append({
                    "symbol": sym,
                    "name": name_map.get(sym, sym),
                    "industry": ind_map.get(sym, ""),
                    "close": round(float(r.close), 3),
                    "ret_10d_pct": round(float(r.ret_10d) * 100.0, 2),
                    "ma20_raw": round(ma20_raw, 4),
                })
                if len(panic_cands) >= 8:
                    break

    sw_ma20_map: Dict[str, Dict[str, float]] = {}
    symbols_for_ma20 = list(dict.fromkeys([*sw_b1_holds, *(c["symbol"] for c in panic_cands)]))
    if not day_df.empty:
        for sym in symbols_for_ma20:
            if sym in day_df.index:
                r = day_df.loc[sym]
                af = float(r["adj_factor"]) if float(r["adj_factor"]) > 0 else 1.0
                ma20_raw = (float(r["ma20"]) / af) if pd.notna(r["ma20"]) else 0.0
                sw_ma20_map[sym] = {
                    "prev_close": round(float(r["close"]), 4),
                    "ma20_raw": round(ma20_raw, 4),
                    "adj_factor": round(af, 6),
                }

    data_as_of_iso = f"{latest_td[:4]}-{latest_td[4:6]}-{latest_td[6:]}"
    return {
        "schema_version": "experimental_stock_signal_v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source": source_tag,
        "data_as_of": data_as_of_iso,
        "v1_e": v1_e_out,
        "v1_d": v1_d_out,
        "sw_b1": {
            "role": "panic_swing_candidate",
            "breadth_ma20_pct": round(breadth_ma20 * 100.0, 2) if math.isfinite(breadth_ma20) else None,
            "panic_threshold_pct": 12.0,
            "recovery_threshold_pct": 45.0,
            "panic_open": panic_open,
            "breadth_recovered": breadth_recovered,
            "safe_pool_size": len(safe_pool),
            "panic_candidates": panic_cands,
            "ma20_ref": sw_ma20_map,
        },
        "t1_a": {
            "role": "experimental_control",
            "regime_open": regime_open,
            "csi300_close": round(csi_close, 2),
            "csi300_ma60": round(csi_ma60, 2) if math.isfinite(csi_ma60) else None,
            "breakout_candidates": breakout_cands,
            "atr_ref": t1_atr_map,
        },
    }


def _refresh_live_data(
    div_snap: Dict[str, Any],
    daily_df: pd.DataFrame,
    csi300_df: pd.DataFrame,
    *,
    pro: Any | None = None,
    today_override: date | None = None,
    hhmm_override: int | None = None,
    tail_cache_path: Path | None = None,
) -> tuple[str, str, pd.DataFrame, Dict[str, float], Dict[str, float], Dict[str, float], pd.DataFrame, pd.DataFrame]:
    """轻量增量拉取至最近已完成交易日（严格 <= 昨日若盘中早于 15:30，杜绝同日收盘前视）。

    并自动维护滚动 85 交易日尾部缓存 `experimental_daily_tail_cache.parquet`（不改动冻结历史大表），
    确保每日 `missing_tds` 长期稳定在 <=1 个交易日，避免 60 日冻结期内逐日累积重拉拖慢 14:25 任务。
    """
    if pro is None:
        _ensure_cn_api_no_proxy()
        tok = _load_tushare_token()
        if not tok:
            raise RuntimeError("未找到 TUSHARE_TOKEN，无法启用 --live")
        import tushare as ts

        pro = ts.pro_api(tok)
    today = today_override or date.today()
    start_cal = (today - timedelta(days=260)).strftime("%Y%m%d")
    end_cal = today.strftime("%Y%m%d")
    cal = _ts_call(pro.trade_cal, exchange="SSE", start_date=start_cal, end_date=end_cal, is_open="1")
    all_open_tds = sorted(cal["cal_date"].astype(str).tolist())
    if not all_open_tds:
        raise RuntimeError("交易日历为空")
    # exec_td 表示当前执行归属交易日（例如 2027-01-04 14:25 归属 2027Q1），
    # 而 last_td（signal_date）在 15:30 前严格锁定上一已完成交易日（20261231），兼顾零前视与跨季首日准点换仓。
    exec_td = all_open_tds[-1]
    tds = all_open_tds
    cur_hhmm = hhmm_override if hhmm_override is not None else (time.localtime().tm_hour * 100 + time.localtime().tm_min)
    if cur_hhmm < 1530:
        tds = [d for d in tds if d < end_cal]
    if len(tds) < 65:
        raise RuntimeError(f"交易日历不足: {len(tds)}")
    last_td = tds[-1]
    prev6m_td = tds[max(0, len(tds) - 126)]

    # 1. 叠加历史大表 + 滚动尾部缓存，只补齐真正缺失的新交易日（常规日 <=1 日，耗时 ~1-2 秒）
    tail_cutoff = tds[max(0, len(tds) - _TAIL_WINDOW_DAYS)]
    cache_keep_cutoff = tds[max(0, len(tds) - _TAIL_CACHE_KEEP_DAYS)]
    tail_parts: List[pd.DataFrame] = []
    if daily_df is not None and not daily_df.empty:
        base_tail = daily_df[daily_df["trade_date"].astype(str) >= cache_keep_cutoff].copy()
        if not base_tail.empty:
            tail_parts.append(base_tail)

    resolved_cache = tail_cache_path if tail_cache_path is not None else TAIL_CACHE_PATH
    if resolved_cache.exists():
        try:
            cached_df = pd.read_parquet(resolved_cache)
            if not cached_df.empty:
                cached_df = cached_df[cached_df["trade_date"].astype(str) >= cache_keep_cutoff].copy()
                if not cached_df.empty:
                    tail_parts.append(cached_df)
        except Exception:  # noqa: BLE001 - 滚动缓存损坏时静默回退重拉，不影响主流程
            pass

    if tail_parts:
        full_tail_df = (
            pd.concat(tail_parts, ignore_index=True)
            .drop_duplicates(["trade_date", "ts_code"], keep="last")
        )
    else:
        full_tail_df = pd.DataFrame(
            columns=["ts_code", "trade_date", "open", "high", "low", "close", "pre_close", "pct_chg", "vol", "amount", "adj_factor"]
        )

    existing_tds = set(full_tail_df["trade_date"].astype(str).unique()) if not full_tail_df.empty else set()
    missing_tds = [d for d in tds[-_TAIL_WINDOW_DAYS:] if d not in existing_tds]
    add_frames: List[pd.DataFrame] = []
    for td in missing_tds:
        d_df = fetch_tushare_paginated(
            pro.daily,
            attempts=3,
            sleep_s=0.1,
            trade_date=td,
            fields="ts_code,trade_date,open,high,low,close,pre_close,pct_chg,vol,amount",
        )
        a_df = fetch_tushare_paginated(
            pro.adj_factor,
            attempts=3,
            sleep_s=0.1,
            trade_date=td,
            fields="ts_code,trade_date,adj_factor",
        )
        if d_df is None or d_df.empty or a_df is None or a_df.empty:
            continue
        d_df = d_df[d_df["ts_code"].map(is_main_board)]
        a_df = a_df[a_df["ts_code"].map(is_main_board)][["ts_code", "adj_factor"]]
        m = d_df.merge(a_df, on="ts_code", how="inner")
        for col in ("open", "high", "low", "close", "pre_close", "pct_chg", "vol", "amount", "adj_factor"):
            m[col] = pd.to_numeric(m[col], errors="coerce").astype(np.float32)
        add_frames.append(m.dropna(subset=["open", "high", "low", "close", "adj_factor"]))
    if add_frames:
        full_tail_df = (
            pd.concat([full_tail_df, *add_frames], ignore_index=True)
            .drop_duplicates(["trade_date", "ts_code"], keep="last")
        )
        # 原子持久化滚动 85 日尾部缓存，次日零重复拉取
        try:
            keep_df = full_tail_df[full_tail_df["trade_date"].astype(str) >= cache_keep_cutoff].copy()
            keep_df = keep_df.sort_values(["trade_date", "ts_code"]).reset_index(drop=True)
            resolved_cache.parent.mkdir(parents=True, exist_ok=True)
            tmp_cache = resolved_cache.with_suffix(".parquet.tmp")
            keep_df.to_parquet(tmp_cache, index=False)
            os.replace(tmp_cache, resolved_cache)
        except Exception:  # noqa: BLE001 - 缓存落盘失败不阻断当日信号生成
            pass

    tail_df = full_tail_df[full_tail_df["trade_date"].astype(str) >= tail_cutoff].copy()

    # 2. 沪深 300 近期日线
    csi_df = _ts_call(
        pro.index_daily, ts_code="000300.SH", start_date=tds[max(0, len(tds) - 100)], end_date=last_td,
        fields="ts_code,trade_date,open,high,low,close,pre_close,pct_chg,vol,amount",
    )
    if csi_df is None or csi_df.empty:
        csi_df = csi300_df[csi300_df["trade_date"].astype(str) <= last_td].tail(100).copy()

    # 3. 最新日 daily_basic + 6M 前复权收盘（供 V1-E / V1-D）
    db_df = fetch_tushare_paginated(
        pro.daily_basic,
        attempts=3,
        sleep_s=0.1,
        trade_date=last_td,
        fields="ts_code,trade_date,close,pe_ttm,pb,dv_ttm,total_mv",
    )
    last_day_df = tail_df[tail_df["trade_date"].astype(str) == last_td]
    adj_now = dict(zip(last_day_df["ts_code"].astype(str), (last_day_df["close"].astype(float) * last_day_df["adj_factor"].astype(float))))
    amt_map = dict(zip(last_day_df["ts_code"].astype(str), last_day_df["amount"].astype(float)))

    prev_day_df = daily_df[daily_df["trade_date"].astype(str) == prev6m_td]
    if prev_day_df.empty:
        d6 = fetch_tushare_paginated(pro.daily, attempts=3, sleep_s=0.1, trade_date=prev6m_td, fields="ts_code,close")
        a6 = fetch_tushare_paginated(
            pro.adj_factor, attempts=3, sleep_s=0.1, trade_date=prev6m_td, fields="ts_code,adj_factor"
        )
        m6 = d6.merge(a6, on="ts_code", how="inner")
        adj_prev_6m = dict(zip(m6["ts_code"].astype(str), (m6["close"].astype(float) * m6["adj_factor"].astype(float))))
    else:
        adj_prev_6m = dict(zip(prev_day_df["ts_code"].astype(str), (prev_day_df["close"].astype(float) * prev_day_df["adj_factor"].astype(float))))

    return last_td, exec_td, db_df, adj_now, adj_prev_6m, amt_map, tail_df, csi_df


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="导出实验观察轨（V1-E / V1-D / SW-B1 / T1-A）最新前向信号")
    ap.add_argument("--live", action="store_true", help="轻量实时增量模式（自动刷新至 t-1 收盘，零前视）")
    ap.add_argument("--v1-e-holds", default="")
    ap.add_argument("--v1-d-holds", default="")
    ap.add_argument("--t1-a-holds", default="")
    ap.add_argument("--sw-b1-holds", default="")
    ap.add_argument("--out", default=str(SIGNAL_OUT))
    args = ap.parse_args(argv)

    div_snap = pickle.load((OUT_DIR / "dividend_pit_snapshot.pkl").open("rb"))
    r5_snap = pickle.load((OUT_DIR / "r5_pit_supplement.pkl").open("rb"))
    val_snap = pickle.load((OUT_DIR / "value_event_pit_snapshot.pkl").open("rb"))
    daily_df = pd.read_parquet(OUT_DIR / "mainboard_daily_2018_2026.parquet")
    csi300_df = pd.read_parquet(OUT_DIR / "csi300_daily_2018_2026.parquet")

    v1_e_holds = [s.strip() for s in args.v1_e_holds.split(",") if s.strip()]
    v1_d_holds = [s.strip() for s in args.v1_d_holds.split(",") if s.strip()]
    t1_a_holds = [s.strip() for s in args.t1_a_holds.split(",") if s.strip()]
    sw_b1_holds = [s.strip() for s in args.sw_b1_holds.split(",") if s.strip()]

    if args.live:
        sig_d, exec_d, db_df, adj_now, adj_prev_6m, amt_map, tail_df, csi_df = _refresh_live_data(
            div_snap, daily_df, csi300_df
        )
        src_tag = "tushare_live_incremental"
    else:
        latest_mp = div_snap["month_pairs"][-1]
        sig_d = latest_mp["signal_date"]
        exec_d = str(latest_mp.get("exec_date") or sig_d)
        db_df = div_snap["daily_basic"][sig_d]
        d_now = div_snap["daily"][sig_d]
        a_now = div_snap["adj_factor"][sig_d]
        m_now = d_now[["ts_code", "close", "amount"]].merge(a_now[["ts_code", "adj_factor"]], on="ts_code")
        adj_now = dict(zip(m_now["ts_code"].astype(str), (m_now["close"].astype(float) * m_now["adj_factor"].astype(float))))
        amt_map = dict(zip(m_now["ts_code"].astype(str), m_now["amount"].astype(float)))
        prev6_d = div_snap["month_pairs"][max(0, len(div_snap["month_pairs"]) - 7)]["signal_date"]
        m_prev = div_snap["daily"][prev6_d][["ts_code", "close"]].merge(div_snap["adj_factor"][prev6_d][["ts_code", "adj_factor"]], on="ts_code")
        adj_prev_6m = dict(zip(m_prev["ts_code"].astype(str), (m_prev["close"].astype(float) * m_prev["adj_factor"].astype(float))))
        all_tds = sorted(daily_df["trade_date"].astype(str).unique())
        tail_df = daily_df[daily_df["trade_date"].astype(str) >= all_tds[max(0, len(all_tds) - 75)]].copy()
        csi_df = csi300_df.tail(100).copy()
        src_tag = "snapshot_offline"

    payload = build_experimental_signal_payload(
        signal_date=sig_d,
        rebalance_date=exec_d,
        db_df=db_df,
        adj_now=adj_now,
        adj_prev_6m=adj_prev_6m,
        amt_map=amt_map,
        daily_tail_df=tail_df,
        csi300_tail_df=csi_df,
        div_snap=div_snap,
        r5_snap=r5_snap,
        val_snap=val_snap,
        v1_e_holds=v1_e_holds,
        v1_d_holds=v1_d_holds,
        t1_a_holds=t1_a_holds,
        sw_b1_holds=sw_b1_holds,
        source_tag=src_tag,
    )
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    tmp_p = out_p.with_name(out_p.name + ".tmp")
    tmp_p.write_text(text, encoding="utf-8")
    os.replace(tmp_p, out_p)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
