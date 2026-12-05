# -*- coding: utf-8 -*-
"""v6.0 策略验证实验室只读聚合服务（单一真源，供 FastAPI 与飞书 Bot 共同消费）

严格遵循 docs/agents/domain.md 双项目文件契约（零跨项目 Python import）：
- `daily_stock_analysis/output/v6_paper_ledger.json`（四赛道前向纸面验证台账）
- `quant_research/output/cross_asset_v6_latest_signal.json`（B1 跨资产 Score/Vol 信号）
- `quant_research/output/satellite_b_v6_latest_signal.json`（C 主板真高股息 9M 信号）
- `quant_research/output/direction_comparison_2019_2026.json`（六方向同口径 DSR 对比）
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = _PROJECT_ROOT.parent

PAPER_LEDGER_PATH = _PROJECT_ROOT / "output" / "v6_paper_ledger.json"
B1_SIGNAL_PATH = _REPO_ROOT / "quant_research" / "output" / "cross_asset_v6_latest_signal.json"
C_SIGNAL_PATH = _REPO_ROOT / "quant_research" / "output" / "satellite_b_v6_latest_signal.json"
DIRECTION_CMP_PATH = _REPO_ROOT / "quant_research" / "output" / "direction_comparison_2019_2026.json"
WF_AUDIT_PATH = _REPO_ROOT / "quant_research" / "output" / "v6_walk_forward_bootstrap_audit.json"
STRESS_AUDIT_PATH = _REPO_ROOT / "quant_research" / "output" / "v6_stress_audit.json"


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
) -> Dict[str, Any]:
    """聚合 v6.0 纸面成绩单、最新双引擎信号、六方向历史 DSR、WF/Bootstrap 与对抗式压测审计摘要。"""
    ledger = _read_json(paper_ledger_path)
    b1 = _read_json(b1_signal_path)
    c_sig = _read_json(c_signal_path)
    cmp_doc = _read_json(direction_cmp_path)
    wf_audit = _read_json(wf_audit_path)
    stress_audit = _read_json(stress_audit_path)

    paper_summary: Optional[Dict[str, Any]] = None
    if ledger:
        cap = float(ledger.get("initial_capital") or 13000.0)
        marks = ledger.get("marks") or []
        latest = marks[-1] if marks else {}
        navs = latest.get("nav") or {}
        bench_ret = (float(navs.get("BENCH_红利低波512890", cap)) / cap - 1.0) * 100.0 if cap > 0 else 0.0
        sleeves_out = []
        for name, sl in (ledger.get("sleeves") or {}).items():
            nav = float(navs.get(name, sl.get("cash") or cap))
            ret = (nav / cap - 1.0) * 100.0 if cap > 0 else 0.0
            peak = max(float(sl.get("equity_peak") or cap), cap)
            dd = (nav / peak - 1.0) * 100.0 if peak > 0 else 0.0
            sleeves_out.append({
                "name": name,
                "nav": round(nav, 2),
                "return_pct": round(ret, 2),
                "excess_vs_div_pct": round(ret - bench_ret, 2),
                "drawdown_pct": round(dd, 2),
                "trades": len(sl.get("trades") or []),
                "total_fees": round(float(sl.get("total_fees") or 0.0), 2),
                "positions": sl.get("positions") or {},
            })
        # 动态合成 D_50_50_双引擎 前向虚拟曲线（由 B1 与 C 逐日收益等权复合，零额外交易）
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
                if d_nav > d_peak:
                    d_peak = d_nav
                prev_b1, prev_c = cur_b1, cur_c
            d_ret = (d_nav / cap - 1.0) * 100.0 if cap > 0 else 0.0
            d_dd = (d_nav / d_peak - 1.0) * 100.0 if d_peak > 0 else 0.0
            sleeves_out.insert(
                2,
                {
                    "name": "D_50_50_双引擎(合成)",
                    "nav": round(d_nav, 2),
                    "return_pct": round(d_ret, 2),
                    "excess_vs_div_pct": round(d_ret - bench_ret, 2),
                    "drawdown_pct": round(d_dd, 2),
                    "trades": 0,
                    "total_fees": 0.0,
                    "positions": {"50%B1+50%C": {"shares": 0}},
                },
            )
        paper_summary = {
            "start_date": ledger.get("start_date"),
            "latest_date": latest.get("date"),
            "trading_days": len(marks),
            "initial_capital": cap,
            "sleeves": sleeves_out,
        }

    return {
        "paper_tracking": paper_summary,
        "b1_signal": b1,
        "c_signal": c_sig,
        "direction_comparison": cmp_doc,
        "walk_forward_audit": wf_audit,
        "stress_audit": stress_audit,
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
                f"{s}×{int(p.get('shares') or 0)}" for s, p in (sl.get("positions") or {}).items()
            ) or "空仓"
            lines.append(
                f"- {sl['name']}：¥{sl['nav']:,.2f}（{sl['return_pct']:+.2f}% ｜ 超额红利 {sl['excess_vs_div_pct']:+.2f}%）｜ {holds}"
            )
    else:
        lines.append("前向纸面：尚未建账（运行 scripts/run_v6_daily_1430.py --paper-ledger 初始化）。")

    b1 = snapshot.get("b1_signal")
    if b1:
        sel = ", ".join(b1.get("selected") or []) or "空仓防守"
        blk = b1.get("blocked_high_premium") or []
        blk_s = f"；自动拦截高溢价 {len(blk)} 只" if blk else ""
        lines.append(f"\nB1 跨资产(Score/Vol) [{b1.get('data_as_of')}]：{sel}{blk_s}")

    c_sig = snapshot.get("c_signal")
    if c_sig:
        dets = c_sig.get("selected_details") or []
        sel_parts = []
        for d in dets:
            ind = f"/{d['industry']}" if d.get("industry") else ""
            sel_parts.append(f"{d.get('name')}({d.get('symbol')}{ind}, 股息{d.get('dv_ttm_pct')}%)")
        sel_s = "、".join(sel_parts) or "空仓"
        lines.append(f"C 主板真高股息9M [{c_sig.get('rebalance_ym')}]：{sel_s}")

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
