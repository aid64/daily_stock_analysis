# -*- coding: utf-8 -*-
"""C2 paper tracking：季频转债双低的 paper 运行入口。

设计（ROADMAP C2 / F1）：每月/每季第一个 PIT 交易日后的首个实盘交易日，
从最新 PIT 快照重推导选债计划，与 PaperBroker 当前持仓对比，
输出目标 vs 实际的调仓计划；PaperBroker 以真实费率（万0.845+最低5）
模拟成交；季末 `--record` 回放该季度并产出三表写入 output/paper_tracking/：

1. equity_curve.csv   —— 季内逐日权益（回放 equity_curve 累乘本金）
2. fills_vs_plan.csv  —— 逐单成交 vs 计划权重（planned/buffer/unplanned）
3. cost_vs_model.csv  —— 实际费用 vs 模型费用（逐单 max(5, v*万0.845)）

与回测的两段式管线复用同一选债函数（compute_cb_target_weights）
与同一执行变体（WeightTargetStrategy 的 H1 参数），保证信号一致。

用法：
    py scripts/run_paper_tracking.py --once          # 单次调仓检查
    py scripts/run_paper_tracking.py                  # 默认单次
    py scripts/run_paper_tracking.py --show-status    # 只看当前持仓与进度
    py scripts/run_paper_tracking.py --record         # 回放本季度，产出三表
    py scripts/run_paper_tracking.py --record --quarter 2026Q3
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

import pandas as pd

_HERE = Path(__file__).resolve().parent
_PROJECT_ROOT = _HERE.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from quant_research.backtest.convertible import load_pit_snapshot
from quant_research.backtest.engine import BacktestEngine
from quant_research.backtest.two_stage import (
    WeightTargetStrategy,
    compute_cb_target_weights,
    pit_to_feeds,
)
from quant_research.config import load_config
from quant_research.core.experiments import record_run
from quant_research.trade import PaperBroker

logger = logging.getLogger("paper_tracking")

PICK_PARAMS = dict(
    top_n=5,
    min_rating="AA-",
    max_premium=20.0,
    exclude_new_days=30,
    max_conv_value=135.0,
    min_maturity_days=365,
    # 三条下限（2026-11-21 新增能力，默认关闭）。
    # 实测结论：开启后 2026-07-01 仅剩 2 只、2026-11-20 仅剩 1 只（叠加
    # max_price_median 后），策略会彻底停摆；而 20% 溢价率本身经社区实践
    # （ConvertBondWheel 默认 premium_rt=0.2）验证是标准值，不该放宽。
    # 故保留参数能力、默认 None；待转债市场估值回落后再评估启用。
    # min_price=115.0,
    # min_double_low=125.0,
    # min_issue_size=9.0,
    # 池规模下限 15→5（2026-11-21 修）：15 是按 top_n×3 定的结构值，但 2026 年
    # 转债市场估值抬升后合格池只有 3~11 只（01-05:10 / 04-01:11 / 07-01:3 /
    # 10-09:5 / 11-20:6），全部被「不足 15」挡回，策略已连续 5 个季度停摆。
    # 降到 5 后 5/6 个季度末可运行，仅 07-01（3 只）仍让位现金；top_n=5 在
    # 池子 5~11 只时仍能选满，不存在「凑数」问题。
    min_candidates=5,
)
# 真实费率（与 run_real_fee_sensitivity 的 real_huatai 档保持一致）
REAL_FEE = {"commission": 0.0000845, "min_commission": 5.0}
STATE_DIR = _PROJECT_ROOT / "output" / "paper_tracking"

EQUITY_CSV = "equity_curve.csv"
FILLS_CSV = "fills_vs_plan.csv"
COST_CSV = "cost_vs_model.csv"


def _latest_pit_date(pit_table: pd.DataFrame) -> pd.Timestamp:
    return pd.Timestamp(pit_table["as_of"].max())


def _quarter_of(d: date) -> str:
    return f"{d.year}Q{(d.month - 1) // 3 + 1}"


def _quarter_bounds(quarter: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """'2026Q3' -> (2026-01-01 样式的季度首日, 季度末日)"""
    try:
        year_s, q_s = quarter.upper().split("Q")
        year, q = int(year_s), int(q_s)
        if not 1 <= q <= 4:
            raise ValueError
    except (ValueError, AttributeError):
        raise ValueError(f"季度格式应为 YYYYQn，收到 {quarter!r}") from None
    start = pd.Timestamp(year=year, month=3 * (q - 1) + 1, day=1)
    return start, start + pd.offsets.QuarterEnd(0)


def _merge_quarter_rows(csv_path: Path, quarter: str, new_rows: pd.DataFrame) -> pd.DataFrame:
    """按季度幂等合并：覆盖同季度旧行后整体排序重写。"""
    if csv_path.exists():
        old = pd.read_csv(csv_path)
        old = old[old["quarter"] != quarter]
    else:
        old = pd.DataFrame()
    merged = pd.concat([old, new_rows], ignore_index=True)
    merged.to_csv(csv_path, index=False)
    return merged


def record_quarter(
    pit_table: pd.DataFrame,
    quarter: str,
    capital: float,
    cfg,
    out_dir: Path,
    pick_params: Optional[dict] = None,
    fee: Optional[dict] = None,
) -> dict:
    """回放一个季度的 paper 组合并产出三表，返回期末汇总指标。

    回放口径：PIT 截取 [季度首日, min(季度末日, PIT 末端)]，选债/执行
    与 run_real_fee_sensitivity 的 real_huatai 档完全同参。
    """
    pick_params = {**PICK_PARAMS, **(pick_params or {})}
    fee = {**REAL_FEE, **(fee or {})}
    out_dir.mkdir(parents=True, exist_ok=True)

    q_start, q_end = _quarter_bounds(quarter)
    pit_latest = _latest_pit_date(pit_table)
    if q_start > pit_latest:
        raise ValueError(f"{quarter} 尚无 PIT 数据（PIT 末端 {pit_latest.date()}）")
    end_clip = min(q_end, pit_latest)
    required_end = pd.bdate_range(q_end - pd.Timedelta(days=7), q_end)[-1]  # 季度最后一个工作日
    if end_clip < required_end:
        # 季末才产出三表：半季回放会以不完整数据覆盖三表
        raise ValueError(
            f"{quarter} PIT 未覆盖全季（到 {end_clip.date()}，"
            f"需到 {required_end.date()}）——季末再 record")

    start_s, end_s = q_start.strftime("%Y-%m-%d"), end_clip.strftime("%Y-%m-%d")
    weights = compute_cb_target_weights(
        pit_table, start=start_s, end=end_s, rebalance="Q", **pick_params)
    if not weights:
        # 季内无调仓计划（min_candidates 让位现金）≠ 数据错误：按该季
        # fresh-replay 口径诚实记录为现金季度（平盘权益、零成交零费用），
        # 而不是报错缺表——否则 2026 起三表永远缺季（FINAL-SOLUTION W2）。
        logger.warning("%s 无调仓计划（候选池不足让位现金）——记录为现金季度", quarter)
        return _record_cash_quarter(
            pit_table, quarter, q_start, end_clip, capital, out_dir)

    symbols = sorted({s for picks in weights.values() for s in picks})

    pit_q = pit_table[(pit_table["as_of"] >= q_start) & (pit_table["as_of"] <= end_clip)]
    feeds = pit_to_feeds(pit_q, symbols)

    bt_cfg = cfg.backtest
    overrides = {
        "commission": fee["commission"],
        "min_commission": fee["min_commission"],
        "stamp_duty": bt_cfg.stamp_duty,
        "transfer_fee": bt_cfg.transfer_fee,
    }
    engine = BacktestEngine(cfg, commission_overrides=overrides, logger=logger)
    params = {
        "target_weights": weights,
        "convertible_symbols": tuple(symbols),
        "convertible_lot_size": 10,
        "lot_size": 10,
    }
    result = engine.run(WeightTargetStrategy, params, feeds)
    if not result.fills:
        raise ValueError(f"{quarter} 回放无成交——检查 PIT 覆盖与选债参数")

    # 表 1：equity_curve（TimeReturn 逐 bar 收益 → 累乘本金）
    curve = result.equity_curve
    if curve is not None and len(curve):
        cum = capital * (1.0 + curve.astype(float)).cumprod()
        eq_rows = pd.DataFrame({
            "quarter": quarter,
            "date": [pd.Timestamp(i).date() for i in curve.index],
            "value": cum.round(2).values,
        })
    else:
        eq_rows = pd.DataFrame(columns=["quarter", "date", "value"])
    _merge_quarter_rows(out_dir / EQUITY_CSV, quarter, eq_rows)

    # 表 2：fills_vs_plan（逐单成交 vs 该季调仓计划权重）
    rebalance_date = sorted(weights.keys())[0]
    plan = weights[rebalance_date]
    fill_rows = pd.DataFrame(result.fills)
    fill_rows.insert(0, "quarter", quarter)
    fill_rows["planned_weight"] = fill_rows["symbol"].map(plan).fillna(0.0)
    fill_rows["role"] = fill_rows.apply(
        lambda r: ("planned" if r["planned_weight"] > 0
                   else "buffer" if r["symbol"] in plan else "unplanned"), axis=1)
    fill_rows = fill_rows.sort_values(["date", "symbol"]).reset_index(drop=True)
    _merge_quarter_rows(out_dir / FILLS_CSV, quarter, fill_rows)

    # 表 3：cost_vs_model（实际费用 vs 逐单成本模型）
    # 引擎 executed.comm = 佣金（max(v*rate, 最低5)）+ 卖出印花税 + 过户费，
    # 模型逐单复算同一公式——diff 非零即成本配置漂移的报警。
    modeled = sum(
        max(fee["min_commission"], f["value"] * fee["commission"])
        + (f["value"] * bt_cfg.stamp_duty if f["side"] == "sell" else 0.0)
        + f["value"] * bt_cfg.transfer_fee
        for f in result.fills
    )
    eff_bp = result.commission_paid / result.traded_value * 1e4 if result.traded_value else 0.0
    cost_rows = pd.DataFrame([{
        "quarter": quarter,
        "rebalance_date": rebalance_date,
        "capital": capital,
        "traded_value": round(result.traded_value, 2),
        "completed_orders": result.completed_orders,
        "actual_commission": round(result.commission_paid, 2),
        "modeled_commission": round(modeled, 2),
        "commission_diff": round(result.commission_paid - modeled, 2),
        "effective_rate_bp": round(eff_bp, 2),
        "slippage_model": round(result.traded_value * bt_cfg.slippage, 2),
        "final_value": round(result.final_value, 2),
        "pit_end": str(end_clip.date()),
    }])
    _merge_quarter_rows(out_dir / COST_CSV, quarter, cost_rows)

    summary = {
        "quarter": quarter,
        "rebalance_date": rebalance_date,
        "targets": {s: w for s, w in plan.items() if w > 0},
        "n_fills": len(result.fills),
        "traded_value": result.traded_value,
        "actual_commission": round(result.commission_paid, 2),
        "modeled_commission": round(modeled, 2),
        "final_value": round(result.final_value, 2),
        "total_return": round(result.total_return, 6),
        "max_drawdown": round(result.max_drawdown, 6),
        "pit_end": str(end_clip.date()),
    }
    return summary


def _record_cash_quarter(
    pit_table: pd.DataFrame,
    quarter: str,
    q_start: pd.Timestamp,
    end_clip: pd.Timestamp,
    capital: float,
    out_dir: Path,
) -> dict:
    """空调仓季度：平盘权益曲线 + 空成交表 + 零费用行（诚实让位现金）。"""
    dates = sorted(pit_table.loc[
        (pit_table["as_of"] >= q_start) & (pit_table["as_of"] <= end_clip),
        "as_of"].unique())
    eq_rows = pd.DataFrame({
        "quarter": quarter,
        "date": [pd.Timestamp(d).date() for d in dates],
        "value": [round(capital, 2)] * len(dates),
    })
    _merge_quarter_rows(out_dir / EQUITY_CSV, quarter, eq_rows)
    _merge_quarter_rows(
        out_dir / FILLS_CSV, quarter,
        pd.DataFrame(columns=["quarter", "date", "symbol", "side", "size",
                              "price", "value", "commission",
                              "planned_weight", "role"]))
    _merge_quarter_rows(out_dir / COST_CSV, quarter, pd.DataFrame([{
        "quarter": quarter,
        "rebalance_date": None,
        "capital": capital,
        "traded_value": 0.0,
        "completed_orders": 0,
        "actual_commission": 0.0,
        "modeled_commission": 0.0,
        "commission_diff": 0.0,
        "effective_rate_bp": 0.0,
        "slippage_model": 0.0,
        "final_value": round(capital, 2),
        "pit_end": str(end_clip.date()),
    }]))
    logger.info("%s 现金季度已记录（%d 个交易日，权益平盘 %.2f）",
                quarter, len(dates), capital)
    return {
        "quarter": quarter,
        "rebalance_date": None,
        "targets": {},
        "n_fills": 0,
        "traded_value": 0.0,
        "actual_commission": 0.0,
        "modeled_commission": 0.0,
        "final_value": round(capital, 2),
        "total_return": 0.0,
        "max_drawdown": 0.0,
        "pit_end": str(end_clip.date()),
        "cash_quarter": True,
    }


def _load_lifecycle_tables() -> tuple[Optional[pd.DataFrame], Optional[pd.DataFrame]]:
    """加载强赎事件与条款表；缺失时返回 (None, None)——阻断降级为不可用而非报错。"""
    calls_p = _PROJECT_ROOT / "data" / "pit" / "cb_calls.parquet"
    terms_p = _PROJECT_ROOT / "data" / "pit" / "cb_terms.parquet"

    def _read(p: Path) -> Optional[pd.DataFrame]:
        try:
            return pd.read_parquet(p) if p.exists() else None
        except Exception as exc:  # noqa: BLE001 - 生命周期表损坏不阻塞导出
            logger.warning("生命周期表读取失败 %s: %s", p, exc)
            return None

    return _read(calls_p), _read(terms_p)


def _lifecycle_blocks(
    symbols: list[str],
    pit_table: pd.DataFrame,
    pit_latest: pd.Timestamp,
) -> Dict[str, str]:
    """导出前生命周期硬阻断：强赎实施/到期赎回/已到期/行情长期缺失。

    背景（FINAL-SOLUTION-20260910 发现 3）：123089.SZ 于 2025-09-16 公告
    强赎、2025-10-23 退市，但 PIT 价格在退市前一直"有效"，纯价格过滤
    无法拦截——必须消费 cb_call 生命周期事件。历史回测不走本函数，
    研究结果不受影响。
    """
    blocks: Dict[str, str] = {}
    calls_df, terms_df = _load_lifecycle_tables()

    if calls_df is not None and len(calls_df):
        sub = calls_df[calls_df["ts_code"].isin(symbols)].copy()
        if len(sub):
            sub["ann_ts"] = pd.to_datetime(sub["ann_date"], errors="coerce")
            sub["call_ts"] = pd.to_datetime(sub["call_date"], errors="coerce")
            for symbol in symbols:
                rows = sub[sub["ts_code"] == symbol].sort_values("ann_ts")
                if rows.empty:
                    continue
                last = rows.iloc[-1]
                state = str(last.get("is_call") or "")
                # 实施强赎：call_date 已过 → 已退市；公告在近 60 天内 → 执行在即
                if state == "公告实施强赎":
                    if pd.notna(last["call_ts"]) and last["call_ts"] <= pit_latest:
                        blocks[symbol] = (
                            f"强赎已实施（公告 {last['ann_ts'].date()}，"
                            f"赎回 {last['call_ts'].date()}）")
                    elif pd.notna(last["ann_ts"]) and (
                            pit_latest - last["ann_ts"]).days <= 60:
                        blocks[symbol] = (
                            f"已公告实施强赎（{last['ann_ts'].date()}），执行在即")
                elif state == "公告到期赎回":
                    blocks[symbol] = f"到期赎回（公告 {last['ann_ts'].date()}）"

    # 已到期（cb_terms.maturity_date 早于 PIT 末端）
    if terms_df is not None and len(terms_df):
        mat = terms_df.set_index("ts_code")["maturity_date"]
        for symbol in symbols:
            if symbol in blocks:
                continue
            raw = mat.get(symbol)
            m = pd.to_datetime(raw, errors="coerce") if raw is not None else pd.NaT
            if pd.notna(m) and m <= pit_latest:
                blocks[symbol] = f"已到期（{m.date()}）"

    # 行情长期缺失：PIT 末行早于全局末端 N 天 → 疑似退市/停牌
    tail = pit_table[pit_table["symbol"].isin(symbols)].groupby("symbol")["as_of"].max()
    for symbol in symbols:
        if symbol in blocks:
            continue
        last_seen = tail.get(symbol)
        if last_seen is not None and (pit_latest - pd.Timestamp(last_seen)).days > _LIFECYCLE_STALE_DAYS:
            blocks[symbol] = (
                f"行情缺失自 {pd.Timestamp(last_seen).date()}"
                f"（疑似退市/停牌）")
    return blocks


_LIFECYCLE_STALE_DAYS = 7


def _quarter_index(date_str: str) -> int:
    """把 YYYY-MM-DD 映射为连续季度序号（年份 * 4 + 季度零基索引）。"""
    year = int(date_str[0:4])
    month = int(date_str[5:7])
    return year * 4 + (month - 1) // 3


def _quarter_gap(latest_key: str, pit_end: str) -> int:
    """返回调仓日与 PIT 末端相差的季度数；解析失败返回 0（保守：视为新鲜）。"""
    if not latest_key or not pit_end:
        return 0
    try:
        return _quarter_index(pit_end) - _quarter_index(latest_key)
    except (TypeError, ValueError):
        return 0


def export_current_plan(
    pit_table: pd.DataFrame,
    latest_picks: Dict[str, float],
    latest_key: str,
    capital: float,
    out_dir: Optional[Path] = None,
) -> Path:
    """导出 current_plan.json 信号契约（①-C）：dsa 侧操作单生成器的唯一数据源。

    契约 schema=cb_current_plan_v2（dsa 侧兼容 v1）：符号/权重/T-1收盘价/PIT末端/调仓日。
    纯本地 PIT 读取，不发网络。跨项目只走此文件，不互相 import。
    导出前做生命周期硬阻断（强赎/到期/行情缺失），命中者剔除并
    记入 blocked；存续目标权重重新归一化（FINAL-SOLUTION 0.2 节）。
    """
    out = (out_dir or (STATE_DIR)) / "current_plan.json"
    pit_latest = _latest_pit_date(pit_table)
    stale_gap = _quarter_gap(latest_key, str(pit_latest.date()))
    # 写出边界兜底：过期目标不得下发（第 116 轮）
    if stale_gap > 1:
        logger.error(
            '计划过期：最新调仓 %s 距 PIT 末端 %s 已 %d 个季度——按让位现金处理',
            latest_key, str(pit_latest.date()), stale_gap)
        latest_picks = {}
    latest_ts = pd.Timestamp(pit_latest)

    blocks = _lifecycle_blocks(sorted(latest_picks), pit_table, pit_latest)
    surviving = {s: w for s, w in latest_picks.items() if s not in blocks and w > 0}
    if blocks:
        logger.warning("生命周期阻断 %d 只: %s", len(blocks), blocks)
    total_w = sum(surviving.values())

    # E3（RESEARCH-BROAD 批次）：信号状态体系。目标三态：
    #   executable     — 有有效价格，随 plan 下发（dsa 可生成限价单）
    #   blocked        — 生命周期命中（强赎/到期/退市），带原因
    #   manual_review  — 无有效价格（数据残缺），不虚构也不静默
    # targets 只装 executable；blocked/manual_review 平行输出——
    # 消除"current_plan 里出现的就是能买的"歧义。
    targets: Dict[str, Dict[str, Any]] = {}
    manual_review: Dict[str, str] = {}
    for symbol in sorted(surviving):
        rows = pit_table[pit_table["symbol"] == symbol]
        rows = rows[rows["as_of"] == latest_ts]
        t1_close = float(rows["price"].iloc[-1]) if len(rows) else 0.0
        if t1_close <= 0:
            manual_review[symbol] = "无有效 T-1 收盘价——人工核实数据后重试"
            continue
        targets[symbol] = {
            "weight": float(surviving[symbol] / total_w) if total_w > 0 else 0.0,
            "t1_close": t1_close,
        }
    # P0.3（FINAL-MODIFICATION-PLAN）：每个目标带价格日期/来源/数据版本，
    # plan 带 schema 版本与 PIT 指纹——下游可校验"价格是哪天的、哪来的"。
    pit_sha = hashlib.sha256()
    try:
        pit_sha.update(_PROJECT_ROOT.joinpath(
            "data", "pit", "convertible_pit.parquet").read_bytes())
        pit_sha_hex = pit_sha.hexdigest()[:16]
    except OSError:
        pit_sha_hex = "unknown"
    for symbol in targets:
        row = pit_table[pit_table["symbol"] == symbol]
        row = row[row["as_of"] == latest_ts]
        targets[symbol].update({
            "price_date": str(pit_latest.date()) if len(row) else None,
            "price_source": "pit_close",
            "data_version": pit_sha_hex,
            "signal_state": "executable",
        })
    # 同源发布 E2 估值分位与截面券数（解耦 DSA 侧直接读取 convertible_pit.parquet）
    e2_percentile: Optional[float] = None
    e2_as_of = str(pit_latest.date())
    cross_section_bonds = 0
    try:
        median = pit_table.groupby("as_of")["price"].median().sort_index()
        if not median.empty:
            val = float((median <= median.iloc[-1]).mean())
            if val == val:  # finite guard (not NaN)
                e2_percentile = round(val, 6)
                e2_as_of = str(pd.Timestamp(median.index[-1]).date())
        cross_section_bonds = int(
            pit_table.loc[pit_table["as_of"] == latest_ts, "symbol"].nunique()
        )
    except Exception as exc:  # noqa: BLE001 - 指标富化失败不阻断 plan 导出
        logger.warning("E2 分位/截面统计计算失败: %r", exc)

    plan = {
        "schema": "cb_current_plan_v2",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "pit_end": str(pit_latest.date()),
        "pit_data_version": pit_sha_hex,
        "e2_percentile": e2_percentile,
        "e2_as_of": e2_as_of,
        "cross_section_bonds": cross_section_bonds,
        "latest_rebalance": latest_key,
        "capital_base": float(capital),
        "targets": targets,
        "blocked": blocks,
        "manual_review": manual_review,
        "no_action_reason": (
            f"计划过期：最新调仓 {latest_key} 距 PIT 末端 {str(pit_latest.date())} 已 {stale_gap} 个季度——按让位现金处理，等待新目标"
            if stale_gap > 1
            # 2026-11-26 修：原实现在「无 targets 且有 picks」时一律报「生命周期阻断」，
            # 但实测把「全部无有效 T-1 收盘价」（数据问题，标的本身没问题）也归为
            # 生命周期阻断（强赎/到期/退市，标的问题）——两者排查方向完全不同，
            # 误报会把数据缺失引向查公告。改为按 blocks / manual_review 的实际
            # 构成分别说明，两者都有时并列。
            else (
                "；".join([
                    part for part in (
                        (f"{len(blocks)} 只被生命周期阻断（强赎/到期/退市）" if blocks else ""),
                        (f"{len(manual_review)} 只无有效 T-1 收盘价（数据缺失，需核实 PIT）"
                         if manual_review else ""),
                        # 2026-11-27 修：blocks 与 manual_review 同时为空时，上面两项
                        # 都是空串，join 得 ""，拼上后缀就变成「——让位现金，等待下期
                        # 调仓」——开头一个孤零零的破折号，没说清为什么没有目标。
                        # 实测（picks 全为 0、PIT 有价）：no_action_reason 正是这一串。
                        # 此时真实原因是候选池为空（没有可执行权重），必须说出来，
                        # 否则排查会往「阻断」和「缺价」两个错误方向找。
                        ("候选池为空（无可执行权重）"
                         if not blocks and not manual_review else ""),
                    ) if part
                ]) + "——让位现金，等待下期调仓"
                if (not targets and latest_picks) else None
            )),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = out.with_suffix(out.suffix + ".tmp")
    tmp_out.write_text(
        json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp_out.replace(out)
    logger.info("信号契约已导出: %s（executable %d，blocked %d，manual_review %d）",
                out, len(targets), len(blocks), len(manual_review))
    return out


def _print_plan(pit_table: pd.DataFrame, capital: float,
                quiet: bool = False) -> int:
    """单次调仓检查（原 --once / 默认 / --show-status 行为）"""
    pit_latest = _latest_pit_date(pit_table)
    logger.info("PIT 末端: %s", pit_latest.date())

    weights = compute_cb_target_weights(
        pit_table, start="2020-01-01",
        end=pit_latest.strftime("%Y-%m-%d"), rebalance="Q", **PICK_PARAMS)
    if not weights:
        logger.error("选债计划为空")
        return 1
    latest_key = sorted(weights.keys())[-1]
    latest_picks = weights[latest_key]

    # 计划新鲜度门：调仓日距 PIT 末端超过一个季度即判计划失效。
    # 契约语义：选债侧「让位现金」不得被导出层译成「沿用上季旧目标」。
    pit_end_str = pit_latest.strftime("%Y-%m-%d")
    stale_quarters = _quarter_gap(latest_key, pit_end_str)
    if stale_quarters > 1:
        logger.error(
            "计划失效：最新调仓 %s 距 PIT 末端 %s 已 %d 个季度，按失效处理",
            latest_key, pit_end_str, stale_quarters)
        latest_picks = {}
    positive = {s: w for s, w in latest_picks.items() if w > 0}
    queue_zero = [s for s, w in latest_picks.items() if w <= 0]
    logger.info("最新调仓 %s: 目标 %s, buffer 队列 %s",
                latest_key, positive, queue_zero)

    # 诚实展示：调仓日缺席（候选不足 min_candidates）≠ 清仓决策，
    # 执行层语义为"沿用上季持仓"（H2 预注册口径，2020Q2 曾实际发生）。
    dates = pd.Series(pd.to_datetime(pit_table["as_of"].unique()))
    qkey = dates.dt.year * 10 + ((dates.dt.month - 1) // 3 + 1)
    all_q = sorted(set(dates.groupby(qkey).min().dt.strftime("%Y-%m-%d")))
    year_ago = (pit_latest - pd.DateOffset(years=1)).strftime("%Y-%m-%d")
    recent_absent = [d for d in all_q if d not in weights and d > year_ago]

    if not quiet:
        broker = PaperBroker(initial_cash=capital)
        broker.login()
        print()
        print("=== 季频转债双低 paper tracking ===")
        print(f"PIT 末端: {pit_latest.date()}  最新调仓日: {latest_key}")
        print(f"本金: {capital:,.0f}  费率: 万0.845 + 最低5元（不免五）")
        print()
        print("目标持仓（含 buffer 队列）:")
        for sym in sorted(latest_picks, key=lambda k: -latest_picks[k]):
            role = "持仓" if latest_picks[sym] > 0 else "buffer"
            print(f"  {sym}: weight={latest_picks[sym]:.2f} ({role})")
        if recent_absent:
            print()
            print(f"注意: 近一年 {len(recent_absent)} 个调仓日无选债计划"
                  f"（过滤链后候选不足 min_candidates={PICK_PARAMS['min_candidates']}）:")
            print(f"  {recent_absent}")
            print("  口径: 这些季度未记录调仓 → 执行层沿用上季持仓，并非清仓信号。")
        print()

    try:
        export_current_plan(pit_table, latest_picks, latest_key, capital)
    except Exception as exc:  # noqa: BLE001 - 导出失败必须显式失败: 下游以该文件为唯一契约
        logger.error("current_plan.json 导出失败: %r", exc)
        return 1

    record_run(
        params={"kind": "paper_tracking", "pit_latest": str(pit_latest.date()),
                "latest_rebalance": latest_key,
                "targets": latest_picks,
                "capital": capital,
                "recent_absent_rebalances": recent_absent},
        metrics={"n_targets": len(positive), "n_buffer": len(queue_zero)},
        tags={"kind": "paper_tracking"},
        status="operational",
    )
    return 0


def _build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="季频转债双低 paper tracking")
    p.add_argument("--pit", default=str(_PROJECT_ROOT / "data" / "pit" / "convertible_pit.parquet"))
    # 默认值必须与对比盘账本的 capital_each 一致（2026-11-22 修：原 10000 与账本
    # 12411 差 24.11%，导致按计划口径下单只花 60% 本金、E 槽现金长期占 61%）。
    # 账本口径：.scratch/dsa-strategy-validation/compare_strategies.json 的
    # capital_each（2026-10-14 开账冻结为 12411，14 天备份实测未变）。
    # 若账本开新 cohort 改了本金，此处需同步。
    p.add_argument("--capital", type=float, default=12411.0)
    p.add_argument("--once", action="store_true", help="单次调仓检查（默认）")
    p.add_argument("--show-status", action="store_true", help="只显示当前持仓与计划进度")
    p.add_argument("--record", action="store_true",
                   help="回放季度并产出三表（equity_curve / fills_vs_plan / cost_vs_model）")
    p.add_argument("--quarter", default=None,
                   help="--record 的季度，格式 YYYYQn（默认：今天所在季度）")
    p.add_argument("--out-dir", default=str(STATE_DIR), help="三表输出目录")
    p.add_argument("--export-plan", action="store_true",
                   help="只导出 current_plan.json 信号契约（供 dsa 操作单生成器消费）")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", force=True)
    cfg = load_config()
    pit_table = load_pit_snapshot(args.pit)

    if args.export_plan:
        return _print_plan(pit_table, args.capital, quiet=True)

    if args.record:
        quarter = args.quarter or _quarter_of(date.today())
        try:
            summary = record_quarter(
                pit_table, quarter, args.capital, cfg, Path(args.out_dir))
        except ValueError as e:
            logger.error("%s", e)
            return 1
        print()
        print(f"=== {quarter} paper 季度回放汇总 ===")
        print(f"调仓日: {summary['rebalance_date']}  PIT 末端: {summary['pit_end']}")
        print(f"目标: {summary['targets']}")
        print(f"成交 {summary['n_fills']} 单, 成交额 {summary['traded_value']:,.0f}")
        print(f"佣金 实际 {summary['actual_commission']:.2f} vs 模型 {summary['modeled_commission']:.2f}")
        print(f"期末 {summary['final_value']:,.2f}（收益 {summary['total_return']:.2%}, "
              f"回撤 {summary['max_drawdown']:.2%}）")
        print(f"三表已写入: {args.out_dir}")
        record_run(
            params={"kind": "paper_tracking_record", "quarter": quarter,
                    "capital": args.capital, "pick_params": PICK_PARAMS,
                    "fee": REAL_FEE, "targets": summary["targets"]},
            metrics={"n_fills": summary["n_fills"],
                     "total_return": summary["total_return"],
                     "max_drawdown": summary["max_drawdown"],
                     "actual_commission": summary["actual_commission"],
                     "modeled_commission": summary["modeled_commission"],
                     "final_value": summary["final_value"]},
            tags={"kind": "paper_tracking_record", "quarter": quarter},
            status="operational",
        )
        return 0

    return _print_plan(pit_table, args.capital)


if __name__ == "__main__":
    sys.exit(main())
