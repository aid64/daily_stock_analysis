# -*- coding: utf-8 -*-
"""v6.0 策略验证实验室只读聚合服务（单一真源，供 FastAPI 与飞书 Bot 共同消费）

严格遵循 docs/agents/domain.md 双项目文件契约（零跨项目 Python import）：
- `daily_stock_analysis/output/v6_paper_ledger.json`（R0–R5 八实测赛道前向纸面验证台账，叠加合成双引擎共九条曲线）
- `quant_research/output/cross_asset_v6_latest_signal.json`（B1 跨资产 Score/Vol 信号）
- `quant_research/output/satellite_b_v6_latest_signal.json`（C 主板真高股息 9M 信号）
- `quant_research/output/direction_comparison_2019_2026.json`（六方向同口径 DSR 对比）
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from src.services.event_arbitrage_monitor import is_noise_announcement_title

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_LEGACY_POSTCLOSE_FILL_DATES: tuple[str, ...] = ("2026-12-04", "2026-12-09")
_REPO_ROOT = _PROJECT_ROOT.parent

PAPER_LEDGER_PATH = _PROJECT_ROOT / "output" / "v6_paper_ledger.json"
EVENT_ARBITRAGE_STATE_PATH = _PROJECT_ROOT / "data" / "cache" / "event_arbitrage_state.json"
B1_SIGNAL_PATH = _REPO_ROOT / "quant_research" / "output" / "cross_asset_v6_latest_signal.json"
C_SIGNAL_PATH = _REPO_ROOT / "quant_research" / "output" / "satellite_b_v6_latest_signal.json"
DIRECTION_CMP_PATH = _REPO_ROOT / "quant_research" / "output" / "direction_comparison_2019_2026.json"
WF_AUDIT_PATH = _REPO_ROOT / "quant_research" / "output" / "v6_walk_forward_bootstrap_audit.json"
STRESS_AUDIT_PATH = _REPO_ROOT / "quant_research" / "output" / "v6_stress_audit.json"
RISK_SPECTRUM_AUDIT_PATH = _REPO_ROOT / "quant_research" / "output" / "risk_spectrum_audit_2019_2026.json"
EXPERIMENTAL_LEDGER_PATH = _PROJECT_ROOT / "output" / "v6_experimental_ledger.json"
EXPERIMENTAL_SIGNAL_PATH = _REPO_ROOT / "quant_research" / "output" / "experimental_stock_latest_signal.json"
EXPERIMENTAL_AUDIT_PATH = _REPO_ROOT / "quant_research" / "output" / "experimental_stock_audit_2019_2026.json"

SLEEVE_RISK_TIERS: Dict[str, str] = {
    "R1_保守固收+_债红金": "R1 保守",
    "E_真13k双仓_B1+C低价": "R2 稳健",
    "D_50_50_双引擎(合成)": "R2 稳健",
    "B1_跨资产ETF_VolAdj": "R3 进取",
    "C_主板真高股息9M_Top2": "R3 进取",
    "R4_激进进攻ETF(对照)": "R4 激进对照",
    "R5_激进高息单吊_Top1": "R5 激进个股",
    "BENCH_红利低波512890": "R0 基准",
    "BENCH_沪深300_510300": "R0 基准",
}

SLEEVE_DISPLAY_ORDER: Dict[str, int] = {
    name: idx for idx, name in enumerate(SLEEVE_RISK_TIERS.keys())
}

# v6.0 影子期前向晋级与风控熔断门禁（与 AGENTS.md 3–6 个月前向纪律及 AutostopConfig 默认 20% 对齐）
FORWARD_MIN_TRADING_DAYS = 60
FORWARD_TARGET_TRADING_DAYS = 120
FORWARD_KILL_DRAWDOWN_PCT = -20.0
FORWARD_UNDERPERFORM_KILL_PCT = -10.0
_GATE_TRACKED_SLEEVES = (
    "E_真13k双仓_B1+C低价",
    "B1_跨资产ETF_VolAdj",
    "C_主板真高股息9M_Top2",
)

R1_TARGET_WEIGHTS: Dict[str, float] = {
    "511220.SH": 0.50,
    "512890.SH": 0.25,
    "518880.SH": 0.25,
}
R1_DRIFT_THRESHOLD_PCT = 8.0

_TIER_RISK_ENVELOPES: tuple[tuple[str, float, str], ...] = (
    ("R1_保守固收+_债红金", -12.0, "shadow"),
    ("E_真13k双仓_B1+C低价", -20.0, "core_shadow"),
    ("B1_跨资产ETF_VolAdj", -20.0, "shadow"),
    ("C_主板真高股息9M_Top2", -20.0, "shadow"),
    ("R4_激进进攻ETF(对照)", -40.0, "control_only"),
    ("R5_激进高息单吊_Top1", -35.0, "shadow"),
)


def evaluate_r1_drift_status(ledger: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """只读计算 R1 固收+（50% 城投债 / 25% 红利低波 / 25% 黄金）当前实盘纸面权重与 8% 再平衡阈值距离。"""
    if not isinstance(ledger, dict):
        return None
    sl = (ledger.get("sleeves") or {}).get("R1_保守固收+_债红金")
    if not isinstance(sl, dict):
        return None
    positions = sl.get("positions") or {}
    if not positions:
        return None
    cash = float(sl.get("cash") or 0.0)
    asset_vals: Dict[str, float] = {}
    for sym in R1_TARGET_WEIGHTS:
        pos = positions.get(sym) or {}
        shares = int(pos.get("shares") or 0)
        px = float(pos.get("last_price") or pos.get("avg_cost") or 0.0)
        asset_vals[sym] = max(0.0, shares * px)
    total_nav = cash + sum(asset_vals.values())
    if total_nav <= 0:
        return None
    weights_out: Dict[str, Dict[str, float]] = {}
    max_drift = 0.0
    max_drift_sym = ""
    for sym, target_w in R1_TARGET_WEIGHTS.items():
        cur_w_pct = (asset_vals[sym] / total_nav) * 100.0
        target_pct = target_w * 100.0
        drift_pct = cur_w_pct - target_pct
        if abs(drift_pct) >= abs(max_drift):
            max_drift = drift_pct
            max_drift_sym = sym
        weights_out[sym] = {
            "current_pct": round(cur_w_pct, 2),
            "target_pct": round(target_pct, 1),
            "drift_pct": round(drift_pct, 2),
        }
    return {
        "nav": round(total_nav, 2),
        "cash_pct": round((cash / total_nav) * 100.0, 2),
        "weights": weights_out,
        "max_drift_pct": round(abs(max_drift), 2),
        "max_drift_symbol": max_drift_sym,
        "drift_threshold_pct": R1_DRIFT_THRESHOLD_PCT,
        "rebalance_due": abs(max_drift) > R1_DRIFT_THRESHOLD_PCT,
    }


def evaluate_tier_risk_monitors(paper_summary: Optional[Dict[str, Any]]) -> list[Dict[str, Any]]:
    """按各风险档位校准后的历史回撤包络生成只读风险水位监测（不改变核心 3 赛道晋级熔断门禁）。"""
    if not isinstance(paper_summary, dict):
        return []
    by_name = {
        str(sl.get("name")): sl
        for sl in (paper_summary.get("sleeves") or [])
        if isinstance(sl, dict) and sl.get("name")
    }
    monitors: list[Dict[str, Any]] = []
    for name, envelope_pct, role in _TIER_RISK_ENVELOPES:
        sl = by_name.get(name)
        if sl is None:
            continue
        dd = float(sl.get("drawdown_pct") or 0.0)
        util = min(200.0, max(0.0, (abs(min(0.0, dd)) / abs(envelope_pct)) * 100.0))
        if dd <= envelope_pct:
            status = "BREACH"
        elif util >= 70.0:
            status = "WARN"
        else:
            status = "OK"
        monitors.append({
            "name": name,
            "risk_tier": SLEEVE_RISK_TIERS.get(name, "未分级"),
            "role": role,
            "drawdown_pct": round(dd, 2),
            "envelope_pct": envelope_pct,
            "utilization_pct": round(util, 1),
            "status": status,
        })
    return monitors


def evaluate_v6_forward_gate(paper_summary: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """根据前向纸面台账确定性评估 shadow → active 观察进度与熔断红线。"""
    if not isinstance(paper_summary, dict):
        return None
    trading_days = int(paper_summary.get("trading_days") or 0)
    sleeves_by_name = {
        str(sl.get("name")): sl
        for sl in (paper_summary.get("sleeves") or [])
        if isinstance(sl, dict) and sl.get("name")
    }
    tracked = [sleeves_by_name[n] for n in _GATE_TRACKED_SLEEVES if n in sleeves_by_name]
    if not tracked:
        return None

    primary = sleeves_by_name.get("E_真13k双仓_B1+C低价") or tracked[0]
    worst_dd = min(float(sl.get("drawdown_pct") or 0.0) for sl in tracked)
    breached = []
    for sl in tracked:
        name = str(sl.get("name"))
        dd = float(sl.get("drawdown_pct") or 0.0)
        ex = float(sl.get("excess_vs_div_pct") or 0.0)
        if dd <= FORWARD_KILL_DRAWDOWN_PCT:
            breached.append({
                "name": name,
                "reason": f"回撤 {dd:.2f}% 触及 {FORWARD_KILL_DRAWDOWN_PCT:.0f}% 熔断红线",
            })
        elif trading_days >= FORWARD_MIN_TRADING_DAYS and ex <= FORWARD_UNDERPERFORM_KILL_PCT:
            breached.append({
                "name": name,
                "reason": f"满 {trading_days} 日跑输红利低波 {ex:+.2f}%（低于 {FORWARD_UNDERPERFORM_KILL_PCT:+.0f}% 淘汰线）",
            })

    primary_ex = float(primary.get("excess_vs_div_pct") or 0.0)
    primary_ret = float(primary.get("return_pct") or 0.0)
    primary_dd = float(primary.get("drawdown_pct") or 0.0)
    progress_pct = round(min(100.0, (trading_days / float(FORWARD_MIN_TRADING_DAYS)) * 100.0), 1)

    if breached:
        status = "KILL_ALERT"
        status_label = "触发风控熔断红线"
        summary = "；".join(f"{b['name']}（{b['reason']}）" for b in breached)
    elif trading_days >= FORWARD_MIN_TRADING_DAYS and primary_ex >= 0.0:
        status = "READY_FOR_REVIEW"
        status_label = "满观察期 · 可评审晋级"
        summary = (
            f"已累计 {trading_days} 交易日（≥{FORWARD_MIN_TRADING_DAYS} 日），主赛道 {primary['name']} "
            f"累计 {primary_ret:+.2f}%（超额红利 {primary_ex:+.2f}%），未触及 {FORWARD_KILL_DRAWDOWN_PCT:.0f}% 回撤红线，"
            "可人工评审是否由 shadow 晋级小仓实盘。"
        )
    else:
        status = "OBSERVING"
        status_label = "影子期静默观察中"
        rem = max(0, FORWARD_MIN_TRADING_DAYS - trading_days)
        summary = (
            f"已累计 {trading_days}/{FORWARD_MIN_TRADING_DAYS} 交易日（距最低 3 个月观察期还差 {rem} 日，"
            f"当前最深回撤 {worst_dd:.2f}%，距 {FORWARD_KILL_DRAWDOWN_PCT:.0f}% 熔断线安全）。"
        )

    return {
        "status": status,
        "status_label": status_label,
        "trading_days": trading_days,
        "min_days": FORWARD_MIN_TRADING_DAYS,
        "target_days": FORWARD_TARGET_TRADING_DAYS,
        "progress_pct": progress_pct,
        "drawdown_kill_threshold_pct": FORWARD_KILL_DRAWDOWN_PCT,
        "underperform_kill_pct": FORWARD_UNDERPERFORM_KILL_PCT,
        "primary_sleeve": str(primary.get("name")),
        "primary_return_pct": round(primary_ret, 2),
        "primary_excess_vs_div_pct": round(primary_ex, 2),
        "primary_drawdown_pct": round(primary_dd, 2),
        "worst_tracked_drawdown_pct": round(worst_dd, 2),
        "breached_sleeves": breached,
        "summary": summary,
    }


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def load_v6_lab_snapshot(
    *,
    paper_ledger_path: Path = PAPER_LEDGER_PATH,
    b1_signal_path: Path = B1_SIGNAL_PATH,
    c_signal_path: Path = C_SIGNAL_PATH,
    direction_cmp_path: Path = DIRECTION_CMP_PATH,
    wf_audit_path: Path = WF_AUDIT_PATH,
    stress_audit_path: Path = STRESS_AUDIT_PATH,
    risk_spectrum_audit_path: Path = RISK_SPECTRUM_AUDIT_PATH,
    event_arbitrage_state_path: Path = EVENT_ARBITRAGE_STATE_PATH,
    experimental_ledger_path: Path = EXPERIMENTAL_LEDGER_PATH,
    experimental_signal_path: Path = EXPERIMENTAL_SIGNAL_PATH,
    experimental_audit_path: Path = EXPERIMENTAL_AUDIT_PATH,
) -> Dict[str, Any]:
    """聚合 v6.0 纸面成绩单、最新双引擎信号、卫星 A 硬事件雷达、多风险档位与 DSR/WF/压测审计摘要。"""
    ledger = _read_json(paper_ledger_path)
    b1 = _read_json(b1_signal_path)
    c_sig = _read_json(c_signal_path)
    cmp_doc = _read_json(direction_cmp_path)
    wf_audit = _read_json(wf_audit_path)
    stress_audit = _read_json(stress_audit_path)
    risk_spectrum_audit = _read_json(risk_spectrum_audit_path)
    event_state = _read_json(event_arbitrage_state_path)
    exp_ledger = _read_json(experimental_ledger_path)
    exp_signal = _read_json(experimental_signal_path)
    exp_audit = _read_json(experimental_audit_path)

    paper_summary: Optional[Dict[str, Any]] = None
    if ledger:
        cap = float(ledger.get("initial_capital") or 13000.0)
        marks = ledger.get("marks") or []
        latest = marks[-1] if marks else {}
        navs = latest.get("nav") or {}
        latest_bench_nav = float(navs.get("BENCH_红利低波512890", cap))
        bench_ret = (latest_bench_nav / cap - 1.0) * 100.0 if cap > 0 else 0.0
        sleeves_out = []
        for name, sl in (ledger.get("sleeves") or {}).items():
            nav = float(navs.get(name, sl.get("cash") or cap))
            ret = (nav / cap - 1.0) * 100.0 if cap > 0 else 0.0
            peak = max(float(sl.get("equity_peak") or cap), cap)
            dd = (nav / peak - 1.0) * 100.0 if peak > 0 else 0.0
            first_idx = next(
                (i for i, m in enumerate(marks) if name in (m.get("nav") or {})),
                0,
            )
            since_date = (
                str(marks[first_idx].get("date") or ledger.get("start_date") or "")
                if marks
                else str(ledger.get("start_date") or "")
            )
            if first_idx > 0 and marks:
                bench_base = float((marks[first_idx].get("nav") or {}).get("BENCH_红利低波512890") or cap)
                aligned_bench_ret = (latest_bench_nav / bench_base - 1.0) * 100.0 if bench_base > 0 else bench_ret
            else:
                aligned_bench_ret = bench_ret
            sleeves_out.append({
                "name": name,
                "risk_tier": SLEEVE_RISK_TIERS.get(name, "未分级"),
                "since_date": since_date,
                "nav": round(nav, 2),
                "return_pct": round(ret, 2),
                "excess_vs_div_pct": round(ret - aligned_bench_ret, 2),
                "drawdown_pct": round(dd, 2),
                "trades": len(sl.get("trades") or []),
                "total_fees": round(float(sl.get("total_fees") or 0.0), 2),
                "positions": sl.get("positions") or {},
            })
        # 动态合成 D_50_50_双引擎 前向虚拟曲线（由 B1 与 C 逐日收益等权复合，零额外交易）
        d_series_nav: Dict[str, float] = {}
        if marks and "B1_跨资产ETF_VolAdj" in (ledger.get("sleeves") or {}) and "C_主板真高股息9M_Top2" in (ledger.get("sleeves") or {}):
            d_nav = cap
            d_peak = cap
            prev_b1 = cap
            prev_c = cap
            for m in marks:
                m_nav = m.get("nav") or {}
                cur_b1 = float(m_nav.get("B1_跨资产ETF_VolAdj", prev_b1))
                cur_c = float(m_nav.get("C_主板真高股息9M_Top2", prev_c))
                r_b1 = (cur_b1 / prev_b1 - 1.0) if prev_b1 > 0 else 0.0
                r_c = (cur_c / prev_c - 1.0) if prev_c > 0 else 0.0
                d_nav *= 1.0 + 0.5 * r_b1 + 0.5 * r_c
                if m.get("date"):
                    d_series_nav[str(m["date"])] = round(d_nav, 2)
                if d_nav > d_peak:
                    d_peak = d_nav
                prev_b1, prev_c = cur_b1, cur_c
            d_ret = (d_nav / cap - 1.0) * 100.0 if cap > 0 else 0.0
            d_dd = (d_nav / d_peak - 1.0) * 100.0 if d_peak > 0 else 0.0
            sleeves_out.insert(
                2,
                {
                    "name": "D_50_50_双引擎(合成)",
                    "risk_tier": SLEEVE_RISK_TIERS["D_50_50_双引擎(合成)"],
                    "since_date": str(marks[0].get("date") or ledger.get("start_date") or ""),
                    "nav": round(d_nav, 2),
                    "return_pct": round(d_ret, 2),
                    "excess_vs_div_pct": round(d_ret - bench_ret, 2),
                    "drawdown_pct": round(d_dd, 2),
                    "trades": 0,
                    "total_fees": 0.0,
                    "positions": {"50%B1+50%C": {"shares": 0}},
                },
            )
        sleeves_out.sort(key=lambda s: (SLEEVE_DISPLAY_ORDER.get(str(s.get("name")), 99), str(s.get("name"))))

        marks_series = []
        for m in marks[-180:]:
            m_date = str(m.get("date") or "")
            m_nav = m.get("nav") or {}
            rets: Dict[str, float] = {}
            for sl_name, raw_v in m_nav.items():
                try:
                    val = float(raw_v)
                except (TypeError, ValueError):
                    continue
                if cap > 0:
                    rets[str(sl_name)] = round((val / cap - 1.0) * 100.0, 2)
            if m_date in d_series_nav and cap > 0:
                rets["D_50_50_双引擎(合成)"] = round((d_series_nav[m_date] / cap - 1.0) * 100.0, 2)
            if m_date:
                marks_series.append({"date": m_date, "returns_pct": rets})

        recent_trades = []
        for sl_name, sl in (ledger.get("sleeves") or {}).items():
            for tr in (sl.get("trades") or []):
                if not isinstance(tr, dict):
                    continue
                recent_trades.append({
                    "sleeve": str(sl_name),
                    "date": str(tr.get("date") or ""),
                    "side": str(tr.get("side") or ""),
                    "symbol": str(tr.get("symbol") or ""),
                    "shares": int(tr.get("shares") or 0),
                    "price": round(float(tr.get("price") or 0.0), 4),
                    "fee": round(float(tr.get("fee") or 0.0), 2),
                })
        recent_trades.sort(key=lambda r: (r["date"], r["sleeve"], r["symbol"]), reverse=True)

        # 只读识别早于 2026-12-10 防前视护栏上线前的历史盘后同日补单标记（不篡改原始账本）
        legacy_postclose_dates = [
            str(m.get("date"))
            for m in marks
            if str(m.get("date") or "") in _LEGACY_POSTCLOSE_FILL_DATES
            and not m.get("same_bar_deferred")
            and not m.get("mark_only")
        ]
        clean_window: Optional[Dict[str, Any]] = None
        if legacy_postclose_dates and len(marks) >= 2:
            last_legacy = max(legacy_postclose_dates)
            base_idx = next(
                (i for i, m in enumerate(marks) if str(m.get("date") or "") > last_legacy),
                None,
            )
            if base_idx is not None and base_idx < len(marks) - 1:
                base_mark = marks[base_idx]
                base_date = str(base_mark.get("date") or "")
                base_navs = base_mark.get("nav") or {}
                clean_rets: Dict[str, float] = {}
                for sl_name, raw_end in navs.items():
                    if sl_name not in base_navs:
                        continue
                    try:
                        b_val = float(base_navs[sl_name])
                        e_val = float(raw_end)
                    except (TypeError, ValueError):
                        continue
                    if b_val > 0:
                        clean_rets[str(sl_name)] = round((e_val / b_val - 1.0) * 100.0, 2)
                latest_d_key = str(latest.get("date") or "")
                if base_date in d_series_nav and latest_d_key in d_series_nav and d_series_nav[base_date] > 0:
                    clean_rets["D_50_50_双引擎(合成)"] = round(
                        (d_series_nav[latest_d_key] / d_series_nav[base_date] - 1.0) * 100.0,
                        2,
                    )
                clean_window = {
                    "base_date": base_date,
                    "latest_date": latest_d_key,
                    "trading_days": len(marks) - base_idx,
                    "legacy_postclose_fill_dates": legacy_postclose_dates,
                    "returns_pct": clean_rets,
                }

        paper_summary = {
            "start_date": ledger.get("start_date"),
            "latest_date": latest.get("date"),
            "trading_days": len(marks),
            "initial_capital": cap,
            "legacy_postclose_fill_dates": legacy_postclose_dates,
            "clean_window": clean_window,
            "sleeves": sleeves_out,
            "marks_series": marks_series,
            "recent_trades": recent_trades[:20],
        }

    satellite_a_summary: Dict[str, Any] = {
        "state_available": False,
        "last_scan_at": None,
        "seen_count": 0,
        "total_recent": 0,
        "main_board_count": 0,
        "arbitrage_count": 0,
        "events": [],
    }
    if event_state:
        raw_seen = event_state.get("seen") if isinstance(event_state.get("seen"), dict) else {}
        raw_recent = event_state.get("recent_events") if isinstance(event_state.get("recent_events"), list) else []
        cleaned_events = [
            dict(e) for e in raw_recent
            if isinstance(e, dict) and not is_noise_announcement_title(str(e.get("title") or ""))
        ]
        satellite_a_summary = {
            "state_available": True,
            "last_scan_at": event_state.get("last_scan_at"),
            "seen_count": len(raw_seen),
            "total_recent": len(cleaned_events),
            "main_board_count": sum(1 for e in cleaned_events if e.get("main_board_eligible") is True),
            "arbitrage_count": sum(1 for e in cleaned_events if e.get("signal_class") == "arbitrage"),
            "events": cleaned_events[:10],
        }

    exp_lab_summary: Optional[Dict[str, Any]] = None
    if exp_ledger or exp_signal:
        exp_sleeves_out = []
        exp_cap = float((exp_ledger or {}).get("initial_capital") or 13000.0)
        exp_marks = (exp_ledger or {}).get("marks") or []
        exp_latest = exp_marks[-1] if exp_marks else {}
        exp_navs = exp_latest.get("nav") or {}
        for sl_name, sl in ((exp_ledger or {}).get("sleeves") or {}).items():
            nav = float(exp_navs.get(sl_name, sl.get("cash", exp_cap)))
            ret = (nav / exp_cap - 1.0) * 100.0 if exp_cap > 0 else 0.0
            peak = max(float(sl.get("equity_peak") or exp_cap), exp_cap)
            dd = (nav / peak - 1.0) * 100.0 if peak > 0 else 0.0
            exp_sleeves_out.append({
                "name": str(sl_name),
                "role": str(sl.get("role") or "experimental"),
                "nav": round(nav, 2),
                "return_pct": round(ret, 2),
                "drawdown_pct": round(dd, 2),
                "trades": len(sl.get("trades") or []),
                "total_fees": round(float(sl.get("total_fees") or 0.0), 2),
                "positions": sl.get("positions") or {},
                "attribution_counts": sl.get("attribution_counts") or {},
            })
        exp_lab_summary = {
            "isolated_from_core_gate": True,
            "start_date": (exp_ledger or {}).get("start_date"),
            "latest_date": exp_latest.get("date"),
            "trading_days": len(exp_marks),
            "initial_capital": exp_cap,
            "sleeves": exp_sleeves_out,
            "signal": exp_signal,
            "audit_available": bool(exp_audit),
        }

    return {
        "paper_tracking": paper_summary,
        "forward_gate": evaluate_v6_forward_gate(paper_summary),
        "r1_drift_status": evaluate_r1_drift_status(ledger),
        "tier_risk_monitors": evaluate_tier_risk_monitors(paper_summary),
        "b1_signal": b1,
        "c_signal": c_sig,
        "satellite_a_events": satellite_a_summary,
        "experimental_lab": exp_lab_summary,
        "direction_comparison": cmp_doc,
        "walk_forward_audit": wf_audit,
        "stress_audit": stress_audit,
        "risk_spectrum_audit": risk_spectrum_audit,
    }


def render_v6_lab_text(snapshot: Dict[str, Any]) -> str:
    """将 v6.0 验证实验室快照渲染为适合飞书/CLI 快速审阅的高信噪比摘要。"""
    lines = ["【v6.0 策略验证实验室 · 前向纸面与方向对比】"]
    paper = snapshot.get("paper_tracking")
    if paper:
        lines.append(
            f"前向纸面（{paper.get('start_date')} → {paper.get('latest_date') or '待建账'}，"
            f"共 {paper.get('trading_days', 0)} 交易日，每赛道 ¥{paper.get('initial_capital', 13000):,.0f}）："
        )
        for sl in paper.get("sleeves") or []:
            holds = ", ".join(
                f"{s}×{int(p.get('shares') or 0)}" if int(p.get("shares") or 0) > 0 else str(s)
                for s, p in (sl.get("positions") or {}).items()
            ) or "空仓"
            tier_tag = f"[{sl['risk_tier']}] " if sl.get("risk_tier") else ""
            lines.append(
                f"- {tier_tag}{sl['name']}：¥{sl['nav']:,.2f}（{sl['return_pct']:+.2f}% ｜ 超额红利 {sl['excess_vs_div_pct']:+.2f}%）｜ {holds}"
            )
        cw = paper.get("clean_window")
        if isinstance(cw, dict) and isinstance(cw.get("returns_pct"), dict):
            cr = cw["returns_pct"]
            cw_parts = [
                f"{short} {cr[full]:+.2f}%"
                for short, full in (
                    ("E", "E_真13k双仓_B1+C低价"),
                    ("D", "D_50_50_双引擎(合成)"),
                    ("B1", "B1_跨资产ETF_VolAdj"),
                    ("C", "C_主板真高股息9M_Top2"),
                    ("R1", "R1_保守固收+_债红金"),
                    ("红利512890", "BENCH_红利低波512890"),
                )
                if full in cr
            ]
            if cw_parts:
                lines.append(
                    f"同起跑线零前视窗口（{cw.get('base_date')} → {cw.get('latest_date')}，"
                    f"剔除护栏前 {len(cw.get('legacy_postclose_fill_dates') or [])} 次盘后补单）："
                    + " ｜ ".join(cw_parts)
                )
        gate = snapshot.get("forward_gate")
        if isinstance(gate, dict):
            lines.append(f"晋级门禁 [{gate.get('status_label')}]：{gate.get('summary')}")
        r1_drift = snapshot.get("r1_drift_status")
        if isinstance(r1_drift, dict):
            due_tag = "⚠ 触发再平衡" if r1_drift.get("rebalance_due") else "无需调仓"
            lines.append(
                f"R1 固收+ 权重偏离：最大偏离 {r1_drift.get('max_drift_pct', 0):.2f}%（{r1_drift.get('max_drift_symbol')} / 阈值 {r1_drift.get('drift_threshold_pct', 8.0):.0f}%，{due_tag}）"
            )
    else:
        lines.append("前向纸面：尚未建账（运行 scripts/run_v6_daily_1430.py --paper-ledger 初始化）。")

    b1 = snapshot.get("b1_signal")
    if b1:
        sel = ", ".join(b1.get("selected") or []) or "空仓防守"
        blk = b1.get("blocked_high_premium") or []
        blk_crash = b1.get("blocked_intraday_crash") or []
        blk_s = f"；自动拦截高溢价 {len(blk)} 只" if blk else ""
        crash_s = f"；拦截盘中急跌 {len(blk_crash)} 只" if blk_crash else ""
        lines.append(f"\nB1 跨资产(Score/Vol) [{b1.get('data_as_of')}]：{sel}{blk_s}{crash_s}")
        r4_sig = b1.get("r4_aggressive_signal")
        if isinstance(r4_sig, dict):
            r4_sel = ", ".join(r4_sig.get("selected") or []) or "空仓防守"
            r4_blk = r4_sig.get("blocked_high_premium") or []
            r4_crash = r4_sig.get("blocked_intraday_crash") or []
            r4_notes = ""
            if r4_blk:
                r4_notes += f"；拦截高溢价 {len(r4_blk)} 只"
            if r4_crash:
                r4_notes += f"；拦截急跌 {len(r4_crash)} 只"
            lines.append(f"R4 激进进攻ETF(对照) [{r4_sig.get('data_as_of') or b1.get('data_as_of')}]：{r4_sel}{r4_notes}")

    c_sig = snapshot.get("c_signal")
    if c_sig:
        dets = c_sig.get("selected_details") or []
        sel_parts = []
        for d in dets:
            ind = f"/{d['industry']}" if d.get("industry") else ""
            sel_parts.append(f"{d.get('name')}({d.get('symbol')}{ind}, 股息{d.get('dv_ttm_pct')}%)")
        sel_s = "、".join(sel_parts) or "空仓"
        lines.append(f"C 主板真高股息9M [{c_sig.get('rebalance_ym')}]：{sel_s}")
        if dets:
            top1 = dets[0]
            lines.append(
                f"R5-E 激进高息单吊 Top-1 [{c_sig.get('rebalance_ym')}]：{top1.get('name')}({top1.get('symbol')}, 股息{top1.get('dv_ttm_pct')}%)"
            )

    sat_a = snapshot.get("satellite_a_events")
    if isinstance(sat_a, dict) and sat_a.get("state_available"):
        ev_list = sat_a.get("events") or []
        if ev_list:
            top_parts = []
            seen_ev_keys = set()
            for ev in ev_list:
                ev_key = (str(ev.get("code") or ""), str(ev.get("keyword") or ""))
                if ev_key in seen_ev_keys:
                    continue
                seen_ev_keys.add(ev_key)
                board = "主板" if ev.get("main_board_eligible") else "非主板"
                spread = ev.get("spread_pct")
                spread_s = f" {spread:+.1f}%" if isinstance(spread, (int, float)) else ""
                top_parts.append(f"{ev.get('name')}({ev.get('code')}/{board}/{ev.get('keyword')}{spread_s})")
                if len(top_parts) >= 3:
                    break
            lines.append(
                f"卫星 A 硬事件雷达（近14日 {sat_a.get('total_recent', 0)} 条，主板可参与 {sat_a.get('main_board_count', 0)} 条）："
                + "、".join(top_parts)
            )
        else:
            lines.append(
                f"卫星 A 硬事件雷达：近 14 日暂未捕获新公告（去重池 {sat_a.get('seen_count', 0)} 条，后台静默扫描中）"
            )

    exp_lab = snapshot.get("experimental_lab")
    if isinstance(exp_lab, dict) and exp_lab.get("sleeves"):
        lines.append(
            f"\n实验观察轨（纯个股独立对照，不入核心门禁 ｜ 共 {exp_lab.get('trading_days', 0)} 日）："
        )
        for sl in exp_lab.get("sleeves") or []:
            holds = ", ".join(
                f"{s}×{int(p.get('shares') or 0)}"
                for s, p in (sl.get("positions") or {}).items()
                if int(p.get("shares") or 0) > 0
            ) or "空仓"
            attr = sl.get("attribution_counts") or {}
            attr_s = (
                " ｜ 归因:" + ",".join(f"{k}={v}" for k, v in sorted(attr.items()))
                if attr else ""
            )
            lines.append(
                f"- [{sl.get('role')}] {sl['name']}：¥{sl['nav']:,.2f}（{sl['return_pct']:+.2f}% / 回撤 {sl['drawdown_pct']:.2f}%）｜ {holds}{attr_s}"
            )
        exp_sig_blk = exp_lab.get("signal") or {}
        sw_blk = exp_sig_blk.get("sw_b1") if isinstance(exp_sig_blk, dict) else None
        if isinstance(sw_blk, dict) and isinstance(sw_blk.get("breadth_ma20_pct"), (int, float)):
            sw_state = "极恐慌开闸抄底" if sw_blk.get("panic_open") else (
                "宽度修复离场区" if sw_blk.get("breadth_recovered") else "常态休眠空仓"
            )
            lines.append(
                f"主板市场宽度温度 [{exp_sig_blk.get('data_as_of') or '-'}]：{sw_blk['breadth_ma20_pct']:.1f}% 站上 MA20"
                f"（<12% 触发 / 安全池 {sw_blk.get('safe_pool_size', 0)} 只 · {sw_state}）"
            )

    cmp_doc = snapshot.get("direction_comparison")
    if cmp_doc and isinstance(cmp_doc.get("strategies"), dict):
        lines.append(f"\n8年同口径核心标杆（2019–2026，DSR N={cmp_doc.get('dsr_n_trials', '?')}）：")
        for key in (
            "基准2: 红利低波ETF持有",
            "方向B1: 跨资产ETF(Score/Vol Top1)",
            "方向C3: 主板真高股息+9M(流动性≥5千万)",
            "方向D: 50%跨资产B1 + 50%高股息C3",
        ):
            row = cmp_doc["strategies"].get(key)
            if row:
                lines.append(
                    f"- {key}：CAGR {row['cagr_pct']:+.1f}% / MDD {row['mdd_pct']:+.1f}% / "
                    f"Sharpe {row['sharpe']:+.2f} / DSR {row.get('dsr_prob', 0):.2f}"
                )
    stress = snapshot.get("stress_audit")
    split_13k = (stress or {}).get("true_13k_single_account_split") if isinstance(stress, dict) else None
    if isinstance(split_13k, dict) and isinstance(split_13k.get("split_13k_6500b1_6500c_top2_px28"), dict):
        sp = split_13k["split_13k_6500b1_6500c_top2_px28"]
        lines.append(
            f"- 真实¥13k双仓(6.5k B1+6.5k C Top2≤28元)：CAGR {sp['cagr_pct']:+.1f}% / "
            f"MDD {sp['mdd_pct']:+.1f}% / Sharpe {sp['sharpe']:+.2f}"
        )
    return "\n".join(lines)
