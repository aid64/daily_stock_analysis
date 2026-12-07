# -*- coding: utf-8 -*-
"""半自动交易助手视图端点（蓝图 ③-C / ①-E.2）

- GET /assistant/health-view   运行健康五要素（信号新鲜度/推送/操作单/信号数/异常）
- GET /assistant/comparison    模拟账本 vs 真实账本逐笔对比

与 bot 命令（/健康 /对比）同一数据源（services 层），本路由只是 Web 视图。
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

import asyncio
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

router = APIRouter()

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_PLAN_PATH = (_PROJECT_ROOT.parent / "quant_research" / "output"
              / "paper_tracking" / "current_plan.json")


def _signal_freshness(today: date) -> Dict[str, Any]:
    from src.services.cb_signal_bridge import load_cb_plan

    plan = load_cb_plan()
    if plan is None:
        return {"available": False, "reason": "signal contract missing"}
    pit_end = str(plan.get("pit_end", ""))
    try:
        age_days = (today - date.fromisoformat(pit_end)).days
    except ValueError:
        age_days = None
    return {
        "available": True,
        "pit_end": pit_end,
        "age_days": age_days,
        "stale": age_days is None or age_days > 7,
        "n_targets": len(plan.get("targets") or {}),
        "latest_rebalance": plan.get("latest_rebalance"),
    }


def _push_stats(today: date) -> Dict[str, Any]:
    from src.services.notification_digest_service import (
        digest_already_sent, read_day_entries)

    entries = read_day_entries()
    holding_related = sum(1 for e in entries if e.get("holding_related"))
    return {
        "bus_count": len(entries),
        "holding_related_count": holding_related,
        "digest_sent": digest_already_sent(),
    }


def _today_sheet(today: date) -> Dict[str, Any]:
    from src.services.order_sheet_service import load_latest_sheet

    sheet = load_latest_sheet(today.isoformat())
    if sheet is None:
        return {"exists": False}
    return {
        "exists": True,
        "sheet_id": sheet.sheet_id,
        "status": sheet.status,
        "n_orders": len(sheet.orders),
        "n_holds": len(sheet.holds),
        "n_fills": len(sheet.fills),
        "total_buy_value": sheet.total_buy_value,
        "total_sell_value": sheet.total_sell_value,
    }


def _active_signals() -> Dict[str, Any]:
    try:
        from src.services.decision_signal_service import DecisionSignalService

        result = DecisionSignalService().list_signals(
            status="active", page=1, page_size=1)
        total = result.get("total")
        if total is None:
            total = len(result.get("items") or [])
        return {"count": int(total)}
    except Exception as exc:  # noqa: BLE001 - 视图不因信号库异常崩溃
        return {"count": None, "error": str(exc)}


@router.get("/runtime/status")
def runtime_status() -> Dict[str, Any]:
    """运行状态（Web 横幅 + 桌面托盘 tooltip 共用）。"""
    import time as _time

    from fastapi import Request as _Request  # noqa: F401

    started_at = getattr(_request_app_state().state, "started_at", None)
    uptime = _time.time() - started_at if started_at else None
    try:
        from bot.platforms.feishu_stream import get_feishu_stream_client
        # 2026-11-28 修：原先判据是 `is not None`，而 get_feishu_stream_client()
        # 在实例为 None 时会**惰性创建**，所以这个判据恒为 True——即便
        # start_background() 从未被调用、后台线程根本不存在。实测：全新进程里
        # 调一次该函数，_stream_client 从 None 变成实例，is_running=False、
        # _background_thread=None，而 runtime_status 依然报 feishu_alive=True。
        # 改为问客户端自己「是否真的在跑」。
        _fs_client = get_feishu_stream_client()
        feishu_alive = bool(_fs_client is not None and _fs_client.is_running)
    except Exception:  # noqa: BLE001
        feishu_alive = False
    pipeline = {}
    pf = _PROJECT_ROOT / "output" / "pipeline_status.json"
    if pf.exists():
        try:
            pipeline = json.loads(pf.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    decision_snapshot = None
    try:
        from src.services.decision_snapshot_service import load_latest_snapshot
        snap = load_latest_snapshot()
        if snap:
            decision_snapshot = {
                "snapshot_id": snap.get("snapshot_id"),
                "generated_at": snap.get("generated_at"),
                "pit_end": (snap.get("data_versions") or {}).get("pit_end"),
                "fresh": bool((snap.get("quality") or {}).get("fresh")),
            }
    except Exception:  # noqa: BLE001 - 快照缺失不影响状态端点
        decision_snapshot = None
    return {
        "running": True,
        "uptime_seconds": round(uptime, 0) if uptime else None,
        "feishu_stream_alive": feishu_alive,
        "last_pipeline_run": pipeline.get("last_run"),
        "last_pipeline_ok": pipeline.get("ok"),
        "decision_snapshot": decision_snapshot,
    }


def _request_app_state():
    from api.app import app
    return app


@router.get("/health-view")
def assistant_health_view() -> Dict[str, Any]:
    """运行健康五要素（与 bot /健康 同源）"""
    today = date.today()
    anomalies: List[str] = []
    signal = _signal_freshness(today)
    if not signal.get("available"):
        anomalies.append("CB 信号契约缺失")
    elif signal.get("stale"):
        anomalies.append("CB 信号数据超 7 天未更新")
    return {
        "date": today.isoformat(),
        "signal": signal,
        "push": _push_stats(today),
        "order_sheet": _today_sheet(today),
        "active_signals": _active_signals(),
        "anomalies": anomalies,
        "healthy": not anomalies,
    }


@router.get("/comparison")
def assistant_comparison(
    account_id: Optional[int] = None,
) -> Dict[str, Any]:
    """模拟账本 vs 真实账本逐笔对比（与 bot /对比 同源）"""
    try:
        from src.services.portfolio_analysis_context import (
            get_or_create_default_account)
        from src.services.portfolio_service import PortfolioService
        from src.services.simulation_ledger import SimulationLedger

        ledger = SimulationLedger()
        kwargs: Dict[str, Any] = {}
        if account_id is not None:
            kwargs["account_id"] = account_id
        else:
            service = PortfolioService()
            account = get_or_create_default_account(service)
            if account is not None:
                kwargs["account_id"] = int(account["account_id"])
            result = ledger.compare_with_real(service, **kwargs)
            return {**result, "comparison_date": date.today().isoformat()}
        result = ledger.compare_with_real(
            PortfolioService(), **kwargs)
        return {**result, "comparison_date": date.today().isoformat()}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500,
            detail={"error": "comparison_failed", "message": str(exc)},
        ) from exc


@router.post("/order-sheets/fills")
def fill_order_sheet(body: Dict[str, Any]) -> Dict[str, Any]:
    """回填成交（与 bot /成交回填 同源）。body: {symbol, direction, price, quantity?}"""
    from bot.commands.fill import _do_fill

    symbol = str(body.get("symbol", ""))
    direction = str(body.get("direction", ""))
    price = body.get("price")
    quantity = body.get("quantity", 100)
    if not symbol or direction not in ("buy", "sell") or not price:
        raise HTTPException(
            status_code=400,
            detail={"error": "invalid_body",
                    "message": "需要 symbol/direction(buy|sell)/price，quantity 可选"})
    try:
        message = _do_fill(symbol, direction, float(quantity), float(price))
        return {"ok": True, "message": message}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500,
            detail={"error": "fill_failed", "message": str(exc)},
        ) from exc


# 2026-11-27 修：limit 原先只有 max(1, limit) 下限，没有上限——实测
# ?limit=1000 与 ?limit=100000 都返回全部 57 个目录。当前目录少所以无害，
# 但操作单目录按日累积，一年后就是 250+ 个，再叠加每日多份则更快。
# 与 /agent/chat/* 保持一致，加上 ge=1 与 le 上限。
_MAX_ORDER_SHEET_LIMIT = 100


@router.get("/order-sheets")
def assistant_order_sheets(
    limit: int = Query(10, ge=1, le=_MAX_ORDER_SHEET_LIMIT),
) -> Dict[str, Any]:
    """近期操作单列表（状态机概览）"""
    from src.services.order_sheet_service import SHEETS_DIR

    root = SHEETS_DIR
    if not root.exists():
        return {"sheets": []}
    sheets: List[Dict[str, Any]] = []
    day_dirs = sorted((d for d in root.iterdir() if d.is_dir()),
                      reverse=True)[: max(1, limit)]
    for day_dir in day_dirs:
        for f in sorted(day_dir.glob("*.json"), reverse=True):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                sheets.append({
                    "sheet_id": data.get("sheet_id"),
                    "trade_date": data.get("trade_date"),
                    "status": data.get("status"),
                    "n_orders": len(data.get("orders") or []),
                    "total_buy_value": data.get("total_buy_value"),
                    "total_sell_value": data.get("total_sell_value"),
                })
            except (json.JSONDecodeError, OSError):
                continue
    return {"sheets": sheets[:limit]}


# ── P4: SSE 通知流（桌面端主进程订阅 → Windows 系统通知弹出）──────────


@router.get("/stream/notifications")
async def stream_notifications(request: Request) -> StreamingResponse:
    """免鉴权通知流（SSE）：本机 127.0.0.1 绑定，桌面端主进程订阅。

    数据源：notification bus 当日 JSONL 新增行。
    事件格式：data: {"title": "...", "body": "...", "severity": "..."}


    心跳：每 30 秒发送 `: keepalive

` 防超时。
    """
    from src.services.notification_digest_service import _bus_path

    async def _generator():
        last_mtime = 0.0
        last_line_count = 0
        bus_file = _bus_path()
        while True:
            if await request.is_disconnected():
                break
            try:
                if bus_file.exists():
                    mtime = bus_file.stat().st_mtime
                    if mtime != last_mtime:
                        last_mtime = mtime
                        lines = bus_file.read_text(encoding="utf-8").splitlines()
                        new_lines = lines[last_line_count:]
                        last_line_count = len(lines)
                        for line in new_lines:
                            if line.strip():
                                try:
                                    entry = json.loads(line)
                                    payload = json.dumps({
                                        "title": entry.get("route_type", "info"),
                                        "body": line[:200],
                                        "severity": entry.get("severity", "info"),
                                    }, ensure_ascii=False)
                                    yield f"data: {payload}\n\n"
                                except json.JSONDecodeError:
                                    pass
            except asyncio.CancelledError:
                raise
            except Exception:
                pass
            yield ": keepalive\n\n"
            await asyncio.sleep(5)

    return StreamingResponse(
        _generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/v6-lab")
async def get_v6_lab() -> Dict[str, Any]:
    """v6.0 策略验证实验室只读接口：前向纸面成绩单、双引擎最新信号、卫星 A 雷达与 DSR/OOS/压测对比。"""
    from src.services.v6_lab_service import load_v6_lab_snapshot

    return load_v6_lab_snapshot()
