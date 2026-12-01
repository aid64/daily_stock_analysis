# -*- coding: utf-8 -*-
"""策略部署引擎：统一注册表加载 + active 策略评估（重构第一步）

设计（对齐 docs/strategy-catalog.md 状态机）：
  - strategies.yaml（仓库根）是策略参数唯一真源——改参数不改代码；
  - 本引擎只评估 status=active 的策略，输出统一的 StrategySignal；
  - registered/shadow 的策略不产生信号（管道目标，见目录文档）；
  - 每条信号带 tier/risk 标注，决策包按"现金操作"渲染——
    铁律不变：策略给建议，人是执行引擎。

首批 active 策略（免回测的两类，目录文档第三节）：
  1. reverse_repo_window —— 国债逆回购窗口（无风险利率）
  2. cb_new_issue —— 转债打新汇总（规则性正期望，复用
     bond_new_issue_calendar 的扫描结果做盘前汇总，不重复推送）
"""

from __future__ import annotations

import math
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

# 仓库根（strategies.yaml 所在）：本文件在
# daily_stock_analysis/src/services/ 下，parents[3] 为仓库根
_STRATEGIES_PATH = Path(__file__).resolve().parents[3] / "strategies.yaml"


@dataclass
class StrategySignal:
    """单条策略信号（统一契约，供决策包渲染）"""
    strategy_id: str
    name: str
    tier: str           # cash_management / low_risk / satellite
    risk: str           # zero / near_zero / bounded / mid / high
    action: str         # 一句话操作（如"操作 GC001 逆回购 ¥9,000"）
    reason: str         # 触发原因（如"明日休市，节前最后交易日"）
    detail: str = ""    # 补充细节（可选）

    def to_dict(self) -> Dict[str, Any]:
        return {
            "strategy_id": self.strategy_id, "name": self.name,
            "tier": self.tier, "risk": self.risk,
            "action": self.action, "reason": self.reason,
            "detail": self.detail,
        }


def load_strategies(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """读 strategies.yaml；缺失/损坏时返回空表并告警（不阻塞决策）。"""
    p = path or _STRATEGIES_PATH
    try:
        import yaml

        with p.open(encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        entries = data.get("strategies") or []
        return [e for e in entries if isinstance(e, dict)]
    except Exception as exc:  # noqa: BLE001 - 注册表不可读 = 无策略信号
        logger.warning("[strategy-engine] strategies.yaml 读取失败: %r", exc)
        return []


def load_buy_side(path: Optional[Path] = None) -> Dict[str, Any]:
    """读 strategies.yaml 的 buy_side 授权段（P2-7）。

    默认 observe（只读展示，不落单）；缺失/损坏时按 observe 降级——
    买侧永不因配置读取失败而意外放开。
    """
    p = path or _STRATEGIES_PATH
    default = {"intent": "observe", "universe": []}
    try:
        import yaml

        with p.open(encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
        bs = data.get("buy_side") or {}
        intent = str(bs.get("intent") or "observe").strip().lower()
        if intent not in ("observe", "signal"):
            intent = "observe"
        universe = [str(s) for s in (bs.get("universe") or [])]
        return {"intent": intent, "universe": universe}
    except Exception as exc:  # noqa: BLE001 - fail-closed 到 observe
        logger.warning("[strategy-engine] buy_side 读取失败（按 observe 降级）: %r",
                       exc)
        return default


# ── 评估器注册表：yaml 的 evaluator 字段 → 本模块函数 ──────────


def _is_cn_trading_day(day: Any) -> bool:
    """交易日判断（复用 trading_calendar；失败时保守返回 True=不打扰）。"""
    try:
        from src.core.trading_calendar import is_market_open

        return bool(is_market_open("cn", day))
    except Exception as exc:  # noqa: BLE001 - 日历不可用不阻塞
        logger.warning("[strategy-engine] 交易日历不可用: %r", exc)
        return True


def reverse_repo_window(params: Dict[str, Any],
                        context: Dict[str, Any]) -> List[StrategySignal]:
    """国债逆回购窗口（无风险利率，免回测）。

    触发条件（任一）：
      - 次日非交易日（节假日前最后交易日 → 节前窗口）
      - 今日为当月最后交易日（月末窗口）
    """
    from datetime import date, timedelta

    today: date = context.get("today") or date.today()
    # 2026-12-01 修三处：
    # 1) cash=inf/nan 时 `int(cash // 1000)` 抛 ValueError（inf//1000 是 nan），
    #    整个策略崩溃；
    # 2) min_cash=nan 时 `cash < nan` 为 False，资金门槛被静默忽略；
    # 3) 非有限现金不是「很多钱」，是「不知道有多少钱」——按 0 处理。
    try:
        cash = float(context.get("cash") or 0)
    except (TypeError, ValueError):
        cash = 0.0
    if not math.isfinite(cash):
        cash = 0.0
    out: List[StrategySignal] = []

    try:
        min_cash = float(params.get("min_cash") or 1000)
    except (TypeError, ValueError):
        min_cash = 1000.0
    if not math.isfinite(min_cash):
        min_cash = 1000.0
    if cash < min_cash:
        return out

    # 今日必须可交易：逆回购要在盘中下单，非交易日（周末/节假日）给建议
    # 等于让用户对着关门的市场操作（实测 2026-09-26 周六仍建议"今日操作"）。
    if not _is_cn_trading_day(today):
        return out

    tomorrow = today + timedelta(days=1)
    reasons: List[str] = []
    if not _is_cn_trading_day(tomorrow):
        reasons.append(f"明日非交易日（{tomorrow.isoformat()}）——今日操作 1 天期"
                        "可赚占款天数利息（周五/节前均跨日计息）")
    # 月末：今天有交易但明天起的下一个交易日已跨月
    next_trading = tomorrow
    for _ in range(7):
        if _is_cn_trading_day(next_trading):
            break
        next_trading += timedelta(days=1)
    if next_trading.month != today.month and _is_cn_trading_day(today):
        reasons.append("今日为本月最后交易日（月末资金价格窗口）")
    if not reasons:
        return out

    # 金额：1000 的整数倍，留 0 尾数
    amount = int(cash // 1000) * 1000
    if amount < 1000:
        return out
    out.append(StrategySignal(
        strategy_id="reverse_repo_window",
        name="国债逆回购窗口",
        tier="cash_management", risk="zero",
        action=f"操作 {params.get('product_sh', 'GC001')} 逆回购 ¥{amount:,}"
               f"（收盘前完成，注意尾盘利率跳水，14:30-15:00 间出手）",
        reason="；".join(reasons),
        detail="无风险利率（国债质押+中登担保）；到期自动回款，"
               "到期当日资金可用（不影响次日打新缴款）",
    ))
    return out


def cb_new_issue(params: Dict[str, Any],
                 context: Dict[str, Any]) -> List[StrategySignal]:
    """转债打新汇总（复用 bond_new_issue_calendar 的扫描，盘前汇总不重复推送）。"""
    out: List[StrategySignal] = []
    from datetime import date as _date

    today = context.get("today") or _date.today()
    # 非交易日跳过：打新提醒由后台任务独立三段式推送，本汇总是决策包的
    # 盘前场景；非交易日跑引擎（手动 /操作单 等）不值得付全量 akshare 拉网
    # 成本（实测周六约 64 秒），且过期事项会残留（U4 ③，2026-09-26）。
    if not _is_cn_trading_day(today):
        return out
    today_iso = str(today)
    try:
        from src.services.bond_new_issue_calendar import (
            BondNewIssueCalendarService)

        service = BondNewIssueCalendarService()
        days = int(params.get("lookahead_days") or 2)
        reminders = service.upcoming_reminders(days=days)
    except Exception as exc:  # noqa: BLE001 - 打新日历失败不阻塞决策包
        logger.warning("[strategy-engine] 打新日历查询失败: %r", exc)
        return out

    if not reminders:
        return out

    lines = []
    for r in reminders:
        stage_text = {"subscribe": "申购", "payment": "缴款",
                      "listing": "上市卖出", "rights": "配债登记"}.get(
                          r.get("stage"), r.get("stage"))
        ref = r.get("reference_date") or ""
        if ref and ref < today_iso:
            continue  # 过期事项不再提醒（实测曾出现 9 天前的缴款残留）
        lines.append(f"{r.get('bond_code')} {r.get('bond_name')}"
                     f"（{stage_text}{(' ' + ref) if ref else ''}）")
    out.append(StrategySignal(
        strategy_id="cb_new_issue",
        name="转债打新",
        tier="cash_management", risk="near_zero",
        action="按打新提醒操作：" + "；".join(lines),
        reason="信用申购零成本（中签才缴款）；2026 年新债首日平均涨幅 "
               "52.95%（45 只中 32 只顶格），上市首日 14:50 前卖出落袋",
        detail="打新细节以盘中独立推送为准（本汇总不重复推送，只做盘前清单）",
    ))
    return out


_EVALUATORS: Dict[str, Callable[[Dict[str, Any], Dict[str, Any]],
                                List[StrategySignal]]] = {
    "reverse_repo_window": reverse_repo_window,
    "cb_new_issue": cb_new_issue,
}


def evaluate_strategies(context: Dict[str, Any],
                        path: Optional[Path] = None) -> List[StrategySignal]:
    """评估所有 active 策略。单个策略失败只降级该策略，不影响其余。

    P2 注册合一：system: true 的条目（user_rules/concentration/e2_timing）
    在此跳过——它们是重上下文系统策略（消费持仓快照/规则），由
    portfolio_compositor 编排内经 strategies/adapters.py 适配，不走本
    轻上下文评估入口。
    """
    signals: List[StrategySignal] = []
    from src.services.rule_confirmation_service import STRATEGY_RULE_GATE, is_rule_enabled
    for entry in load_strategies(path):
        if str(entry.get("status") or "").lower() != "active":
            continue
        if entry.get("system"):
            continue
        # U0：用户停用的规则不产出（台账最新签署为准，fail-open）
        gate_rule = STRATEGY_RULE_GATE.get(str(entry.get("id") or ""))
        if gate_rule and not is_rule_enabled(gate_rule):
            continue
        evaluator = _EVALUATORS.get(str(entry.get("evaluator") or ""))
        if evaluator is None:
            logger.warning("[strategy-engine] 未注册的评估器: %r（跳过）",
                           entry.get("evaluator"))
            continue
        try:
            signals.extend(evaluator(entry.get("params") or {}, context))
        except Exception as exc:  # noqa: BLE001 - 单策略失败不拖垮其余
            logger.warning("[strategy-engine] 策略 %s 评估失败: %r",
                           entry.get("id"), exc)
    return signals


def evaluate_strategy_outputs(context: Dict[str, Any],
                              path: Optional[Path] = None):
    """P2 统一契约出口：轻上下文策略 → List[StrategyOutput]。

    StrategySignal 是渲染投影（决策包现金块）；StrategyOutput 是
    组合器消费的内部统一契约（v4.2 B2）。系统策略（user_rules 等）
    不在此列——由 adapters.decisions_to_outputs 从编排产物组装。
    """
    from src.services.strategies.adapters import signal_to_output

    return [signal_to_output(s)
            for s in evaluate_strategies(context, path)]
