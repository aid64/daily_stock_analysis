# -*- coding: utf-8 -*-
"""v6.0 strategy_intake_verdict_v1 裁决报告生产端（quant → dsa 正式准入桥）

职责：
- 只做「锁定证据搬运 + SHA-256 完整性封装」，不做临场判断；
- 读取 `direction_comparison_2019_2026.json`、`v6_walk_forward_bootstrap_audit.json`、
  `v6_stress_audit.json` 与底层快照文件，生成符合 `strategy_intake_verdict_v1` schema 的
  正式裁决报告至 `quant_research/output/strategy_intake/`；
- 对通过严格样本外与对抗压测的 B1（跨资产 ETF Score/Vol）与 C3（主板真高股息+9M 单行业≤1），
  签发 `verdict="promote"` + `promotion_cap="shadow"`（机器强制上限为影子前向验证，未满 3–6 个月
  独立前向纸面证据前严禁跃迁至 active 实盘）；
- 对已证伪/跑输红利低波标杆的旧 17 池慢动量 ETF (`etf_momentum`) 与防雷后高 YTM 转债
  (`cb_ytm_floor`)，签发 `verdict="reject"` 正式入册机器注册表。
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

_QR_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR_DEFAULT = _QR_ROOT / "output" / "strategy_intake"
CMP_JSON = _QR_ROOT / "output" / "direction_comparison_2019_2026.json"
WF_JSON = _QR_ROOT / "output" / "v6_walk_forward_bootstrap_audit.json"
STRESS_JSON = _QR_ROOT / "output" / "v6_stress_audit.json"
RISK_SPECTRUM_JSON = _QR_ROOT / "output" / "risk_spectrum_audit_2019_2026.json"
ETF_SNAP = _QR_ROOT / "output" / "feeds_snapshot_v6.pkl"
DIV_SNAP = _QR_ROOT / "output" / "dividend_pit_snapshot.pkl"
B1_SIG = _QR_ROOT / "output" / "cross_asset_v6_latest_signal.json"


def _sha256_file(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_v6_verdicts(
    *,
    cmp_doc: Dict[str, Any],
    wf_doc: Dict[str, Any],
    stress_doc: Dict[str, Any],
    data_as_of: str,
    evidence_hashes: Optional[Dict[str, Optional[str]]] = None,
    risk_spectrum_doc: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """根据锁定实证报告构造 strategy_intake_verdict_v1 正式裁决（可选含 R1/R5-E 多风险档位裁决）。"""
    hashes = evidence_hashes or {}
    strats = cmp_doc.get("strategies") or {}
    wf_oos = wf_doc.get("walk_forward_oos_2020_2026") or {}
    boot = wf_doc.get("block_bootstrap_95ci_2019_2026") or {}
    b1_row = strats.get("方向B1: 跨资产ETF(Score/Vol Top1)") or {}
    c3_row = strats.get("方向C3: 主板真高股息+9M(流动性≥5千万)") or {}
    e_row = strats.get("方向E: 可转债高YTM(>=AA-防雷)") or {}
    a_row = strats.get("方向A: 纯A股ETF轮动(7池 Top1)") or {}
    now_iso = datetime.now().isoformat(timespec="seconds")
    n_trials = int(cmp_doc.get("dsr_n_trials") or 17)

    verdicts: List[Dict[str, Any]] = [
        {
            "schema_version": "strategy_intake_verdict_v1",
            "strategy_id": "etf_cross_asset_r2_momentum",
            "pit_end": data_as_of,
            "data_as_of": data_as_of,
            "generated_at": now_iso,
            "oos_window": f"2020-01-01~{data_as_of}",
            "verdict": "promote",
            "promotion_cap": "shadow",
            "metrics": {
                "full_sample_2019_2026": b1_row,
                "walk_forward_oos_2020_2026": wf_oos.get("B1_WF_OOS") or {},
                "block_bootstrap_95ci": boot.get("B1_ScoreVol_Fixed") or {},
                "stress_tests": stress_doc.get("b1_stress_tests") or {},
                "dsr_n_trials_honest": n_trials,
                "evidence_sha256": {
                    "feeds_snapshot_v6": hashes.get("feeds_snapshot_v6"),
                    "direction_comparison": hashes.get("direction_comparison"),
                    "walk_forward_audit": hashes.get("walk_forward_audit"),
                    "stress_audit": hashes.get("stress_audit"),
                },
                "caveats": [
                    "promotion_cap=shadow：仅授权静默前向纸面验证（v6_paper_ledger.json），未满 3–6 个月独立样本外前向验证前严禁升至 active 实盘；",
                    "压测暴露单点依赖 513100.SH 美股通道（永久封禁时 CAGR 降至 +8.16%），实盘已启用 QDII_SUBSTITUTE_CHAINS 低溢价自动替补（日经 513520.SH 拉回至 +17.44%）。",
                ],
            },
            "evidence_files": {
                "direction_comparison_json": "quant_research/output/direction_comparison_2019_2026.json",
                "walk_forward_audit_json": "quant_research/output/v6_walk_forward_bootstrap_audit.json",
                "stress_audit_json": "quant_research/output/v6_stress_audit.json",
                "snapshot_pkl": "quant_research/output/feeds_snapshot_v6.pkl",
            },
        },
        {
            "schema_version": "strategy_intake_verdict_v1",
            "strategy_id": "high_dividend_momentum_9m",
            "pit_end": data_as_of,
            "data_as_of": data_as_of,
            "generated_at": now_iso,
            "oos_window": f"2020-01-01~{data_as_of}",
            "verdict": "promote",
            "promotion_cap": "shadow",
            "metrics": {
                "full_sample_2019_2026": c3_row,
                "walk_forward_oos_2020_2026": wf_oos.get("C_WF_OOS") or {},
                "block_bootstrap_95ci": boot.get("C3_HighDiv9M_Fixed") or {},
                "stress_tests": stress_doc.get("c3_stress_tests") or {},
                "true_13k_single_account_split": stress_doc.get("true_13k_single_account_split") or {},
                "dsr_n_trials_honest": n_trials,
                "evidence_sha256": {
                    "dividend_pit_snapshot": hashes.get("dividend_pit_snapshot"),
                    "direction_comparison": hashes.get("direction_comparison"),
                    "walk_forward_audit": hashes.get("walk_forward_audit"),
                    "stress_audit": hashes.get("stress_audit"),
                },
                "caveats": [
                    "promotion_cap=shadow：仅授权静默前向纸面验证（月度 --live 增量信号 + 自动除息差别化红利税），未满 3–6 个月前向验证前不推进 active；",
                    "与 B1 月度相关性仅 +0.16（熊市月均 +4.08%），¥13,000 单账户可采用 6.5k B1 + 6.5k C Top2(≤28元, 单行业≤1) 独立分仓。",
                ],
            },
            "evidence_files": {
                "direction_comparison_json": "quant_research/output/direction_comparison_2019_2026.json",
                "walk_forward_audit_json": "quant_research/output/v6_walk_forward_bootstrap_audit.json",
                "stress_audit_json": "quant_research/output/v6_stress_audit.json",
                "snapshot_pkl": "quant_research/output/dividend_pit_snapshot.pkl",
            },
        },
        {
            "schema_version": "strategy_intake_verdict_v1",
            "strategy_id": "etf_momentum",
            "pit_end": data_as_of,
            "data_as_of": data_as_of,
            "generated_at": now_iso,
            "oos_window": f"2019-01-01~{data_as_of}",
            "verdict": "reject",
            "metrics": {
                "pure_ashare_7_etf_comparison": a_row,
                "historical_oos_collapse_pct": -15.7,
                "dsr_n_trials_honest": n_trials,
                "caveats": [
                    "旧 17 池慢动量（lookback=180/60）样本外崩塌至 -15.7%，且纯 A 股 7 池轮动在 2019–2026 仅 +2.64% CAGR / -59.66% MDD / DSR 0.103，已由跨资产 B1 替代并正式淘汰。",
                ],
            },
            "evidence_files": {
                "direction_comparison_json": "quant_research/output/direction_comparison_2019_2026.json",
            },
        },
        {
            "schema_version": "strategy_intake_verdict_v1",
            "strategy_id": "cb_ytm_floor",
            "pit_end": data_as_of,
            "data_as_of": data_as_of,
            "generated_at": now_iso,
            "oos_window": f"2019-01-01~{data_as_of}",
            "verdict": "reject",
            "metrics": {
                "anti_default_high_ytm_2019_2026": e_row,
                "dsr_n_trials_honest": n_trials,
                "caveats": [
                    "加回防违约底线（评级>=AA-、价格>=85、余额>=3亿）并在 ¥13,000 + 华泰最低 ¥5 佣金下实测，8 年仅 +3.02% CAGR / -24.98% MDD / DSR 0.197，大幅跑输红利低波 512890 (+12.30%)，在 1–2 万不免五阶段正式淘汰。",
                ],
            },
            "evidence_files": {
                "direction_comparison_json": "quant_research/output/direction_comparison_2019_2026.json",
            },
        },
    ]

    if isinstance(risk_spectrum_doc, dict):
        rs_rows = {
            str(r.get("key") or ""): r
            for r in (risk_spectrum_doc.get("results") or [])
            if isinstance(r, dict)
        }
        rs_n_trials = int(risk_spectrum_doc.get("n_trials_dsr") or n_trials)
        r1_row = rs_rows.get("R1_固收+迷你全天候")
        if r1_row and r1_row.get("verdict") == "PASS":
            verdicts.append({
                "schema_version": "strategy_intake_verdict_v1",
                "strategy_id": "conservative_all_weather_r1",
                "pit_end": data_as_of,
                "data_as_of": data_as_of,
                "generated_at": now_iso,
                "oos_window": f"2019-01-01~{data_as_of}",
                "verdict": "promote",
                "promotion_cap": "shadow",
                "metrics": {
                    "full_sample_2019_2026": r1_row,
                    "dsr_n_trials_honest": rs_n_trials,
                    "evidence_sha256": {
                        "feeds_snapshot_v6": hashes.get("feeds_snapshot_v6"),
                        "risk_spectrum_audit": hashes.get("risk_spectrum_audit"),
                    },
                    "caveats": [
                        "promotion_cap=shadow：R1 保守防御档（50%城投债511220 + 25%红利低波512890 + 25%黄金518880，偏离>8%且≥¥1,000再平衡），先经前向纸面台账验证；",
                        "利率大幅上行周期债券腿存在回撤风险，需结合黄金与红利低波长期低相关平滑。",
                    ],
                },
                "evidence_files": {
                    "risk_spectrum_audit_json": "quant_research/output/risk_spectrum_audit_2019_2026.json",
                    "snapshot_pkl": "quant_research/output/feeds_snapshot_v6.pkl",
                },
            })
        r5e_row = rs_rows.get("R5_E_C3Top1")
        if r5e_row and r5e_row.get("verdict") == "PASS":
            verdicts.append({
                "schema_version": "strategy_intake_verdict_v1",
                "strategy_id": "high_dividend_momentum_9m_top1",
                "pit_end": data_as_of,
                "data_as_of": data_as_of,
                "generated_at": now_iso,
                "oos_window": f"2019-01-01~{data_as_of}",
                "verdict": "promote",
                "promotion_cap": "shadow",
                "metrics": {
                    "full_sample_2019_2026": r5e_row,
                    "dsr_n_trials_honest": rs_n_trials,
                    "evidence_sha256": {
                        "dividend_pit_snapshot": hashes.get("dividend_pit_snapshot"),
                        "risk_spectrum_audit": hashes.get("risk_spectrum_audit"),
                    },
                    "caveats": [
                        "promotion_cap=shadow：R5-E 主板真高股息9M 单票全仓 Top-1，为唯一通过全部 R5 预注册门禁（含 Leave-Top-3-Out +6.09%）的激进个股变体；",
                        "单票集中回撤达 -35.24%（显著高于 C3 Top-2 的 -15.44%），定位为高风险对照影子赛道，不建议替代双引擎作为主力。",
                    ],
                },
                "evidence_files": {
                    "risk_spectrum_audit_json": "quant_research/output/risk_spectrum_audit_2019_2026.json",
                    "snapshot_pkl": "quant_research/output/dividend_pit_snapshot.pkl",
                },
            })
    return verdicts


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="生成 v6.0 正式 strategy_intake_verdict_v1 裁决报告")
    ap.add_argument("--output-dir", default=str(OUT_DIR_DEFAULT))
    ap.add_argument("--data-as-of", default="")
    args = ap.parse_args(argv)

    cmp_doc = _load_json(CMP_JSON)
    wf_doc = _load_json(WF_JSON)
    stress_doc = _load_json(STRESS_JSON)
    risk_spectrum_doc = _load_json(RISK_SPECTRUM_JSON) if RISK_SPECTRUM_JSON.exists() else None

    data_as_of = args.data_as_of.strip()
    if not data_as_of and B1_SIG.exists():
        data_as_of = str(_load_json(B1_SIG).get("data_as_of") or "")
    if not data_as_of:
        data_as_of = datetime.now().strftime("%Y-%m-%d")

    hashes = {
        "feeds_snapshot_v6": _sha256_file(ETF_SNAP),
        "dividend_pit_snapshot": _sha256_file(DIV_SNAP),
        "direction_comparison": _sha256_file(CMP_JSON),
        "walk_forward_audit": _sha256_file(WF_JSON),
        "stress_audit": _sha256_file(STRESS_JSON),
        "risk_spectrum_audit": _sha256_file(RISK_SPECTRUM_JSON),
    }

    verdicts = build_v6_verdicts(
        cmp_doc=cmp_doc,
        wf_doc=wf_doc,
        stress_doc=stress_doc,
        data_as_of=data_as_of,
        evidence_hashes=hashes,
        risk_spectrum_doc=risk_spectrum_doc,
    )

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = data_as_of.replace("-", "")
    for v in verdicts:
        out_p = out_dir / f"{v['strategy_id']}_verdict_{stamp}.json"
        out_p.write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
        cap = v.get("promotion_cap") or "-"
        print(f"[OK] {out_p.name} | verdict={v['verdict']} | cap={cap} | data_as_of={v['data_as_of']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
