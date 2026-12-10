# -*- coding: utf-8 -*-
"""每日管线 PIT 末端新鲜度护栏（assemble 后、操作单前）。"""
from __future__ import annotations

from datetime import date

import pandas as pd

from src.services import daily_pipeline_service as svc


def _write_pit(tmp_path, latest: str, symbols: int = 200) -> None:
    parquet = tmp_path / "quant_research" / "data" / "pit" / "convertible_pit.parquet"
    parquet.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({
        "as_of": pd.to_datetime([latest] * symbols),
        "symbol": [f"S{i:04d}" for i in range(symbols)],
    }).to_parquet(parquet, index=False)


def test_pit_behind_last_completed_session_blocks_order_sheet(tmp_path, monkeypatch):
    _write_pit(tmp_path, "2026-10-27")
    monkeypatch.setattr(svc, "_REPO_ROOT", tmp_path)
    alerts: list[str] = []
    monkeypatch.setattr(svc, "_alert_failure_custom", lambda msg: alerts.append(msg))

    assert svc._check_cross_section_coverage(
        expected_date=date(2026, 10, 28), today=date(2026, 10, 29),
    ) is False
    assert alerts and "落后" in alerts[0]


def test_pit_current_session_passes(tmp_path, monkeypatch):
    _write_pit(tmp_path, "2026-10-28")
    monkeypatch.setattr(svc, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(svc, "_alert_failure_custom", lambda msg: None)

    assert svc._check_cross_section_coverage(
        expected_date=date(2026, 10, 28), today=date(2026, 10, 29),
    ) is True


def test_low_coverage_still_passes_with_warning(tmp_path, monkeypatch):
    _write_pit(tmp_path, "2026-10-28", symbols=10)
    monkeypatch.setattr(svc, "_REPO_ROOT", tmp_path)
    alerts: list[str] = []
    monkeypatch.setattr(svc, "_alert_failure_custom", lambda msg: alerts.append(msg))

    assert svc._check_cross_section_coverage(
        expected_date=date(2026, 10, 28), today=date(2026, 10, 29),
    ) is True
    assert alerts and "覆盖率过低" in alerts[0]


def test_acquire_pipeline_lock_reclaims_dead_pid_and_respects_live_or_unknown(tmp_path, monkeypatch):
    """陈旧锁（已死 PID）必须正常抢占且不抛 NoSuchProcess；活 PID 与缺失 psutil 保守不删锁。"""
    lock_path = tmp_path / "pipeline.lock"
    monkeypatch.setattr(svc, "_PIPELINE_LOCK_PATH", lock_path)

    # 1) 持锁进程已退出 -> 自动抢占成功
    lock_path.write_text("999999", encoding="utf-8")
    monkeypatch.setattr(svc, "_is_pid_alive", lambda pid: False)
    acquired = svc._acquire_pipeline_lock()
    assert acquired == lock_path
    assert lock_path.read_text(encoding="utf-8").strip() == str(svc.os.getpid())

    # 2) 持锁进程存活 -> 返回 None 且保留锁文件
    monkeypatch.setattr(svc, "_is_pid_alive", lambda pid: True)
    assert svc._acquire_pipeline_lock() is None
    assert lock_path.exists()

    # 3) 无法判定（如缺少 psutil）-> 保守视为活着，不得误删锁
    monkeypatch.setattr(svc, "_is_pid_alive", lambda pid: None)
    assert svc._acquire_pipeline_lock() is None
    assert lock_path.exists()
    lock_path.unlink()


def test_same_day_notify_retry_delivers_without_rerunning_pipeline_and_caps_retries(tmp_path, monkeypatch):
    """当日 ok=True 但 notify_ok=False 时，下轮仅轻量补发待发载荷并受最大重试次数上限约束。"""
    import json
    import src.notification as notif_mod

    status_file = tmp_path / "pipeline_status.json"
    pending_file = tmp_path / "pipeline_pending_notify.json"
    monkeypatch.setattr(svc, "_STATUS_FILE", status_file)
    monkeypatch.setattr(svc, "_PENDING_NOTIFY_FILE", pending_file)
    monkeypatch.setattr(svc, "_run_step", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("不应重跑上游步骤")))

    today_iso = date.today().isoformat()
    status_file.write_text(json.dumps({
        "date": today_iso, "ok": True, "notify_ok": False, "notify_retries": 0, "last_step": "push_order_sheet",
    }), encoding="utf-8")
    pending_file.write_text(json.dumps({
        "date": today_iso, "text": "【今日操作单】测试", "route_type": "report",
        "dedup_key": f"daily_pipeline:{today_iso}", "bypass_digest": True,
    }), encoding="utf-8")

    # 1) 首次补发仍失败 -> 递增 notify_retries，保留 pending 文件
    class _FailNotifier:
        def send_with_results(self, content, **kw):
            return type("R", (), {"success": False, "status": "all_failed"})()

    monkeypatch.setattr(notif_mod, "NotificationService", _FailNotifier)
    assert svc._run_daily_pipeline_locked(force=False) is True
    st1 = json.loads(status_file.read_text(encoding="utf-8"))
    assert st1["notify_ok"] is False and st1["notify_retries"] == 1
    assert pending_file.exists()

    # 2) 下轮网络恢复 -> 补发成功，置 notify_ok=True 并清理 pending 文件
    sent = []

    class _OkNotifier:
        def send_with_results(self, content, **kw):
            sent.append((content, kw))
            return type("R", (), {"success": True, "status": "sent"})()

    monkeypatch.setattr(notif_mod, "NotificationService", _OkNotifier)
    assert svc._run_daily_pipeline_locked(force=False) is True
    st2 = json.loads(status_file.read_text(encoding="utf-8"))
    assert st2["notify_ok"] is True and st2["notify_retries"] == 2
    assert not pending_file.exists()
    assert len(sent) == 1 and sent[0][0] == "【今日操作单】测试"

    # 3) 达到最大重试上限后不再继续打扰渠道
    status_file.write_text(json.dumps({
        "date": today_iso, "ok": True, "notify_ok": False,
        "notify_retries": svc.MAX_NOTIFY_RETRIES, "last_step": "push_order_sheet",
    }), encoding="utf-8")
    pending_file.write_text(json.dumps({"date": today_iso, "text": "x"}), encoding="utf-8")
    sent.clear()
    assert svc._run_daily_pipeline_locked(force=False) is True
    assert sent == []
