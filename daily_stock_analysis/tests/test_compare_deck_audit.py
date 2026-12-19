# -*- coding: utf-8 -*-
"""compare_deck_audit 审计判定单测（离线，无网络）。

覆盖任务08审计升级: marks 新鲜度三态 / 执行日志 exit 码 FAIL / verdict 三态 / 退出码传播。
行情、schtasks、baostock 交叉验证全部 mock，断言只依赖判定逻辑。"""

import contextlib
import importlib.util
import io
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

AUDIT = Path(__file__).resolve().parents[1] / "scripts" / "compare_deck_audit.py"
spec = importlib.util.spec_from_file_location("compare_deck_audit", AUDIT)
mod = importlib.util.module_from_spec(spec)
sys.modules.setdefault("compare_deck_audit", mod)
spec.loader.exec_module(mod)


def _ledger(marks_dates, strategies=None):
    return {"strategies": strategies or {"F_小市值20": {"cash": 100.0, "holds": [], "equity": 100.0}},
            "marks": [{"date": d} for d in marks_dates],
            "_control": {}}


def _run_audit(monkeypatch, tmp_path, ledger_dict, log_text, live=None, last_result="0",
               backup=True, snapshot=True, close_backup=True, now=None,
               pit_log=None):
    led = tmp_path / "ledger.json"
    led.write_text(json.dumps(ledger_dict, ensure_ascii=False), encoding="utf-8")
    log = tmp_path / "task.log"
    log.write_text(log_text, encoding="utf-8")
    monkeypatch.setattr(mod, "LEDGER", led)
    monkeypatch.setattr(mod, "TASK_LOG", log)
    monkeypatch.setattr(mod, "BACKUP_ROOT", tmp_path / "backups")
    # PIT 日志：审计用它区分「脚本没启动」与「部分活跃券失败」两种情况。
    # 审计读的是 PROJECT_DIR / "logs" / "pit_refresh.log"，所以两者都要 patch。
    (tmp_path / "logs").mkdir(exist_ok=True)
    (tmp_path / "logs" / "pit_refresh.log").write_text(pit_log or "", encoding="utf-8")
    monkeypatch.setattr(mod, "PROJECT_DIR", tmp_path)
    monkeypatch.setattr(mod, "CLOSE_BACKUP_ROOT", tmp_path / "backups_close")
    if backup:
        (tmp_path / "backups" / _today()).mkdir(parents=True)
    if close_backup:
        (tmp_path / "backups_close" / _today()).mkdir(parents=True)
    if snapshot:
        post = tmp_path / "postclose"
        post.mkdir()
        snap = post / f"compare_strategies.{_today().replace('-', '')}.json"
        snap.write_text(json.dumps(ledger_dict, ensure_ascii=False), encoding="utf-8")
        after_close = datetime.now().replace(hour=16, minute=0, second=0, microsecond=0)
        os.utime(snap, (after_close.timestamp(), after_close.timestamp()))
    monkeypatch.setattr(mod, "tencent_live", lambda codes: dict(live or {}))
    monkeypatch.setattr(mod, "exchange_stamp", lambda: "")
    close_xml = ('<Task><RegistrationInfo><URI>DSA_Deck_Close</URI></RegistrationInfo>'
                 '<Settings><WakeToRun>true</WakeToRun></Settings>'
                 '<Triggers><StartBoundary>2026-10-21T15:00:30+08:00</StartBoundary></Triggers>'
                 '<Actions><Exec><Arguments>run_hidden_sync.vbs -Mode close</Arguments></Exec></Actions></Task>')

    def _fake_run(cmd, *a, **k):
        joined = " ".join(str(x) for x in cmd)
        if "LastTaskResult" in joined:
            value = last_result
            if isinstance(last_result, dict):
                task = next((n for n in last_result if n in joined), None)
                value = last_result.get(task, "0") if task else "0"
            return SimpleNamespace(stdout=f"{value}\n", returncode=0)
        if "DSA_Deck_Close" in joined and "/XML" in joined:
            return SimpleNamespace(stdout=close_xml, returncode=0)
        return SimpleNamespace(stdout="已启用", returncode=0)

    monkeypatch.setattr(mod.subprocess, "run", _fake_run)
    fixed_now = now or datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)

    class _FakeDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now

    monkeypatch.setattr(mod, "datetime", _FakeDateTime)
    fake_bs = SimpleNamespace(login=lambda: None, logout=lambda: None,
                              query_history_k_data_plus=lambda *a, **k:
                              SimpleNamespace(error_code="1"))
    monkeypatch.setitem(sys.modules, "baostock", fake_bs)
    mod.results.clear()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mod.main()
    return rc, buf.getvalue(), [dict(r) for r in mod.results]


def _today(days=0):
    return (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")


def _row(rows, name):
    return next(r for r in rows if r["check"] == name)


def test_audit_fails_marks_stale_over_15_days(monkeypatch, tmp_path):
    """marks 距今>15天 → FAIL + 退出码1（旧实现仅查非空, 陈旧净值也判 PASS）。"""
    rc, out, rows = _run_audit(monkeypatch, tmp_path,
                               _ledger([_today(30)]),
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "marks 最新")["status"] == "FAIL"
    assert rc == 1
    assert "【异常】" in out


def test_audit_fails_missing_close_after_close(monkeypatch, tmp_path):
    """15:10 后仍是昨日 mark/无 close_done → marks/注册表 FAIL + 退出码1。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    after_close = datetime.now().replace(hour=16, minute=0, second=0, microsecond=0)
    rc, out, rows = _run_audit(monkeypatch, tmp_path,
                               _ledger([_today(1)]),
                               f"{_today()}T15:30:00 intraday start\n{_today()}T15:30:01 intraday exit=0\n",
                               now=after_close)
    assert _row(rows, "marks 最新")["status"] == "FAIL"
    assert _row(rows, "注册表")["status"] == "FAIL"
    assert rc == 1
    assert "【异常】" in out


def test_audit_ignores_scheduler_refused_duplicate(monkeypatch, tmp_path):
    """Intraday LastTaskResult=0x800710E0 但最近 runner exit=0 → 任务结果 PASS。"""
    led = _ledger([_today()])
    iso = datetime.strptime(_today(), "%Y-%m-%d").isocalendar()
    week_key = f"{iso[0]}-W{int(iso[1]):02d}"
    led["_control"] = {"close_done": _today(),
                       "rebalance_done": {_today()[:7]: "all"},
                       "week_rebalance_done": {week_key: "all"}}
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T15:30:00 intraday start\n{_today()}T15:30:01 intraday exit=0\n",
                               last_result={"DSA_Deck_Intraday": "2147946720"})
    assert _row(rows, "任务结果")["status"] == "PASS"


def test_audit_warns_marks_slightly_stale(monkeypatch, tmp_path):
    """marks 距今 11~15 天 → WARN（不阻断退出码）。"""
    rc, _, rows = _run_audit(monkeypatch, tmp_path,
                             _ledger([_today(12)]),
                             f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "marks 最新")["status"] == "WARN"
    assert rc == 0


def test_audit_fails_nonzero_exit_code(monkeypatch, tmp_path):
    """intraday 最近 exit=9 → 执行日志 FAIL（旧实现判 PASS 的缺陷）。"""
    rc, _, rows = _run_audit(monkeypatch, tmp_path,
                             _ledger([_today()]),
                             "2000-01-01T09:00:00 intraday start\n2000-01-01T09:00:01 intraday exit=9\n")
    assert _row(rows, "执行日志")["status"] == "FAIL"
    assert rc == 1


def test_audit_verdict_insufficient_when_core_not_pass(monkeypatch, tmp_path):
    """核心证据(抽样净值)WARN 且无 FAIL → 样本不足, 不得宣称正常; WARN 不阻断退出码。"""
    rc, out, rows = _run_audit(monkeypatch, tmp_path,
                               _ledger([_today()]),
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "marks 最新")["status"] == "PASS"
    assert _row(rows, "执行日志")["status"] == "PASS"
    assert _row(rows, "抽样净值")["status"] == "WARN"      # 无可抽样持仓
    assert "样本不足" in out
    assert "正常" not in out.replace("样本不足", "")
    assert rc == 0


def test_audit_verdict_normal_when_all_core_pass(monkeypatch, tmp_path):
    """核心证据全 PASS（含可抽样持仓）→ 正常。"""
    strategies = {"F_小市值20": {"cash": 41.2,
                                  "holds": [{"symbol": "510300.SH", "qty": 100, "price": 4.5}],
                                  "equity": 491.2}}
    led = _ledger([_today()], strategies=strategies)
    iso = datetime.strptime(_today(), "%Y-%m-%d").isocalendar()
    week_key = f"{iso[0]}-W{int(iso[1]):02d}"
    led["_control"] = {"close_done": _today(),
                       "rebalance_done": {_today()[:7]: "all"},
                       "week_rebalance_done": {week_key: "all"}}
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n",
                               live={"510300": 4.5})
    assert _row(rows, "marks 最新")["status"] == "PASS"
    assert _row(rows, "执行日志")["status"] == "PASS"
    assert _row(rows, "抽样净值")["status"] == "PASS"
    assert _row(rows, "注册表")["status"] == "PASS"
    assert _row(rows, "主动槽覆盖")["status"] == "PASS"
    assert _row(rows, "任务结果")["status"] == "PASS"
    assert _row(rows, "唤醒任务")["status"] == "PASS"
    assert "结论: 正常" in out
    assert rc == 0


def test_audit_slot_consistency_uses_last_mark_not_cost(monkeypatch, tmp_path):
    """浮亏 >3% 不是台账不自洽：F2 成本 12,401 / mark 12,006 应 PASS。"""
    led = _ledger([_today()], strategies={
        "F2_小市值5只神帖对照": {
            "cash": 6262.0,
            "holds": [
                {"symbol": "SZ001325", "qty": 100, "price": 34.42},
                {"symbol": "SZ001396", "qty": 100, "price": 26.97},
            ],
            "equity": 12006.0,
        },
    })
    led["marks"][-1]["equity"] = {"F2_小市值5只神帖对照": 12006.0}
    rc, _, rows = _run_audit(monkeypatch, tmp_path, led,
                             f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "槽位自洽")["status"] == "PASS"


def test_audit_slot_consistency_flags_stale_equity_field(monkeypatch, tmp_path):
    """槽位 equity 与最近 marks 不一致 → FAIL（真实台账漂移）。"""
    led = _ledger([_today()], strategies={
        "F2_小市值5只神帖对照": {"cash": 6262.0, "holds": [], "equity": 12401.0},
    })
    led["marks"][-1]["equity"] = {"F2_小市值5只神帖对照": 12006.0}
    rc, _, rows = _run_audit(monkeypatch, tmp_path, led,
                             f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "槽位自洽")["status"] == "FAIL"


def test_missing_mark_sessions_detects_trading_day_gap(monkeypatch):
    """相邻 marks 跳过一个交易日必须可见（不只检查最新一条）。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: d.weekday() < 5)
    gaps = mod._missing_mark_sessions([
        {"date": "2026-11-03"}, {"date": "2026-11-05"},
    ])
    assert gaps and "2026-11-04" in gaps[0]


def test_audit_warns_missing_backup_and_snapshot(monkeypatch, tmp_path):
    """备份/收盘快照缺失属于核心证据缺口，不得宣称正常。"""
    # 固定为交易日：2026-11-22 起审计对非交易日改判 PASS（休市本就不该有快照），
    # 若测试跑在周末，未打桩会把「休市 PASS」误当回归失败。
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    led = _ledger([_today()])
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n",
                               backup=False, snapshot=False, close_backup=False)
    assert _row(rows, "备份")["status"] == "WARN"
    assert _row(rows, "收盘备份")["status"] == "WARN"
    # 2026-11-26：收盘快照在 17:30 才由审计任务生成，未到点属「时间未到」而非
    # 「证据缺失」，审计改为 PASS 并说明；到点仍缺才 WARN。
    #
    # 2026-11-27 修：原实现用真实时钟推算期望值，但 _run_audit 默认把审计时钟钉在
    # 10:00（见其 now 参数）。两者一旦不一致就误判：白天跑恰好都是 PASS 掩盖了问题，
    # 17:30 后跑则期望 WARN、实际 PASS（实测 2026-11-27 22:xx 全量回归挂在这里，
    # 同文件单独跑 34 passed）。审计的时间判断本身是对的，改为显式给 _run_audit 传
    # now，把「未到点 PASS / 到点 WARN」两种时刻都固定下来验证。
    from datetime import datetime as _dt

    def _snapshot_status_at(hour: int) -> str:
        _, _, _rows = _run_audit(monkeypatch, tmp_path, led,
                                 f"{_today()}T09:00:00 intraday start" + chr(10) + f"{_today()}T09:00:01 intraday exit" + chr(10),
                                 backup=False, snapshot=False, close_backup=False,
                                 now=_dt(2026, 11, 26, hour, 0))
        return _row(_rows, "收盘快照")["status"]

    # 17:30 前：快照尚未到生成时间，属「时间未到」而非证据缺失
    assert _snapshot_status_at(10) == "PASS"
    # 17:30 后：应已生成却缺失，必须 WARN
    assert _snapshot_status_at(18) == "WARN"
    assert "样本不足" in out
    assert "结论: 正常" not in out
    assert rc == 0


def test_audit_warns_nonzero_task_result(monkeypatch, tmp_path):
    """任务调度器 LastTaskResult 非 0 → 任务结果 WARN，且不得宣称正常。"""
    strategies = {"F_小市值20": {"cash": 41.2,
                                  "holds": [{"symbol": "510300.SH", "qty": 100, "price": 4.5}],
                                  "equity": 491.2}}
    led = _ledger([_today()], strategies=strategies)
    iso = datetime.strptime(_today(), "%Y-%m-%d").isocalendar()
    week_key = f"{iso[0]}-W{int(iso[1]):02d}"
    led["_control"] = {"close_done": _today(),
                       "rebalance_done": {_today()[:7]: "all"},
                       "week_rebalance_done": {week_key: "all"}}
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n",
                               live={"510300": 4.5}, last_result="267009")
    assert _row(rows, "任务结果")["status"] == "WARN"
    assert "267009" in _row(rows, "任务结果")["detail"]
    assert "样本不足" in out
    assert "结论: 正常" not in out
    assert rc == 0


def test_audit_flags_partial_first_fill(monkeypatch, tmp_path):
    """首建仓只成交 C/D、主动槽全现金、周/月仍 [] → 注册表/主动槽 WARN，不得宣称正常。"""
    strategies = {
        "C_沪深300持有": {"cash": 269.5, "holds": [{"symbol": "510300.SH", "qty": 2900, "price": 4.185}], "equity": 12411.0},
        "D_红利低波持有": {"cash": 276.0, "holds": [{"symbol": "512890.SH", "qty": 10000, "price": 1.213}], "equity": 12411.0},
        "F_小市值20": {"cash": 12411.0, "holds": [], "equity": 12411.0},
    }
    led = _ledger([_today()], strategies=strategies)
    iso = datetime.strptime(_today(), "%Y-%m-%d").isocalendar()
    week_key = f"{iso[0]}-W{int(iso[1]):02d}"
    led["_control"] = {"close_done": _today(),
                       "rebalance_done": {_today()[:7]: []},
                       "week_rebalance_done": {week_key: []}}
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n",
                               live={"510300": 4.185, "512890": 1.213})
    assert _row(rows, "注册表")["status"] == "WARN"
    assert _row(rows, "主动槽覆盖")["status"] == "WARN"
    assert "样本不足" in out
    assert "结论: 正常" not in out
    assert rc == 0


def test_time_health_after_close_does_not_report_clock_skew():
    status, detail = mod.time_health("20261021161400", datetime(2026, 10, 21, 20, 35))
    assert status == "PASS" and "已收盘" in detail and "本机偏差约" not in detail


# ------------------------------------------------- 时间健康/多源同日比较（A4/A5）
def test_time_health_previous_day_stamp_is_not_clock_skew():
    """跨日旧戳不得被当成 8h 时钟偏差（A4 实测：10-20 16:14 vs 10-21 00:30）。

    2026-11-27：00:30 属未开盘时段，行情源本就还没有当日戳，状态改判 PASS；
    但核心意图不变——detail 里绝不能出现「本机偏差约」这类跨日相减结论。
    开盘后（09:35）同一旧戳仍必须是 WARN，见下一个测试。
    """
    status, detail = mod.time_health("20261020161400", datetime(2026, 10, 21, 0, 30))
    assert status == "PASS"
    assert "未开盘" in detail
    assert "本机偏差约" not in detail


def test_time_health_previous_day_stamp_warns_after_open():
    """开盘后仍持前一交易日戳 → 真断供，必须 WARN。"""
    status, detail = mod.time_health("20261020161400", datetime(2026, 10, 21, 9, 35))
    assert status == "WARN"
    assert "非当日" in detail
    assert "本机偏差约" not in detail


def test_time_health_same_day_pass():
    status, _ = mod.time_health("20261021093000", datetime(2026, 10, 21, 9, 35))
    assert status == "PASS"


def test_source_consistency_same_date_pass():
    """baostock 必须与腾讯**同一行情日**比较；10-20 收盘与 10-20 价一致 → PASS。"""
    status, detail = mod.source_consistency(
        [["2026-10-20", "4.2200"]], 4.22, "20261020161400",
        datetime(2026, 10, 21, 0, 30))
    assert status == "PASS" and "2026-10-20" in detail


def test_source_consistency_intraday_skips():
    """盘中腾讯是实时价、baostock 是上一收盘：跳过而不是误报背离。"""
    status, detail = mod.source_consistency(
        [["2026-10-21", "4.20"]], 4.22, "20261021100000",
        datetime(2026, 10, 21, 10, 0))
    assert status == "WARN" and "盘中" in detail


def test_source_consistency_flags_divergence_on_same_date():
    """同一行情日偏差>0.5% 仍必须 WARN（A5 的真异常路径不能丢）。"""
    status, detail = mod.source_consistency(
        [["2026-10-20", "4.4320"]], 4.22, "20261020161400",
        datetime(2026, 10, 21, 0, 30))
    assert status == "WARN" and "偏差" in detail


# ------------------------------------------------- 执行日志 start/exit 配对
def test_audit_warns_when_last_run_has_no_exit(monkeypatch, tmp_path):
    """最后一轮只有 start（被终止/仍在运行）→ WARN，不得拿上一条 exit 误判 PASS。"""
    rc, out, rows = _run_audit(
        monkeypatch, tmp_path, _ledger([_today()]),
        f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n"
        f"{_today()}T10:00:00 intraday start\n")
    row = _row(rows, "执行日志")
    assert row["status"] == "WARN" and "无 exit" in row["detail"]
    assert rc == 0 and "样本不足" in out


def test_audit_start_only_log_does_not_crash(monkeypatch, tmp_path):
    """旧实现遇 start-only 日志会 IndexError；新实现必须降级为 WARN。"""
    rc, _, rows = _run_audit(
        monkeypatch, tmp_path, _ledger([_today()]),
        f"{_today()}T09:00:00 intraday start\n")
    row = _row(rows, "执行日志")
    assert row["status"] == "WARN" and "无 exit" in row["detail"]
    assert rc == 0


def test_wake_task_status_pass():
    xml = ('<Task><RegistrationInfo><URI>DSA_Deck_Close</URI></RegistrationInfo>'
           '<Settings><WakeToRun>true</WakeToRun></Settings>'
           '<Triggers><StartBoundary>2026-10-21T15:00:30+08:00</StartBoundary></Triggers>'
           '<Actions><Exec><Arguments>run_hidden_sync.vbs -Mode close</Arguments></Exec></Actions></Task>')
    status, detail = mod.wake_task_status(xml)
    assert status == "PASS" and "sync" in detail


def test_wake_task_status_warns_on_wrong_mode():
    xml = ('<Task><URI>DSA_Deck_Close</URI>'
           '<Settings><WakeToRun>true</WakeToRun></Settings>'
           '<StartBoundary>2026-10-21T15:00:30</StartBoundary>'
           '<Arguments>run_hidden_sync.vbs -Mode intraday</Arguments></Task>')
    status, detail = mod.wake_task_status(xml)
    assert status == "WARN" and "mode_close=False" in detail


def test_wake_task_status_warns_when_disabled_or_missing_sync():
    xml = ('<Task><URI>DSA_Deck_Close</URI>'
           '<Settings><WakeToRun>true</WakeToRun><Enabled>false</Enabled></Settings>'
           '<StartBoundary>2026-10-21T15:00:30</StartBoundary>'
           '<Arguments>run_hidden.vbs</Arguments></Task>')
    status, detail = mod.wake_task_status(xml)
    assert status == "WARN" and "sync=False" in detail


def test_audit_treats_terminated_intraday_as_ok_when_last_exit_zero(monkeypatch, tmp_path):
    """267014(SCHED_S_TASK_TERMINATED) 但最近一轮 exit=0 → 不判 WARN。

    2026-11-22 实测：17:20 那轮启动后脚本连首行 start 都没写就被终止（日志末条
    是 16:20 exit=0），属 MultipleInstances=IgnoreNew 下的轮次重叠被杀，
    不是 runner 失败。与 2147946720 同理，以执行日志为准。
    """
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    led = _ledger([_today()])
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T16:20:03 intraday start\n{_today()}T16:20:08 intraday exit=0\n",
                               last_result={"DSA_Deck_Intraday": "267014"})
    assert _row(rows, "任务结果")["status"] == "PASS"
    assert "267014" not in _row(rows, "任务结果")["detail"]
    assert rc == 0


def test_audit_flags_note_lagging_behind_actions(monkeypatch, tmp_path):
    """note 判据按动作记录：note 日期之后仍有该槽位动作 → WARN。

    2026-11-22 修正：原判据按「note 有多旧」，把 8~13 个准确的历史 note 误报
    （E/I/J/K/M/O 最后动作就是 11-02，之后本无新动作）。真正该报的是
    「有动作但 note 没跟上」，实测只有 F / F2 / L 三例。
    """
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    strategies = {
        "F_小市值20": {"cash": 12411.0, "holds": [], "equity": 12411.0,
                       "note": "2026-11-03 调仓未成交"},
    }
    led = _ledger([_today()], strategies=strategies)
    led["_actions"] = {"2026-11-04": ["F_小市值20 月度再平衡→[SZ301037]"]}
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "note 过期")["status"] == "WARN"
    assert "F_小市值20" in _row(rows, "note 过期")["detail"]
    assert rc == 0


def test_audit_accepts_note_that_matches_last_action(monkeypatch, tmp_path):
    """note 日期之后该槽位无动作 → PASS（note 停在那天是正确的）。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    strategies = {
        "E_可转债双低": {"cash": 7069.28, "holds": [], "equity": 11601.97,
                        "note": "月度调仓 2026-11-02 目标4只 executable"},
    }
    led = _ledger([_today()], strategies=strategies)
    led["_actions"] = {"2026-11-02": ["E_可转债双低 月度调仓 目标4只"]}
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "note 过期")["status"] == "PASS"
    assert rc == 0


def test_audit_note_judge_uses_last_date_in_note(monkeypatch, tmp_path):
    """note 内含多个日期时取最后一个：写「2026-10-19 起 23 个交易日」不应被

    判为落后于 11-20 的动作。首日期判定会把已回写的最新 note 再次误报。
    """
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    strategies = {
        "L_北向择时": {"cash": 12411.0, "holds": [], "equity": 12411.0,
                       "note": "观察态持续至 2026-11-20：2026-10-19 起 23 个交易日不交易"},
    }
    led = _ledger([_today()], strategies=strategies)
    led["_actions"] = {"2026-11-20": ["L_北向择时[观察态] cash"]}
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{f"{_today()}T09:00:01 intraday exit=0"}\n")
    assert _row(rows, "note 过期")["status"] == "PASS"
    assert rc == 0


def test_audit_note_judge_ignores_bare_space_match(monkeypatch, tmp_path):
    """只用全名或「前缀+下划线」匹配：BUY 里的 Y 不得被当成 Y_确定性收益。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    strategies = {
        "Y_确定性收益": {"cash": 12411.0, "holds": [], "equity": 12411.0,
                        "note": "新 cohort 开账 2026-10-14"},
    }
    led = _ledger([_today()], strategies=strategies)
    led["_actions"] = {"2026-11-03": ["【部分】F_小市值20 BUY SZ301037 x100 拒绝"]}
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "note 过期")["status"] == "PASS"
    assert rc == 0


def test_audit_flags_fees_below_minimum_commission(monkeypatch, tmp_path):
    """费用一致性：fees_paid 低于成交笔数×¥5 → WARN（抓假成交/费用丢失）。

    2026-11-24 新增：执行内核每次成交都收最低佣金 5 元，所以 fees_paid 必然
    >= 成交笔数×5。违反说明要么消息声称成交而内核没收钱（假成交），要么
    fees_paid 被覆盖写丢。实测 13 个有成交槽位全部满足。
    """
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    strategies = {
        "E_可转债双低": {
            "cash": 1000.0, "equity": 11646.2, "holds": [],
            "_executed_keys": {"2026-11-24": ["a", "b", "c", "d", "e", "f"]},
            "fees_paid": 5.0,   # 6 笔应 >= 30
            "note": "test",
        },
    }
    led = _ledger([_today()], strategies=strategies)
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "费用一致性")["status"] == "WARN"
    assert "E_可转债双低" in _row(rows, "费用一致性")["detail"]
    assert rc == 0


def test_audit_passes_fee_check_when_consistent(monkeypatch, tmp_path):
    """费用充足时 PASS。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    strategies = {
        "E_可转债双低": {
            "cash": 1000.0, "equity": 11646.2, "holds": [],
            "_executed_keys": {"2026-11-24": ["a", "b", "c"]},
            "fees_paid": 15.0,   # 3 笔 × 5 = 15，刚好满足
            "note": "test",
        },
    }
    led = _ledger([_today()], strategies=strategies)
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led,
                               f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n")
    assert _row(rows, "费用一致性")["status"] == "PASS"
    assert rc == 0


def test_audit_warns_single_source_dependency(monkeypatch, tmp_path):
    """数据源健康：今日取价全部来自单一源 → WARN。

    2026-11-25 实测 akshare_tencent / akshare_sina / efinance 三源全天熔断，
    只剩 tickflow + tushare；29 项检查里此前没有一项会注意到。
    """
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    led = _ledger([_today()])
    log_text = (
        f"{_today()}T09:00:00 intraday start\n"
        f"{_today()}T09:00:01 intraday exit=0\n"
        f"{_today()} 09:00:02 INFO [实时行情] 113062 成功获取 (来源: tickflow)\n"
        f"{_today()} 09:00:03 INFO [实时行情] 113631 成功获取 (来源: tickflow)\n"
    )
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led, log_text)
    row = _row(rows, "数据源健康")
    assert row["status"] == "WARN"
    assert "单一源" in row["detail"] or "tickflow" in row["detail"]
    assert rc == 0


def test_audit_passes_when_sources_healthy(monkeypatch, tmp_path):
    """多源均衡时不告警。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    led = _ledger([_today()])
    lines = [f"{_today()}T09:00:00 intraday start", f"{_today()}T09:00:01 intraday exit=0"]
    for i, src in enumerate(["tickflow"] * 20 + ["tushare"] * 10 + ["efinance"] * 10):
        lines.append(f"{_today()} 09:00:{i:02d} INFO [实时行情] x 成功获取 (来源: {src})")
    lines.append(f"{_today()} 09:01:00 INFO [熔断] 数据源 akshare_sina 处于熔断状态，跳过")
    rc, out, rows = _run_audit(monkeypatch, tmp_path, led, "\n".join(lines) + "\n")
    row = _row(rows, "数据源健康")
    assert row["status"] == "PASS", row
    assert rc == 0


def test_audit_warns_pit_close_1_when_script_never_started(monkeypatch, tmp_path):
    """PIT_Close=1 且日志里连 start 行都没有 → 脚本没启动，是故障不是设计退出。

    2026-11-27 实测：refresh_pit.ps1 混入中文注释后 PowerShell 5.1 解析失败，
    脚本立即 exit=1、不写任何日志。原审计把退出码 1 无条件当「设计性退出」，
    于是 PIT 数据静默停在 11-26 而审计全程 PASS。
    """
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    led = _ledger([_today()])
    rc, out, rows = _run_audit(
        monkeypatch, tmp_path, led,
        f"{_today()}T09:00:00 intraday start" + chr(10) + f"{_today()}T09:00:01 intraday exit=0" + chr(10),
        backup=False, snapshot=False, close_backup=False,
        last_result={"DSA_PIT_Close": "1"},
        pit_log="",
    )
    assert _row(rows, "任务结果")["status"] == "WARN"
    assert "DSA_PIT_Close=1" in _row(rows, "任务结果")["detail"]
    assert "未启动" in _row(rows, "任务结果")["detail"]


def test_audit_passes_pit_close_1_when_last_log_round_succeeded(monkeypatch, tmp_path):
    """PIT_Close=1 但日志末轮 exit=0 → 脚本能跑，1 是更早失败的残留，不判 WARN。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    led = _ledger([_today()])
    rc, out, rows = _run_audit(
        monkeypatch, tmp_path, led,
        f"{_today()}T09:00:00 intraday start" + chr(10) + f"{_today()}T09:00:01 intraday exit=0" + chr(10),
        backup=False, snapshot=False, close_backup=False,
        last_result={"DSA_PIT_Close": "1"},
        pit_log=(f"{_today()}T16:40:00 pit-refresh start scope=active" + chr(10)
                 + f"{_today()}T16:45:00 pit-refresh exit=0" + chr(10)),
    )
    assert _row(rows, "任务结果")["status"] == "PASS"


def test_baostock_timeout_degrades_to_warn_promptly(monkeypatch):
    """baostock 无响应时必须在硬超时内快速退出并抛 TimeoutError，不得卡死 15 分钟（267014 回归）。"""
    import time
    import pytest

    def _hanging_login():
        time.sleep(5.0)

    fake_bs = SimpleNamespace(
        login=_hanging_login,
        logout=lambda: None,
        query_history_k_data_plus=lambda *a, **k: SimpleNamespace(error_code="1"),
    )
    monkeypatch.setitem(sys.modules, "baostock", fake_bs)
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        mod._fetch_baostock_close_rows("sh.510300", "2026-12-01", "2026-12-08", timeout=0.15)
    assert (time.monotonic() - started) < 1.5


def test_audit_quant_snapshot_backup_pass_and_missing_manifest_warn(monkeypatch, tmp_path):
    """量化快照备份观测项：当日目录含 QUANT_MANIFEST.txt 判 PASS，缺清单判 WARN 且不阻断退出码。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    log_txt = f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n"

    case1 = tmp_path / "missing_manifest"
    (case1 / "backups_close" / "quant" / _today()).mkdir(parents=True)
    rc1, _, rows1 = _run_audit(monkeypatch, case1, _ledger([_today()]), log_txt)
    assert rc1 == 0
    assert _row(rows1, "量化快照备份")["status"] == "WARN"
    assert "QUANT_MANIFEST.txt" in _row(rows1, "量化快照备份")["detail"]

    case2 = tmp_path / "valid_manifest"
    qdir = case2 / "backups_close" / "quant" / _today()
    qdir.mkdir(parents=True)
    (qdir / "QUANT_MANIFEST.txt").write_text("date=today\n", encoding="utf-8")
    rc2, _, rows2 = _run_audit(monkeypatch, case2, _ledger([_today()]), log_txt)
    assert rc2 == 0
    assert _row(rows2, "量化快照备份")["status"] == "PASS"


def test_audit_pit_log_over_4000_lines_and_warns_on_mass_active_failure(monkeypatch, tmp_path):
    """coverage.json 超 4000 行不得把 start 行截丢；大面积活跃券失败或截面裁剪必须报 WARN。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: True)
    intraday_log = f"{_today()}T09:00:00 intraday start\n{_today()}T09:00:01 intraday exit=0\n"
    long_cov = "\n".join(f'    "128{i:03d}.SZ": {{"last": "2026-12-18"}}' for i in range(4500))

    # 场景 A：仅 1 只活跃券失败、未裁剪截面、日志超 4500 行 → 不得误报“无 start 记录”，判 PASS
    minor_dir = tmp_path / "minor"
    minor_dir.mkdir()
    minor_pit_log = (
        f"{_today()}T16:40:00 pit-refresh start scope=active\n"
        f"{_today()} 16:44:00 | INFO | pit_tail_update | 完成: 更新 304, 已最新 5, 失败 1（活跃 1，陈旧 0）\n"
        f"{long_cov}\n"
        f"{_today()}T16:45:00 pit-refresh exit=1\n"
    )
    _, _, rows_ok = _run_audit(
        monkeypatch, minor_dir, _ledger([_today()]), intraday_log,
        last_result={"DSA_PIT_Close": "1"}, pit_log=minor_pit_log,
    )
    assert _row(rows_ok, "任务结果")["status"] == "PASS"
    assert "未启动" not in _row(rows_ok, "任务结果")["detail"]

    # 场景 B：116 只活跃券失败且尾部截面被裁剪 → 禁止掩盖为设计性退出，必须报 WARN
    deg_dir = tmp_path / "degraded"
    deg_dir.mkdir()
    degraded_pit_log = (
        f"{_today()}T19:03:16 pit-refresh start scope=active\n"
        f"{_today()} 19:33:13 | INFO | pit_tail_update | 完成: 更新 188, 已最新 6, 失败 116（活跃 116，陈旧 0）\n"
        f"{_today()} 19:34:39 WARNING 部分日截面裁剪: 去除尾部 1 个不完整交易日 ['{_today()}']\n"
        f"{long_cov}\n"
        f"{_today()}T19:35:47 pit-refresh exit=1\n"
    )
    _, _, rows_deg = _run_audit(
        monkeypatch, deg_dir, _ledger([_today()]), intraday_log,
        last_result={"DSA_PIT_Close": "1"}, pit_log=degraded_pit_log,
    )
    task_row = _row(rows_deg, "任务结果")
    assert task_row["status"] == "WARN"
    assert "活跃券失败 116 只" in task_row["detail"]
    assert "当日截面被裁剪" in task_row["detail"]


def test_audit_skips_intraday_coverage_grid_on_non_trading_day(monkeypatch, tmp_path):
    """非交易日（周末/法定假日）无需唤醒盘中轮，盘中覆盖项应直接报 PASS 而非未覆盖 WARN。"""
    monkeypatch.setattr(mod, "_is_exchange_trading_day", lambda d: False)
    _, _, rows = _run_audit(monkeypatch, tmp_path, _ledger([_today()]), "")
    cov_row = _row(rows, "盘中覆盖")
    assert cov_row["status"] == "PASS"
    assert "非交易日" in cov_row["detail"]
