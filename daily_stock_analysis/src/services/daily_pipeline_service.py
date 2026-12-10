# -*- coding: utf-8 -*-
"""每日自动化管线（CLOSURE-FIX-PLAN G4）：PIT 增量 → 信号导出 → 操作单 → 推送

串行执行（quant 侧脚本走子进程，遵守跨项目契约——不 import）：
  1. update_pit_tail.py --limit 50（东财源增量）
  2. build_pit_snapshot.py --assemble-only --start 2018
  3. run_paper_tracking.py --export-plan
  4. dsa 侧生成操作单（幂等：当日已有 pending 单则跳过重新生成，只推送）
  5. 推送操作单文本（NotificationService, route_type=report）
  6. 刷新 E2 择时 JSON（G6 后由 pit_end 动态计算——本管线只重跑脚本）

每日 09:00 触发（轮询模式，同 digest：5 分钟检查一次到点执行，当日标记防重跑）。
任一步失败 → 推 system_error 告警，不中断其他后台任务。
"""

from __future__ import annotations

import json
import logging
import math
import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger("daily_pipeline")

_ROOT = Path(__file__).resolve().parents[2]          # daily_stock_analysis/
_REPO_ROOT = _ROOT.parents[0]                        # 仓库根
_QUANT_SCRIPTS = _REPO_ROOT / "quant_research" / "scripts"
_STATUS_FILE = _ROOT / "output" / "pipeline_status.json"
_PENDING_NOTIFY_FILE = _ROOT / "output" / "pipeline_pending_notify.json"
DAILY_PIPELINE_TIME = "09:00"
MAX_NOTIFY_RETRIES = 5


def _run_step(name: str, cmd: list, timeout: int = 600) -> bool:
    """跑一步子进程命令。返回成功与否。"""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            cwd=str(_QUANT_SCRIPTS), encoding="utf-8", errors="replace")
        if result.returncode != 0:
            logger.warning("[pipeline] %s 失败 rc=%d: %s",
                           name, result.returncode,
                           (result.stderr or result.stdout or "")[:300])
            return False
        logger.info("[pipeline] %s 完成", name)
        return True
    except subprocess.TimeoutExpired:
        logger.warning("[pipeline] %s 超时（%ds）", name, timeout)
        return False
    except Exception as exc:  # noqa: BLE001
        logger.warning("[pipeline] %s 异常: %r", name, exc)
        return False


def _write_status(step: str, ok: bool, detail: str = "",
                  notify_ok: Optional[bool] = None,
                  notify_retries: int = 0) -> None:
    """管线状态写文件（Web 横幅/G2 的数据源，原子落盘）。

    B2：notify_ok 与 ok 分离——决策完成（ok）不等于通知送达。
    """
    try:
        status = {
            "last_run": datetime.now().isoformat(timespec="seconds"),
            "last_step": step,
            "ok": ok,
            "notify_ok": bool(notify_ok) if notify_ok is not None else ok,
            "notify_retries": max(0, int(notify_retries)),
            "detail": detail[:200],
            "date": date.today().isoformat(),
        }
        _STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _STATUS_FILE.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(status, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, _STATUS_FILE)
    except Exception:  # noqa: BLE001
        pass


def _save_pending_notify(
    *,
    text: str,
    route_type: str,
    dedup_key: str,
    structured_payload: Optional[Dict[str, Any]] = None,
    bypass_digest: bool = False,
) -> None:
    """持久化当日未送达的操作单通知载荷，供调度器下轮免重跑直接补发。"""
    try:
        data = {
            "date": date.today().isoformat(),
            "text": text,
            "route_type": route_type,
            "dedup_key": dedup_key,
            "structured_payload": structured_payload,
            "bypass_digest": bool(bypass_digest),
        }
        _PENDING_NOTIFY_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _PENDING_NOTIFY_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, _PENDING_NOTIFY_FILE)
    except Exception as exc:  # noqa: BLE001
        logger.debug("[pipeline] 待补发通知写入失败: %r", exc)


def _clear_pending_notify() -> None:
    try:
        _PENDING_NOTIFY_FILE.unlink(missing_ok=True)
    except OSError:
        pass


def _retry_pending_order_sheet_notify(prev_status: Dict[str, Any]) -> bool:
    """当日决策已完成但通知未送达时，轻量补发已生成操作单（不重跑 PIT/装配/选股）。"""
    retries = int(prev_status.get("notify_retries") or 0)
    if retries >= MAX_NOTIFY_RETRIES:
        logger.info("[pipeline] 今日操作单补发已达上限(%d次)，跳过", MAX_NOTIFY_RETRIES)
        return True
    if not _PENDING_NOTIFY_FILE.exists():
        logger.info("[pipeline] 今日已成功执行（无待补发载荷），跳过")
        return True
    try:
        pending = json.loads(_PENDING_NOTIFY_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("[pipeline] 待补发载荷读取失败: %r", exc)
        return True
    if pending.get("date") != date.today().isoformat() or not pending.get("text"):
        _clear_pending_notify()
        return True

    next_attempt = retries + 1
    try:
        from src.notification import NotificationService
        from src.services.notification_digest_service import DIGEST_BYPASS_ATTR

        notifier = NotificationService()
        if pending.get("bypass_digest"):
            setattr(notifier, DIGEST_BYPASS_ATTR, True)
        kwargs: Dict[str, Any] = {
            "route_type": str(pending.get("route_type") or "report"),
            "dedup_key": str(pending.get("dedup_key") or f"daily_pipeline:{date.today().isoformat()}"),
        }
        if pending.get("structured_payload") is not None:
            kwargs["structured_payload"] = pending["structured_payload"]
        result = notifier.send_with_results(str(pending["text"]), **kwargs)
        notify_ok = bool(getattr(result, "success", False))
    except Exception as exc:  # noqa: BLE001
        logger.warning("[pipeline] 操作单补发异常 (attempt=%d/%d): %r",
                       next_attempt, MAX_NOTIFY_RETRIES, exc)
        notify_ok = False

    if notify_ok:
        _clear_pending_notify()
        _write_status("push_order_sheet", True,
                      detail=f"补发成功（第 {next_attempt} 次重试）",
                      notify_ok=True, notify_retries=next_attempt)
        logger.info("[pipeline] 操作单补发成功（attempt=%d/%d）",
                    next_attempt, MAX_NOTIFY_RETRIES)
    else:
        _write_status(
            "push_order_sheet", True,
            detail=f"通知未送达（已重试 {next_attempt}/{MAX_NOTIFY_RETRIES}）",
            notify_ok=False, notify_retries=next_attempt,
        )
        logger.warning("[pipeline] 操作单补发仍未送达（attempt=%d/%d）",
                       next_attempt, MAX_NOTIFY_RETRIES)
    return True


def run_daily_pipeline(force: bool = False) -> bool:
    """执行完整管线。幂等保护：当日已成功则跳过（force 覆盖）。

    E2.2 并发互斥：server 重试与手动补跑可能同时进入——用 O_EXCL 锁文件
    串行化（持锁方写 PID，陈旧锁=持锁进程已死则抢占）。
    """
    if _acquire_pipeline_lock() is None:
        logger.info("[pipeline] 另一实例持有管线锁——本次跳过")
        return True
    try:
        return _run_daily_pipeline_locked(force)
    finally:
        _PIPELINE_LOCK_PATH.unlink(missing_ok=True)  # 释放锁（无句柄需关闭）


def _run_daily_pipeline_locked(force: bool = False) -> bool:
    if not force and _STATUS_FILE.exists():
        try:
            prev = json.loads(_STATUS_FILE.read_text(encoding="utf-8"))
            if prev.get("date") == date.today().isoformat() and prev.get("ok"):
                if prev.get("notify_ok", True) is False:
                    return _retry_pending_order_sheet_notify(prev)
                logger.info("[pipeline] 今日已成功执行，跳过")
                return True
        except (json.JSONDecodeError, OSError):
            pass

    logger.info("[pipeline] 开始执行")

    # 交易日历门：非交易日（周末/法定节假日）不跑决策管线——无新截面无
    # 新价，产出只能是重复单或陈旧单。force=True 手动补跑可越过；
    # 日历不可用/异常时 fail-open 照常执行（维持既有行为）。
    if not force:
        try:
            from src.core.trading_calendar import MarketPhase, infer_market_phase
            if infer_market_phase("cn") == MarketPhase.NON_TRADING:
                logger.info("[pipeline] 交易日历门：今日非交易日——跳过管线")
                _write_status("calendar_gate", True, "非交易日（周末/节假日）——管线跳过")
                return True
        except Exception as exc:  # noqa: BLE001
            logger.warning("[pipeline] 交易日历门检查失败（fail-open 继续）: %r", exc)

    py = sys.executable

    # 1-3: quant 侧三步（子进程，跨项目契约）。
    # PIT 刷新节奏（FINAL-SOLUTION 0.1）：周日全量（914 只约 2 小时，
    # 防截面断裂回退到 56 只），工作日增量 + 优先队列保证目标债新鲜。
    # limit 50→150：盘前任务因休眠被跳过时（2026-10-30 实测 09:28 才启动且
    # 与管线抢锁），50 只/轮 × 5 分钟重试无法在收盘前补齐 292 只活跃券；
    # 增量按 last_date 只拉缺失区间，单券显著变快，150 只仍在 420s 预算内。
    is_sunday = date.today().weekday() == 6
    # --time-budget 420：给 600s 步骤超时留余量——预算用尽优雅退出
    #（增量断点安全），不再因网络劣化把整步判失败
    pit_cmd = ([py, "update_pit_tail.py"] if is_sunday
               else [py, "update_pit_tail.py", "--limit", "150", "--time-budget", "420"])
    steps = [
        ("pit_tail", pit_cmd, 10800 if is_sunday else 600),
        ("assemble", [py, "build_pit_snapshot.py",
                      "--assemble-only", "--start", "2018"], 300),
        ("export_plan", [py, "run_paper_tracking.py", "--export-plan"], 300),
    ]
    for name, cmd, timeout in steps:
        if not _run_step(name, cmd, timeout):
            _write_status(name, False, f"{name} step failed")
            _alert_failure(name)
            return False
        if name == "assemble":
            if not _check_cross_section_coverage():
                _write_status(name, False, "PIT end behind last completed session")
                return False

    # 3.4: 全市场扫描（买入侧原料线，蓝图 ②-A/②-B）——快照落库 + 规则漏斗。
    # 失败不阻塞主决策（买入观察池降级为空），但必须留痕到状态文件。
    scan_ok, scan_detail = False, ""
    try:
        from src.services.market_scan_service import (
            fetch_and_store_snapshot, run_funnel)
        snapshot = fetch_and_store_snapshot()
        funnel = run_funnel(snapshot)
        scan_ok = True
        scan_detail = funnel.step_log
        logger.info("[pipeline] market scan: %s", scan_detail)
    except Exception as exc:  # noqa: BLE001 - 扫描失败不阻塞管线
        scan_detail = str(exc)
        logger.warning("[pipeline] market scan failed: %r", exc)
    _write_status("market_scan", scan_ok, scan_detail)

    # 3.45: 策略准入裁决（P3）——消费 quant 侧裁决报告，按 verdict + 数据
    # 新鲜度门推进 strategies.yaml 状态；失败不阻塞主决策。apply=True 落盘。
    try:
        from src.services.strategy_intake import (
            DEFAULT_INTAKE_DIR, DEFAULT_REGISTRY_PATH, process_intake_dir)
        intake_results = process_intake_dir(
            DEFAULT_INTAKE_DIR, registry_path=DEFAULT_REGISTRY_PATH, apply=True)
        promoted = [r for r in intake_results if r.action == "promoted"]
        demoted = [r for r in intake_results if r.action in ("demoted", "rejected")
                   and r.from_status]
        intake_detail = (f"裁决 {len(intake_results)} 份："
                         f"promote {len(promoted)} / demote {len(demoted)}")
        _write_status("strategy_intake", True, intake_detail)
        if promoted or demoted:
            logger.info("[pipeline] strategy intake: %s", intake_detail)
    except Exception as exc:  # noqa: BLE001 - 准入失败不阻塞管线
        logger.warning("[pipeline] strategy intake failed: %r", exc)
        _write_status("strategy_intake", False, str(exc))

    # 3.5: 决策快照（W3）——计划导出后立即落一份可追溯快照
    try:
        from src.services.decision_snapshot_service import refresh
        refresh()
    except Exception as exc:  # noqa: BLE001 - 快照失败不阻塞管线
        logger.warning("[pipeline] decision snapshot refresh failed: %r", exc)

    # 4: 生成账户决策包（R1：决策对象=真实持仓+现金，非 CB 策略 diff）
    try:
        from bot.commands.order_sheet import _build_sheet_text
        from src.notification import NotificationService
        from src.services.cb_signal_bridge import load_cb_plan
        from src.services.notification_digest_service import (
            DIGEST_BYPASS_ATTR, append_to_bus)

        text = _build_sheet_text()
        plan = load_cb_plan() or {}

        # 持仓符号集（决策包 symbols）从快照取真实账户，而非 CB 契约目标
        held_symbols: list = []
        try:
            from src.services.portfolio_service import PortfolioService
            snapshot = PortfolioService().get_portfolio_snapshot(
                cost_method="fifo", include_realtime=False)
            for account in snapshot.get("accounts") or []:
                for position in account.get("positions") or []:
                    # 2026-12-01 修两处：
                    # 1) 单个持仓的 quantity 不可解析时，原先会让外层 broad
                    #    except 触发，整个 held_symbols 变成空列表——一行坏数据
                    #    毁掉全部持仓符号集。改为逐行容错。
                    # 2) quantity=inf 通过 `> 0`，被当成有效持仓。
                    try:
                        quantity = float(position.get("quantity") or 0)
                    except (TypeError, ValueError):
                        continue
                    if not math.isfinite(quantity) or quantity <= 0:
                        continue
                    digits = "".join(
                        ch for ch in str(position.get("symbol")) if ch.isdigit())
                    held_symbols.append(digits)
        except Exception as exc:  # noqa: BLE001 - 符号集缺失不阻塞推送
            logger.warning("[pipeline] 持仓符号集读取失败: %r", exc)

        logical_id = f"daily_operation_sheet:{date.today().isoformat()}"
        dedup = f"daily_pipeline:{date.today().isoformat()}"
        payload = {
            "artifact_type": "daily_operation_sheet",
            "logical_id": logical_id,
            "source": "daily_pipeline",
            "priority": "high",
            "symbols": sorted(set(held_symbols)),
            "status": "ready" if held_symbols else "degraded",
            "pit_end": plan.get("pit_end"),
            "plan_generated_at": plan.get("generated_at"),
        }
        notifier = NotificationService()
        if text.startswith("⚠"):
            # 门槛拒绝：即时告警送达，不进摘要总线压到晚间
            result = notifier.send_with_results(
                text, route_type="system_error", dedup_key=dedup)
        else:
            # 盘前决策包契约：①总线留索引（logical_id 替换语义，晚间摘要
            # 只列一行）②立即直发到渠道——report 路由默认被摘要总线拦截
            # 会压到 18:00，违背 09:00 盘前推送。
            append_to_bus(content=text, route_type="report", severity="info",
                          dedup_key=dedup, structured_payload=payload)
            setattr(notifier, DIGEST_BYPASS_ATTR, True)
            result = notifier.send_with_results(
                text, route_type="report", dedup_key=dedup,
                structured_payload=payload)
        # B2（OPTIMIZATION-PLAN-V2）：区分"决策完成"与"通知送达"——
        # 通知失败不埋没决策，但落盘待补发载荷并允许当日调度器自动轻量补发（最多 5 次）。
        notify_ok = bool(getattr(result, "success", False))
        if notify_ok:
            _clear_pending_notify()
        else:
            _save_pending_notify(
                text=text,
                route_type="system_error" if text.startswith("⚠") else "report",
                dedup_key=dedup,
                structured_payload=None if text.startswith("⚠") else payload,
                bypass_digest=not text.startswith("⚠"),
            )
        _write_status("push_order_sheet", True,
                      detail="" if notify_ok else "通知未送达（稍后自动补发）",
                      notify_ok=notify_ok, notify_retries=0)
        if not notify_ok:
            logger.error("[pipeline] 操作单通知未送达（status=%s）",
                         getattr(result, "status", "?"))
            _alert_failure_custom("操作单已生成但通知未送达——请检查飞书渠道；"
                                  "单据内容可用 /操作单 查询。")
        logger.info("[pipeline] 操作单已推送（notify_ok=%s）", notify_ok)
        return True
    except Exception as exc:  # noqa: BLE001
        _write_status("push_order_sheet", False, str(exc))
        _alert_failure("push_order_sheet")
        return False


_PIPELINE_LOCK_PATH = _ROOT / "output" / "pipeline.lock"


def _is_pid_alive(pid: int) -> Optional[bool]:
    """检测进程是否存活：True=活着，False=已退出/僵尸，None=无法判定（保守视为活着）。"""
    if pid <= 0:
        return False
    try:
        import psutil
    except ImportError:
        return None
    try:
        if not psutil.pid_exists(pid):
            return False
        proc = psutil.Process(pid)
        return proc.status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False
    except psutil.AccessDenied:
        return True
    except Exception:  # noqa: BLE001
        return None


def _acquire_pipeline_lock():
    """O_EXCL 抢锁；陈旧锁（持锁 PID 已退出或锁文件损坏）有界抢占。返回锁路径或 None。"""
    _PIPELINE_LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            fh = os.open(str(_PIPELINE_LOCK_PATH),
                         os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fh, str(os.getpid()).encode())
            finally:
                os.close(fh)
            return _PIPELINE_LOCK_PATH
        except FileExistsError:
            stale = False
            try:
                holder = int(_PIPELINE_LOCK_PATH.read_text(encoding="utf-8").strip())
                alive = _is_pid_alive(holder)
                stale = (alive is False)
            except ValueError:
                stale = True
            except OSError:
                return None
            if not stale:
                return None
            logger.warning("[pipeline] 陈旧管线锁（持锁进程已不存在）——抢占")
            try:
                _PIPELINE_LOCK_PATH.unlink(missing_ok=True)
            except OSError:
                return None
    return None


def _check_cross_section_coverage(
    min_bonds: int = 200,
    expected_date: date | None = None,
    today: date | None = None,
) -> bool:
    """assemble 后护栏：PIT 末端必须达到最近完整交易日。

    - 日期滞后（如机器休眠后 Windows PIT 任务与 09:00 管线同时补跑，
      管线在 Windows 任务 assemble 前读到 T-2）→ 返回 False 阻断操作单，
      调度器 5 分钟后重试，待 PIT 追平后再生成。
    - 截面券数过低只告警不失败（目标债优先队列仍可导出），返回 True。
    - 日历不可用/读取异常 fail-open，返回 True。
    """
    today = today or date.today()
    try:
        import pandas as pd

        parquet = (_REPO_ROOT / "quant_research" / "data" / "pit"
                   / "convertible_pit.parquet")
        table = pd.read_parquet(parquet, columns=["as_of", "symbol"])
        latest = table["as_of"].max()
        latest_date = pd.Timestamp(latest).date()
        n_bonds = int(table.loc[table["as_of"] == latest, "symbol"].nunique())

        if expected_date is None:
            from src.core.trading_calendar import get_effective_trading_date
            expected_date = get_effective_trading_date("cn")
        # 日历 fallback 返回今天时无法判断前一交易日，按 fail-open 处理。
        if expected_date < today and latest_date < expected_date:
            message = (
                f"PIT 末端 {latest_date} 落后于最近完整交易日 {expected_date}"
                "——今日不生成操作单；等待 PIT 增量/assemble 完成后重试"
            )
            _alert_failure_custom(message)
            logger.warning("[pipeline] PIT stale: %s", message)
            return False

        if n_bonds < min_bonds:
            _alert_failure_custom(
                f"PIT 覆盖率过低：{latest_date} 截面仅 {n_bonds} 只"
                f"（阈值 {min_bonds}）——增量管道疑似断裂，请在周日全量刷新前"
                "手动执行 py scripts/update_pit_tail.py（quant_research/）")
            logger.warning("[pipeline] cross-section coverage low: %d bonds", n_bonds)
        return True
    except Exception as exc:  # noqa: BLE001 - 护栏失败不影响管线主流程
        logger.warning("[pipeline] coverage check failed: %r", exc)
        return True


def _alert_failure_custom(message: str) -> None:
    """带自定义文案的 system_error 告警（护栏用）。"""
    try:
        from src.notification import NotificationService

        NotificationService().send(
            message, route_type="system_error",
            dedup_key=f"pipeline_guard:{date.today().isoformat()}")
    except Exception:  # noqa: BLE001
        pass


def _alert_failure(step: str) -> None:
    """管线失败 → 推 system_error 告警（不中断其他任务）。"""
    try:
        from src.notification import NotificationService

        NotificationService().send(
            f"每日管线步骤失败：{step}（{datetime.now().strftime('%H:%M')}）",
            route_type="system_error",
            dedup_key=f"pipeline_fail:{date.today().isoformat()}")
    except Exception:  # noqa: BLE001
        pass


def should_run_pipeline_now(now: datetime | None = None) -> bool:
    now = now or datetime.now()
    try:
        hh, mm = DAILY_PIPELINE_TIME.split(":")[:2]
        return now.hour * 60 + now.minute >= int(hh) * 60 + int(mm)
    except (ValueError, AttributeError):
        return False


def daily_pipeline_background_task(config, config_provider=None):
    """供 runtime_scheduler 注册的后台任务（轮询模式）。"""

    def _task() -> None:
        try:
            if not should_run_pipeline_now():
                return
            run_daily_pipeline()
        except Exception as exc:  # noqa: BLE001
            logger.exception("[pipeline] background task failed: %r", exc)

    return {
        "name": "daily_pipeline",
        "task": _task,
        "interval_seconds": 300,
        "run_immediately": False,
    }
