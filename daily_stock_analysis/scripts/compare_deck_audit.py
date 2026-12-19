# -*- coding: utf-8 -*-
"""对比盘确定性审计脚本（检查员的工具：AI 只解读输出，不现场拼凑核查）。

只读。输出 PASS/WARN/FAIL 三态报告 + JSON（--json 供程序消费）。
核查项：
  1. 台账自洽性：marks 最新日期、_control 键推进、各槽 equity ≈ cash+Σ(qty×成本价)
  2. 执行日志：logs/compare_deck_task.log 最近 start/exit 与退出码
  3. 计划任务：DSA_Deck_Intraday 存在且已启用
  3b. 唤醒任务：DSA_Deck_Close 存在、WakeToRun、sync launcher、15:00:30
   3c. 轮次完整性：当日 start/exit 配对，暴露被强杀的轮次
  4. 抽样净值：3 只持仓 现价×qty+cash vs 台账 equity（容差 1%）
  5. 时间健康：交易所时间戳 vs 行情戳滞后（与本机时钟误差分开报，提醒用，不判失败）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import socket
import subprocess
import sys
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib import request as urlrequest

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))
LEDGER = PROJECT_DIR.parent / ".scratch" / "dsa-strategy-validation" / "compare_strategies.json"
TASK_LOG = PROJECT_DIR / "logs" / "compare_deck_task.log"
BACKUP_ROOT = PROJECT_DIR / "data" / "backups"
CLOSE_BACKUP_ROOT = PROJECT_DIR / "data" / "backups_close"
PIT_PATH = PROJECT_DIR.parent / "quant_research" / "data" / "pit" / "convertible_pit.parquet"
CAPITAL = 12411.0

# 2.74：本地交易日历降级可见性（判定口径零变化）。日历不可用仍按工作日放行，
# 但把降级次数与原因记下来，由报告末尾的检查项报出，不再无声。
_CALENDAR_DEGRADED = {"hits": 0, "reason": ""}


results: list[dict] = []


def check(name: str, status: str, detail: str) -> None:
    results.append({"check": name, "status": status, "detail": detail})


def _is_exchange_trading_day(d: date) -> bool:
    """本地交易所日历（XSHG）；不可用时按工作日 fail-open。"""
    try:
        import exchange_calendars as xcals
        import pandas as pd
        return bool(xcals.get_calendar("XSHG").is_session(pd.Timestamp(d)))
    except Exception as exc:
        try:
            from src.core.trading_calendar import lookup_cached_sse_trading_day
            cached = lookup_cached_sse_trading_day(d)
            if cached is not None:
                return cached
        except Exception:  # noqa: BLE001
            pass
        _CALENDAR_DEGRADED["hits"] = _CALENDAR_DEGRADED["hits"] + 1
        _CALENDAR_DEGRADED["reason"] = repr(exc)[:80]
        return d.weekday() < 5


# 日历临期阈值：剩余天数不超过此值就在审计里报 WARN。
#
# 取 60 天而不是 30：exchange-calendars 的数据随包发版，实际更新要经历
# 「发现到期 -> 升级依赖 -> 重新部署」三步，30 天窗口偏紧。而且实测当前
# last_session=2026-12-31 / today=2026-11-29 时 gap=32 天——阈值 30 会让这个
# 真实场景继续报 PASS，正好差两天，等于白改。
_CALENDAR_EXPIRY_WARN_DAYS = 60


def _calendar_last_session():
    # 交易所日历覆盖末端：综合 exchange-calendars 与本地 SSE 年度缓存（如 2027 官方日历）取最大覆盖末端。
    candidates = []
    err_reason = ""
    try:
        import exchange_calendars as xcals
        candidates.append(xcals.get_calendar("XSHG").last_session.date())
    except Exception as exc:
        err_reason = "日历库不可用: " + type(exc).__name__
    try:
        from src.core.trading_calendar import get_cached_sse_last_session
        cached_last = get_cached_sse_last_session()
        if cached_last is not None:
            candidates.append(cached_last)
    except Exception:  # noqa: BLE001
        pass
    if candidates:
        return max(candidates), ""
    return None, err_reason or "无法读取覆盖末端"


def _calendar_coverage_gap(today, last):
    # 覆盖天数差：正数为剩余天数，0 为最后一天，负数为已越界；last 为 None 时返回 None。
    if last is None:
        return None
    return (last - today).days


def _last_completed_session(now: datetime) -> date:
    """最近已收盘交易日：交易日 15:00 后为当日，否则回溯上一交易日。"""
    day = now.date()
    if not _is_exchange_trading_day(day) or (now.hour * 100 + now.minute) < 1500:
        day -= timedelta(days=1)
        for _ in range(30):
            if _is_exchange_trading_day(day):
                break
            day -= timedelta(days=1)
    return day


def _gap_slots(reason: str, led: dict) -> str:
    # 把缺失原因里的缺价标的映射到持有它们的槽位名（只读，不推断）。
    at = reason.find('缺价 [')
    if at < 0:
        return ''
    seg = reason[at:].split(']')[0]
    syms = [s.strip() for s in seg.split('[')[-1].split(',') if s.strip()]
    if not syms:
        return ''
    digs = []
    for s in syms:
        d = ''
        for ch in s:
            if ch.isdigit():
                d = d + ch
        if d:
            digs.append(d)
    hits = []
    for nm, slot in (led.get('strategies') or {}).items():
        for h in (slot.get('holds') or []):
            dg = ''
            for ch in str(h.get('symbol') or ''):
                if ch.isdigit():
                    dg = dg + ch
            if dg and dg in digs and nm not in hits:
                hits.append(nm)
    if not hits:
        return '；影响槽 未匹配'
    return '；影响槽 ' + '、'.join(hits)


def _gap_reason(day: str, lines=None) -> str:
    """缺失交易日的成因摘要：当日收盘轮次数、非零退出数、日志里的原因词。

    只读日志，不做推断；日志不可读时显式说明，不静默返回空串。
    """
    if lines is None:
        try:
            lines = TASK_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return "日志不可读"
    starts = 0
    exits = 0
    bad = 0
    reason = ""
    for ln in lines:
        if not ln.startswith(day):
            continue
        if "close start" in ln:
            starts += 1
        elif "close exit=" in ln:
            exits += 1
            tail = ln.split("close exit=", 1)[1].strip()
            code = tail.split(" ")[0] if tail else ""
            if code and code != "0":
                bad += 1
        if not reason and "【异常】" in ln:
            at = ln.find("【异常】")
            reason = ln[at:at + 44].strip()
    if starts == 0:
        return "当日无收盘轮" if exits == 0 else "有退出无启动（日志异常）"
    head = "收盘 %d 轮 / 非零退出 %d" % (starts, bad)
    if reason:
        return head + "；" + reason
    return head


def _missing_mark_sessions(marks: list[dict], limit: int = 5) -> list[str]:
    """相邻 marks 之间缺失的交易日（用于暴露静默跳日，而非只看最新一条）。"""
    dates = sorted({date.fromisoformat(str(m["date"])[:10]) for m in marks
                    if str(m.get("date") or "")[:10]})
    gaps: list[str] = []
    for prev, cur in zip(dates, dates[1:]):
        day = prev + timedelta(days=1)
        missing: list[str] = []
        while day < cur:
            if _is_exchange_trading_day(day):
                missing.append(day.isoformat())
            day += timedelta(days=1)
        if missing:
            gaps.append(f"{prev}→{cur} 缺 {','.join(missing)}")
    return gaps[-limit:]


def tencent_live(codes6: list[str]) -> dict[str, float]:
    out = {}
    try:
        raw = urlrequest.urlopen(urlrequest.Request(
            "http://qt.gtimg.cn/q=" + ",".join(codes6), headers={"User-Agent": "Mozilla/5.0"}),
            timeout=10).read().decode("gbk")
        for line in raw.strip().split("\n"):
            if "=" not in line:
                continue
            f = line.split('="', 1)[1].rstrip('";').split("~")
            if f[3] and float(f[3]) > 0:
                out[f[2]] = float(f[3])
    except Exception as exc:
        check("行情可达", "WARN", f"腾讯直连失败: {exc!r:.80}")
    return out


def exchange_stamp() -> str:
    try:
        raw = urlrequest.urlopen(urlrequest.Request(
            "http://qt.gtimg.cn/q=sh512890", headers={"User-Agent": "Mozilla/5.0"}),
            timeout=8).read().decode("gbk")
        ts = raw.split('="')[1].rstrip('";').split("~")[30]
        return ts
    except Exception:
        return ""


def time_health(stamp: str, now: datetime | None = None) -> tuple[str, str]:
    """交易所时间戳相对本机的滞后；跨日旧戳只标注，绝不做跨日相减。"""
    now = now or datetime.now()
    if not stamp:
        return "WARN", "交易所时间戳缺失"
    try:
        ex = datetime.strptime(stamp[:14], "%Y%m%d%H%M%S")
    except ValueError:
        return "WARN", f"交易所时间戳格式异常: {stamp[:16]}"
    if ex.date() != now.date():
        # 分两种: 本机非交易日 → 时间戳停在最后交易日属正常（2026-11-21 周六实测：
        # 原逻辑把周五 16:14 的戳判成 WARN，文案自己都写着「市场已收盘」，属噪声）。
        # 本机是交易日而戳非当日 → 才可能是真断供，保持 WARN。
        _today_is_session = _is_exchange_trading_day(now.date())
        if not _today_is_session:
            return "PASS", (f"本机非交易日（{now:%Y-%m-%d} 休市），"
                            f"交易所时间戳停在 {ex:%m-%d %H:%M} 属正常")
        # 2026-11-27 修：交易日但尚未开盘（09:30 前）时，行情源本就还没有当日戳，
        # 停在前一交易日收盘戳属正常。原判据一律 WARN，导致每天 00:00-09:30 的
        # 审计固定带一条噪声告警（08:30 实测）。开盘后才应要求当日戳。
        if now.hour * 100 + now.minute < 930:
            return "PASS", (f"交易日未开盘（{now:%H:%M}），"
                            f"交易所时间戳停在 {ex:%m-%d %H:%M} 属正常")
        return "WARN", f"交易所时间戳 {ex:%m-%d %H:%M} 非当日（市场已收盘），不计算行情戳滞后"
    if ex.hour * 100 + ex.minute >= 1500:
        return "PASS", f"交易所已收盘（{ex:%m-%d %H:%M}），不计算行情戳滞后"
    lag_min = abs((now - ex).total_seconds()) / 60
    status = "WARN" if lag_min > 12 * 60 else "PASS"
    return status, (f"交易所时间戳 {ex:%m-%d %H:%M} | 行情戳滞后约 {lag_min/60:.1f}h"
                    "（该量是行情源更新间隔，不是本机时钟误差；时钟已另测在秒级）")


_BAOSTOCK_TIMEOUT_S = 20.0


def _fetch_baostock_close_rows(
    code: str,
    start_date: str,
    end_date: str,
    timeout: float | None = None,
) -> list:
    """带硬超时的 baostock 日线查询：防止 17:30 远端无响应导致 15 分钟强杀（267014）。"""
    eff_timeout = _BAOSTOCK_TIMEOUT_S if timeout is None else float(timeout)
    rows: list = []
    err: list[BaseException] = []

    def _worker() -> None:
        prev_to = socket.getdefaulttimeout()
        socket.setdefaulttimeout(min(eff_timeout, 15.0))
        try:
            import baostock as bs

            bs.login()
            try:
                rs = bs.query_history_k_data_plus(
                    code, "date,close", start_date=start_date, end_date=end_date,
                )
                while rs.error_code == "0" and rs.next():
                    rows.append(rs.get_row_data())
            finally:
                bs.logout()
        except BaseException as exc:  # noqa: BLE001
            err.append(exc)
        finally:
            socket.setdefaulttimeout(prev_to)

    worker = threading.Thread(target=_worker, daemon=True)
    worker.start()
    worker.join(timeout=eff_timeout)
    if worker.is_alive():
        raise TimeoutError(f"baostock 超时 (>{eff_timeout:.0f}s)")
    if err:
        raise err[0]
    return rows


def source_consistency(bs_rows: list, tencent_price, stamp: str,
                       now: datetime | None = None) -> tuple[str, str]:
    """baostock 与腾讯按**同一行情日**比较；盘中不比较实时价与上一收盘。"""
    now = now or datetime.now()
    if not stamp:
        return "WARN", "交易所时间戳缺失, 无法同日比较"
    try:
        qdt = datetime.strptime(stamp[:14], "%Y%m%d%H%M%S")
    except ValueError:
        return "WARN", f"交易所时间戳格式异常: {stamp[:16]}"
    if qdt.date() == now.date() and qdt.hour * 100 + qdt.minute < 1500:
        return "WARN", "盘中不校验(腾讯为实时价, baostock 为上一收盘)"
    qdate = qdt.strftime("%Y-%m-%d")
    row = next((r for r in bs_rows if str(r[0]) == qdate), None)
    if row is None:
        return "WARN", f"baostock 缺 {qdate} 收盘"
    try:
        bs_close = float(row[1])
    except (TypeError, ValueError):
        return "WARN", f"baostock {qdate} 收盘无效"
    if not tencent_price:
        return "WARN", f"腾讯缺 {qdate} 价格"
    tt = float(tencent_price)
    if abs(bs_close - tt) / tt > 0.005:
        return "WARN", f"baostock {bs_close} vs 腾讯 {tt} 偏差>0.5% ({qdate})"
    return "PASS", f"baostock {bs_close} ≈ 腾讯 {tt} ({qdate})"


def wake_task_status(xml: str) -> tuple[str, str]:
    """DSA_Deck_Close 必须 enabled + WakeToRun + sync launcher + 15:00:30 触发器。"""
    if not xml or "<Task" not in xml or "DSA_Deck_Close" not in xml:
        return "WARN", "DSA_Deck_Close 未找到/无法解析"
    disabled = "<Enabled>false</Enabled>" in xml
    wake = "<WakeToRun>true</WakeToRun>" in xml
    sync = "run_hidden_sync.vbs" in xml
    mode_close = "-Mode close" in xml
    boundary = "15:00:30" in xml
    if wake and sync and mode_close and not disabled and boundary:
        return "PASS", "enabled/wake/sync/mode=close/15:00:30 均就绪"
    return "WARN", (f"enabled={not disabled} wake={wake} sync={sync} "
                    f"mode_close={mode_close} boundary_150030={boundary}")


def main() -> int:
    # 1. 台账
    led = {}
    try:
        led = json.loads(LEDGER.read_text(encoding="utf-8"))
        check("台账读取", "PASS", f"{LEDGER.name}")
    except Exception as exc:
        check("台账读取", "FAIL", repr(exc)[:120])
        _emit()
        return 2

    now = datetime.now()
    after_close = (now.hour * 100 + now.minute) >= 1510
    trading_today = _is_exchange_trading_day(now.date())
    marks = led.get("marks", [])
    if marks:
        last = marks[-1]
        last_date = str(last["date"])[:10]
        # 新鲜度三态: 15:10 后今日 mark 缺失 FAIL / >15 天 FAIL / >10 天 WARN / 新鲜 PASS。
        try:
            age_days = (now - datetime.strptime(last_date, "%Y-%m-%d")).days
            age_bad = False
        except ValueError:
            age_days = 9999
            age_bad = True
        if age_bad:
            check("marks 最新", "FAIL",
                  f"{last_date}，最新 mark 日期无法解析（按断供处理）")
        elif after_close and trading_today and last_date != now.date().isoformat():
            check("marks 最新", "FAIL",
                  f"{last_date}，15:10 后今日 mark 缺失（收盘未完成）")
        elif age_days > 15:
            check("marks 最新", "FAIL", f"{last_date} 距今 {age_days} 天 (>{15}天断供)")
        elif age_days > 10:
            check("marks 最新", "WARN", f"{last_date} 距今 {age_days} 天")
        else:
            check("marks 最新", "PASS", f"{last_date} ({len(marks)} 条)")
    else:
        check("marks 最新", "FAIL", "无任何净值记录")

    gaps = _missing_mark_sessions(marks) if marks else []
    gaps_detail = "相邻 marks 无缺失交易日"
    if gaps:
        _parts = []
        for _g in gaps:
            _seg = _g.split("缺 ", 1)
            if len(_seg) < 2:
                _parts.append(_g)
                continue
            _days = [d.strip() for d in _seg[1].split(",") if d.strip()]
            _annot = []
            for d in _days:
                _why = _gap_reason(d)
                _annot.append(d + '(' + _why + _gap_slots(_why, led) + ')')
            _parts.append(_seg[0] + "缺 " + ", ".join(_annot))
        gaps_detail = "; ".join(_parts)
    # 2026-11-26 修：原判据「有任何 gap 就 WARN」，而历史缺口（如 11-02/11-04 无
    # 收盘轮）永久存在、无法修复，会让 core 检查永久非 PASS，结论恒为「样本不足」。
    # 改为区分：缺口落在最近 15 个自然日内 → WARN（可能需要处理）；
    # 全部是更早的历史缺口 → PASS 但在 detail 里保留完整记录（不隐藏事实）。
    _recent_gaps = []
    for _g in gaps:
        for _tok in _g.replace("缺 ", "|").split("|")[-1].split(","):
            _d = _tok.strip().split("(")[0].strip()
            try:
                if (datetime.now().date() - date.fromisoformat(_d)).days <= 15:
                    _recent_gaps.append(_g)
                    break
            except ValueError:
                _recent_gaps.append(_g)
                break
    if _recent_gaps:
        check("marks 连续性", "WARN", gaps_detail)
    elif gaps:
        check("marks 连续性", "PASS",
              f"{len(gaps)} 处历史缺口均在 15 天前（不阻断判定）: {gaps_detail}")
    else:
        check("marks 连续性", "PASS", gaps_detail)

    ctrl = led.get("_control", {})
    ctrl_keys = {k: str(v)[:20] for k, v in ctrl.items() if k in ("close_done", "event_scan_last", "dividend_check_last", "erp_last_check")}
    check("_control 键", "PASS" if ctrl_keys else "WARN", json.dumps(ctrl_keys, ensure_ascii=False))

    # 2b. 收盘完成度: 注册表 + 主动槽覆盖。首建仓只成交 C/D 时这里必须 WARN。
    close_done = str(ctrl.get("close_done") or "")
    if close_done == now.strftime("%Y-%m-%d"):
        pending = []
        month_key = close_done[:7]
        month_done = (ctrl.get("rebalance_done") or {}).get(month_key)
        if month_done not in (None, "all"):
            pending.append(f"月度({month_done})")
        iso = datetime.strptime(close_done, "%Y-%m-%d").isocalendar()
        week_key = f"{iso[0]}-W{int(iso[1]):02d}"
        week_done = (ctrl.get("week_rebalance_done") or {}).get(week_key)
        if week_done not in (None, "all"):
            pending.append(f"周度({week_done})")
        check("注册表", "WARN" if pending else "PASS",
              "未完成: " + "; ".join(pending) if pending else "周/月均 all")
        excluded = ("C_沪深300持有", "D_红利低波持有", "X_事件套利",
                    "Y_确定性收益", "L_北向择时")
        active = [n for n in led.get("strategies", {}) if n not in excluded]
        invested = [n for n in active if led["strategies"][n].get("holds")]
        check("主动槽覆盖", "PASS" if invested else "WARN",
              f"{len(invested)}/{len(active)} 有持仓"
              + ("" if invested else "（仅基准/现金）"))
    else:
        if not trading_today:
            # 非交易日（周末/节假日）本就不该收盘：判 PASS 并说明，不制造假告警。
            # 2026-11-21 周六实测：原逻辑走 else 分支报「今日未收盘」WARN，属噪声。
            check("注册表", "PASS",
                  f"非交易日（{now:%Y-%m-%d} 休市），无需收盘；最近 close_done={close_done or '缺失'}")
            check("主动槽覆盖", "PASS", "非交易日，不做覆盖判定")
        elif after_close:
            check("注册表", "FAIL",
                  f"15:10 后今日仍未收盘 (close_done={close_done or '缺失'})")
            check("主动槽覆盖", "WARN", "今日未收盘")
        else:
            check("注册表", "PASS",
                  f"交易日未到收盘时点（{now:%H:%M}）；最近 close_done={close_done or '缺失'}")
            check("主动槽覆盖", "PASS", "未到收盘时点，不做覆盖判定")

    # 自洽: 槽位 equity 必须与最近一条 marks 一致。不能用 cash+成本价——
    # 正常浮亏超过 3% 时会误报（2026-10-31 F2 浮亏 3.2% 实测 FAIL）。
    last_equity = (marks[-1].get("equity") or {}) if marks else {}
    bad = []
    for name, s in led.get("strategies", {}).items():
        eq = float(s.get("equity") or 0)
        mark_eq = last_equity.get(name)
        if eq > 0 and mark_eq is not None:
            mark_eq = float(mark_eq)
            if abs(eq - mark_eq) / max(eq, 1) > 0.005:
                bad.append(f"{name}(字段¥{eq:,.0f} vs mark¥{mark_eq:,.0f})")
        if float(s.get("cash") or 0) < 0 or any(int(h.get("qty") or 0) < 0 for h in s.get("holds", [])):
            bad.append(f"{name}(负现金/负持仓)")
    check("槽位自洽", "PASS" if not bad else "FAIL", "全部自洽" if not bad else "; ".join(bad))

    # 净值停滞: 某槽 equity 连续 N 条 mark 完全不变 → 该槽实际上没有在建仓/估值。
    # 2026-11-20 实测: H_MWU_CB融合 从 11-03 起连续 13 个交易日 12461.80 不变,
    # 根因是债券 ETF 按 100 份/手导致一手 ¥1.4 万 > 单槽本金, 防御腿永远买不进;
    # 当时的审计对此零提示。
    # 分档（2026-11-20 校准）: 连续 6 档常是正常换手间隙（最近 5 个交易日无换手），
    # 故 WARN 阈值取 10（两周）。全期 23 档的 5 个槽位（B_轮动 / L_北向择时 /
    # N_技术形态对照 / X_事件套利 / Y_确定性收益）是已定性空仓: B/N/Y 从未启动、
    # L 观察态不交易、X 扫描中持续否决——它们长期不动属预期内, 故不判 FAIL，
    # 以免审计长期红着失去信号价值；只在该槽位出现新持仓或新成交时才值得再看。
    _FLAT_WARN = 10
    # 2026-11-27 修：原实现只靠这份硬编码名单判「已定性空仓」，名单漏了
    # G_MWU融合 / H_MWU_CB融合——两者 holds 都是空，净值=现金自然恒定，
    # 于是每天报「需确认是否卡住」。H 的根因其实早就写在上面注释里
    # （债券 ETF 一手 ¥1.4 万 > 单槽本金），只是没落到代码。
    # 改为名单 + 实时持仓双重判定：holds 为空的槽位，净值不动是算术必然，
    # 不是「卡住」；只有持有仓位却长期不换手才值得 WARN。
    _KNOWN_IDLE = frozenset({
        "B_轮动", "L_北向择时", "N_技术形态对照", "X_事件套利", "Y_确定性收益",
    })
    _empty_slots = {
        _nm for _nm, _s in (led.get("strategies") or {}).items()
        if not (_s.get("holds") or [])
    }
    _retired_slots = set(((led.get("_control") or {}).get("retired_slots") or ()))
    try:
        _eqs: dict[str, list[float]] = {}
        for _m in marks:
            for _nm, _v in (_m.get("equity") or {}).items():
                try:
                    _eqs.setdefault(_nm, []).append(float(_v))
                except (TypeError, ValueError):
                    continue
        _flat_warn = []
        _flat_known = []
        for _nm, _ser in _eqs.items():
            if not _ser:
                continue
            _run = 1
            _best = 1
            for _i in range(1, len(_ser)):
                if abs(_ser[_i] - _ser[_i - 1]) < 0.005:
                    _run += 1
                    _best = max(_best, _run)
                else:
                    _run = 1
            if _best < _FLAT_WARN:
                continue
            _desc = f"{_nm}(连续{_best}档¥{_ser[-1]:,.2f})"
            (_flat_known if (_nm in _KNOWN_IDLE or _nm in _empty_slots or _nm in _retired_slots) else _flat_warn).append(_desc)
        if _flat_warn:
            _tail = (f"；另有 {len(_flat_known)} 个已定性空仓槽位长期不动" if _flat_known else "")
            check("净值停滞", "WARN",
                  f"{len(_flat_warn)} 个槽位连续 ≥{_FLAT_WARN} 档净值不变（两周以上无换手，需确认是否卡住）: "
                  + "; ".join(_flat_warn) + _tail)
        elif _flat_known:
            check("净值停滞", "PASS",
                  f"仅 {len(_flat_known)} 个已定性空仓槽位长期不动: " + "; ".join(_flat_known))
        else:
            check("净值停滞", "PASS", f"无槽位连续 ≥{_FLAT_WARN} 档净值不变")
    except Exception as _exc:  # noqa: BLE001
        check("净值停滞", "WARN", f"判定失败: {_exc!r:.80}")

    # note 过期: slot["note"] 是展示字段（30 个写入点、0 个读取点、0 个清理点），
    # 各策略只在自己函数被执行时写自己的 note，旁路（熔断清仓、外部脚本）不写。
    # 判据（2026-11-22 修正）：不看「note 有多旧」，只看「note 日期之后该槽位是否还有
    # 动作记录」。原按天数判定会把 11 个准确的历史 note 误报成过期——例如 E 槽
    # note=2026-11-02「目标4只」之后再无动作，它本来就该停在那天。
    # 真正该报的是「有动作但 note 没跟上」，实测只有 F / F2 两例。
    try:
        _act_days = led.get("_actions") or {}
        _act_sorted = sorted(_act_days.keys())
        _stale_notes = []
        for _nm, _s in (led.get("strategies") or {}).items():
            if not isinstance(_s, dict) or _nm in _retired_slots:
                continue
            _note = str(_s.get("note") or "")
            # 取 note 里最后一个日期：note 可能写「起始日 2026-10-19 起 23 个交易日」，
            # 用第一个日期会把「已回写的最新 note」再次误判为落后（2026-11-22 实测）。
            _all_dates = re.findall(r"(20\d{2}-\d{2}-\d{2})", _note)
            if not _all_dates:
                continue
            _nd = max(_all_dates)
            _prefix = _nm.split("_")[0]
            _after = 0
            for _d in _act_sorted:
                if _d <= _nd:
                    continue
                _txt = json.dumps(_act_days.get(_d), ensure_ascii=False)
                # 只认全名或「前缀+下划线」；空格匹配会把「BUY SZ301037」里的 Y 
                # 误当成 Y_确定性收益（2026-11-22 实测），故去掉空格形式。
                if _nm in _txt or (_prefix + "_") in _txt:
                    _after += 1
            if _after > 0:
                _stale_notes.append(f"{_nm}(note {_nd}，其后仍有 {_after} 天动作未回写)")
        if _stale_notes:
            check("note 过期", "WARN",
                  f"{len(_stale_notes)} 个槽位 note 落后于动作记录（实际状态已变，需回写）: "
                  + "; ".join(_stale_notes))
        else:
            check("note 过期", "PASS", "所有 note 均与最新动作同步")
    except Exception as _exc:  # noqa: BLE001
        check("note 过期", "WARN", f"判定失败: {_exc!r:.80}")

    # 字段体积: 账本里有几个「只追加不裁剪」的字段, 会随交易日线性增长。
    # 2026-11-20 实测: veto_log 28 条 / 7959 字符（占账本 8.3%, 平均每条 284,
    # 日增约 340 字符）; credit_watch.median_history 逐日追加; universe_rule 每次
    # 月度调仓 +20 字符。三者均无任何裁剪/限长代码（检索 [-N:]/pop/del/limit 全为 0）。
    # 判定: 单字段序列化后超过 _FIELD_WARN_CHARS 即 WARN, 提示人工确认增长是否可持续。
    _FIELD_WARN_CHARS = 4000
    try:
        _big_fields = []
        for _nm, _s in (led.get("strategies") or {}).items():
            if not isinstance(_s, dict) or _nm in _retired_slots:
                continue
            for _k, _v in _s.items():
                if isinstance(_v, (list, dict)):
                    try:
                        _n = len(json.dumps(_v, ensure_ascii=False))
                    except (TypeError, ValueError):
                        continue
                    if _n >= _FIELD_WARN_CHARS:
                        _cnt = len(_v)
                        _big_fields.append(f"{_nm}.{_k}({_cnt} 项/{_n} 字符)")
        if _big_fields:
            check("字段体积", "WARN",
                  f"{len(_big_fields)} 个字段超过 {_FIELD_WARN_CHARS} 字符（只追加不裁剪，需确认增长是否可持续）: "
                  + "; ".join(_big_fields))
        else:
            check("字段体积", "PASS", f"无字段超过 {_FIELD_WARN_CHARS} 字符")
    except Exception as _exc:  # noqa: BLE001
        check("字段体积", "WARN", f"判定失败: {_exc!r:.80}")

    # 费用一致性：执行内核每次成交都收最低佣金（券商 5 元），所以
    # fees_paid 必然 >= 成交笔数 × 5。这条不变量能抓到两类问题：
    #   ① 消息/记录声称成交但内核没收钱（假成交，如 e_take_profit 丢弃 rejects）；
    #   ② fees_paid 被覆盖写丢（保存顺序错误）。
    # 2026-11-24 实测 13 个有成交的槽位全部满足，违反即异常。
    try:
        _fee_bad = []
        _fee_n = 0
        for _nm, _s in (led.get("strategies") or {}).items():
            if not isinstance(_s, dict) or _nm in _retired_slots:
                continue
            _ek = _s.get("_executed_keys") or {}
            _keys = 0
            if isinstance(_ek, dict):
                for _d, _arr in _ek.items():
                    if isinstance(_arr, list):
                        _keys += len(_arr)
            # 2026-11-26：runner 会把累计键数折入 _control.executed_key_count，
            # 然后裁剪 _executed_keys 到最近 30 天。这里取两者较大值——计数只增
            # 不减，裁剪后仍能保持检出力；老账本没有该字段时退回数数组。
            try:
                _cnt_map = (led.get("_control") or {}).get("executed_key_count") or {}
                _keys = max(_keys, int(_cnt_map.get(_nm) or 0))
            except (TypeError, ValueError, AttributeError):
                pass
            if _keys <= 0:
                continue
            _fee_n += 1
            try:
                _fees = float(_s.get("fees_paid") or 0)
            except (TypeError, ValueError):
                _fees = 0.0
            _floor = _keys * 5.0
            if _fees < _floor - 0.01:
                _fee_bad.append(f"{_nm}(成交{_keys}笔应≥¥{_floor:.0f} 实¥{_fees:.2f})")
        if _fee_bad:
            check("费用一致性", "WARN",
                  f"{len(_fee_bad)} 个槽位费用低于最低佣金合计（疑假成交或费用丢失）: "
                  + "; ".join(_fee_bad))
        elif _fee_n:
            check("费用一致性", "PASS", f"{_fee_n} 个有成交槽位的 fees_paid 均 ≥ 成交笔数×¥5")
        else:
            check("费用一致性", "PASS", "暂无成交记录，跳过")
    except Exception as _exc:  # noqa: BLE001
        check("费用一致性", "WARN", f"判定失败: {_exc!r:.80}")

    # 数据源健康：今天多源链是否还有冗余。2026-11-25 实测 akshare_tencent /
    # akshare_sina / efinance 三个源全天熔断（跳过 145 次），只剩 tickflow +
    # tushare；29 项检查里此前没有一项会注意到这件事。三项判据：
    #   ① 成功取价 0 次 → 完全断供（收盘必然顺延，marks 断档）；
    #   ② 成功来源只有 1 个 → 单点依赖，再挂一个就断供；
    #   ③ 熔断跳过 > 成功次数×3 → 多数源不可用，只是被剩下的一两个扛住。
    try:
        _today = datetime.now().strftime("%Y-%m-%d")
        _ok_n = 0
        _cb_n = 0
        _srcs: dict[str, int] = {}
        _lines = TASK_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        for _ln in _lines:
            if _today not in _ln:
                continue
            _m = re.search(r"成功获取 \(来源: ([a-z_]+)\)", _ln)
            if _m:
                _ok_n += 1
                _srcs[_m.group(1)] = _srcs.get(_m.group(1), 0) + 1
                continue
            if "处于熔断状态，跳过" in _ln:
                _cb_n += 1
        _src_desc = ", ".join(f"{k}:{v}" for k, v in sorted(_srcs.items(), key=lambda x: -x[1]))
        if _ok_n == 0 and _cb_n == 0:
            check("数据源健康", "PASS", "今日无取价记录（可能休市或未开轮）")
        elif _ok_n == 0:
            check("数据源健康", "WARN",
                  f"今日取价 0 次、熔断跳过 {_cb_n} 次：所有行情源均不可用，收盘会整轮顺延")
        elif len(_srcs) <= 1:
            check("数据源健康", "WARN",
                  f"今日取价全部来自单一源（{_src_desc}），熔断跳过 {_cb_n} 次：再挂一个即断供")
        elif _cb_n > _ok_n * 3:
            check("数据源健康", "WARN",
                  f"熔断跳过 {_cb_n} 次远超成功 {_ok_n} 次，实际只有 {_src_desc} 在支撑")
        else:
            check("数据源健康", "PASS",
                  f"取价 {_ok_n} 次来自 {len(_srcs)} 个源（{_src_desc}），熔断跳过 {_cb_n} 次")
    except Exception as _exc:  # noqa: BLE001
        check("数据源健康", "WARN", f"判定失败: {_exc!r:.80}")

    # 2. 执行日志: 配对 start/exit；最后一轮无 exit 显式 WARN
    # （旧实现取最后一条事件, 遇 start 会 IndexError, 或拿更早的 exit 误判）。
    recent = {"intraday": {"start": None, "exit": None},
              "close": {"start": None, "exit": None}}
    try:
        # 收盘轮的多行持仓/预注册摘要可达数百行；只取末尾 500 行会把最近的
        # intraday start/exit 挤出窗口，误报“执行日志缺失”（2026-10-31 实测）。
        lines = TASK_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        for ln in lines:
            m = re.match(r"(\S+) (\w+) (start|exit=(-?\d+))", ln)
            if not m:
                continue
            mode, stamp, kind = m.group(2), m.group(1), m.group(3)
            slot = recent.setdefault(mode, {"start": None, "exit": None})
            if kind == "start":
                slot["start"] = stamp
            else:
                slot["exit"] = (stamp, int(kind.split("=", 1)[1]))
    except FileNotFoundError:
        pass
    entry = recent["intraday"]
    if entry["exit"] is None:
        if entry["start"]:
            check("执行日志", "WARN",
                  f"最后一轮 {entry['start']} 无 exit 记录（任务被终止或仍在运行）")
        else:
            check("执行日志", "WARN", f"{TASK_LOG.name} 缺失/无记录")
    else:
        stamp, code = entry["exit"]
        if entry["start"] and entry["start"] > stamp:
            check("执行日志", "WARN",
                  f"最后一轮 {entry['start']} 无 exit 记录; 上一条 {stamp} exit={code}")
        elif code != 0:
            check("执行日志", "FAIL", f"intraday 最近 {stamp} exit={code} 非零退出")
        else:
            check("执行日志", "PASS", f"intraday 最近 {stamp} exit={code}")

    # 3c. 轮次完整性（盘中与收盘两条链；按轮次时间窗配对，超各自执行上限才报警）
    try:
        _tl = TASK_LOG.read_text(encoding='utf-8', errors='replace').splitlines()
        _day = datetime.now().strftime('%Y-%m-%d')
        _now_hm = datetime.now().strftime('%H:%M:%S')
        _now_min = int(_now_hm[0:2]) * 60 + int(_now_hm[3:5])
        _limit_intra = 25  # 盘中链执行上限实测
        _limit_close = 120  # 收盘链执行上限实测：任务 XML ExecutionTimeLimit=120 分钟
        # 2026-11-26 加 open 链：原先只查 intraday/close，而当日卡死 10.5 小时的
        # 正是 open 轮（09:31 start 到 20:02 才被下一轮顶掉），审计因此全程 PASS。
        # DSA_Deck_Open 的 ExecutionTimeLimit=PT1H，留 10 分钟余量取 70。
        _limit_open = 70

        def _chain(_kind):
            _ss = []
            _ee = []
            for _ln in _tl:
                if not _ln.startswith(_day) or len(_ln) < 21 or _ln[10:11] != 'T':
                    continue
                _rest = _ln[20:]
                if _rest == _kind + ' start':
                    _ss.append(_ln[11:19])
                elif _rest.startswith(_kind + ' exit='):
                    _ee.append(_ln[11:19])
            return _ss, _ee

        def _pair(_ss, _ee, _limit):
            _orphan = []
            _pending = []
            for _i, _s in enumerate(_ss):
                _nxt = _ss[_i + 1] if _i + 1 < len(_ss) else '99:99:99'
                _hit = None
                for _e in _ee:
                    if _e >= _s and _e < _nxt:
                        _hit = _e
                        break
                if _hit is None:
                    _age = _now_min - (int(_s[0:2]) * 60 + int(_s[3:5]))
                    if _age >= _limit:
                        _orphan.append(_s)
                    else:
                        _pending.append(_s)
            return _orphan, _pending

        _iss, _iee = _chain('intraday')
        _css, _cee = _chain('close')
        _oss, _oee = _chain('open')
        _io, _ip = _pair(_iss, _iee, _limit_intra)
        _co, _cp = _pair(_css, _cee, _limit_close)
        _oo, _op = _pair(_oss, _oee, _limit_open)
        _bad = ([('盘中 ' + _x) for _x in _io]
                + [('收盘 ' + _x) for _x in _co]
                + [('开盘 ' + _x) for _x in _oo])
        _wait = ([('盘中 ' + _x) for _x in _ip]
                 + [('收盘 ' + _x) for _x in _cp]
                 + [('开盘 ' + _x) for _x in _op])
        _tail = ''
        if _wait:
            _tail = '；执行上限内未结束: ' + ', '.join(_wait)
        if _bad:
            check('轮次完整性', 'WARN',
                  '今日 盘中 %d 轮 / 收盘 %d 轮 / 开盘 %d 轮；其中 %d 轮无 exit 记录（疑似超时被强杀）: %s%s' % (len(_iss), len(_css), len(_oss), len(_bad), ', '.join(_bad), _tail))
        else:
            check('轮次完整性', 'PASS',
                  '今日 盘中 %d 轮 / 收盘 %d 轮 / 开盘 %d 轮均配对或在上限内%s' % (len(_iss), len(_css), len(_oss), _tail))
    except Exception as exc:
        check('轮次完整性', 'WARN', '读取失败: ' + repr(exc)[:80])

    # 3d. 盘中覆盖（声明栅格 vs 今日实际启动；非交易日不要求盘中唤醒，直接跳过以免周末误报）
    try:
        _today3d = datetime.now().date()
        if not _is_exchange_trading_day(_today3d):
            check('盘中覆盖', 'PASS', '非交易日（%s 休市），跳过盘中栅格覆盖核验' % _today3d.isoformat())
        else:
            import re as _re3d
            _now_min3d = datetime.now().hour * 60 + datetime.now().minute
            _day3d = _today3d.strftime('%Y-%m-%d')
            _start3d = -1
            _iv3d = 0
            _du3d = 0
            _src3d = 'none'
            _xr3 = subprocess.run(['schtasks', '/Query', '/TN', 'DSA_Deck_Intraday', '/XML'],
                                  capture_output=True, timeout=20)
            _xt3 = None
            for _enc3 in ('utf-16', 'utf-8', 'gbk', 'latin-1'):
                try:
                    _cand3 = _xr3.stdout.decode(_enc3)
                except Exception:
                    continue
                if '<Task' in _cand3:
                    _xt3 = _cand3
                    break
            if _xt3:
                _mc3 = _re3d.search(r'<CalendarTrigger>(.*?)</CalendarTrigger>', _xt3, _re3d.S)
                if _mc3:
                    _seg3 = _mc3.group(1)
                    _sb3 = _re3d.search(r'<StartBoundary>(.*?)</StartBoundary>', _seg3)
                    _rp3 = _re3d.search(r'<Repetition>(.*?)</Repetition>', _seg3, _re3d.S)
                    if _sb3 and _rp3:
                        _rseg3 = _rp3.group(1)
                        _iv3 = _re3d.search(r'<Interval>PT([0-9]+)M</Interval>', _rseg3)
                        _du3 = _re3d.search(r'<Duration>PT([0-9]+)H</Duration>', _rseg3)
                        _hm3 = _re3d.search(r'T([0-9]{2}):([0-9]{2})', _sb3.group(1))
                        if _iv3 and _du3 and _hm3:
                            _iv3d = int(_iv3.group(1))
                            _du3d = int(_du3.group(1)) * 60
                            _start3d = int(_hm3.group(1)) * 60 + int(_hm3.group(2))
                            _src3d = 'task_definition'
            if _start3d < 0:
                _start3d = 9 * 60 + 20
                _iv3d = 20
                _du3d = 360
                _src3d = 'fallback'
            _slot3d = []
            _t3 = _start3d
            _end3d = min(_now_min3d, _start3d + _du3d)
            while _t3 <= _end3d:
                _slot3d.append(_t3)
                _t3 += _iv3d
            _act3d = []
            for _ln3 in TASK_LOG.read_text(encoding='utf-8', errors='replace').splitlines():
                if not _ln3.startswith(_day3d) or len(_ln3) < 21 or _ln3[10:11] != 'T':
                    continue
                if _ln3[20:] == 'intraday start':
                    _act3d.append(int(_ln3[11:13]) * 60 + int(_ln3[14:16]) + int(_ln3[17:19]) / 60.0)
            _tol3d = _iv3d / 2.0
            _miss3d = []
            _hit3d = 0
            for _s3 in _slot3d:
                _best3 = None
                for _a3 in _act3d:
                    _d3 = abs(_a3 - _s3)
                    if _best3 is None or _d3 < _best3:
                        _best3 = _d3
                if _best3 is not None and _best3 <= _tol3d:
                    _hit3d += 1
                else:
                    _miss3d.append(_s3)
            _off3d = 'n/a'
            if _act3d:
                _off3d = '%+d' % int(round(min(_act3d) - _start3d))
            _total3d = _du3d // _iv3d + 1
            _head3d = '声明 %d 格 / 已到点 %d 格 / 覆盖 %d 格 / 首启偏移 %s 分 / 栅格来源 %s' % (_total3d, len(_slot3d), _hit3d, _off3d, _src3d)
            _miss3d_txt = ', '.join(['%02d:%02d' % (_m3 // 60, _m3 % 60) for _m3 in _miss3d])
            if not _slot3d:
                check('盘中覆盖', 'PASS', '尚未到声明窗口起点；' + _head3d)
            elif _miss3d:
                check('盘中覆盖', 'WARN', '未覆盖 %d 格: %s；%s' % (len(_miss3d), _miss3d_txt, _head3d))
            else:
                check('盘中覆盖', 'PASS', _head3d)
    except Exception as exc:
        check('盘中覆盖', 'WARN', '读取失败: ' + repr(exc)[:80])

    # 3e. 交易日历覆盖（越界后缺口告警会把法定假日当交易日；仅提醒，不改判定口径）
    try:
        _cal_last, _cal_reason = _calendar_last_session()
        _cal_today = datetime.now().date()
        if _cal_last is None:
            check("日历覆盖", "WARN", "无法读取交易所日历覆盖末端（%s）" % _cal_reason)
        else:
            _cal_gap = _calendar_coverage_gap(_cal_today, _cal_last)
            _cal_head = "覆盖末端 %s / 今日 %s / %s %d 天" % (
                _cal_last.isoformat(), _cal_today.isoformat(),
                "剩余" if _cal_gap >= 0 else "已越界", abs(_cal_gap))
            # 2026-11-27 修：原先只有 gap<0（已过期）才 WARN，剩余期一律 PASS。
            # 实测 today=2026-11-29 / last=2026-12-31 时 gap=32 天却报 PASS——
            # 等它变成 WARN 时缺陷已经生效了，审计也就失去了预警作用。
            # 现在按剩余天数分档：越界=WARN，临期=WARN，其余 PASS。
            if _cal_gap < 0:
                check("日历覆盖", "WARN", "交易日历已过期，缺口告警会把法定假日当交易日；" + _cal_head)
            elif _cal_gap <= _CALENDAR_EXPIRY_WARN_DAYS:
                check(
                    "日历覆盖", "WARN",
                    "交易日历即将过期（剩余 %d 天，阈值 %d 天），到期后缺口告警会把法定假日当交易日；%s"
                    % (_cal_gap, _CALENDAR_EXPIRY_WARN_DAYS, _cal_head),
                )
            else:
                check("日历覆盖", "PASS", _cal_head)
    except Exception as exc:
        check("日历覆盖", "WARN", "读取失败: " + repr(exc)[:80])

    # 3. 计划任务
    try:
        r = subprocess.run(["schtasks", "/Query", "/TN", "DSA_Deck_Intraday", "/FO", "LIST"],
                           capture_output=True, timeout=15)
        q = r.stdout.decode("gbk", errors="replace")
        # 状态语义表（与文档 2.7 一致）：就绪、运行中、队列中均属健康；已禁用才是停用。
        healthy_tokens = ("Ready", "Running", "Queued", "就绪", "正在运行", "已排队", "已启用")
        disabled_tokens = ("Disabled", "已禁用")
        is_disabled = any(t in q for t in disabled_tokens)
        is_healthy = any(t in q for t in healthy_tokens)
        status_line = ""
        for _ln in q.splitlines():
            if _ln.strip().startswith(("Status", "状态")):
                status_line = _ln.strip()
                break
        if is_healthy and not is_disabled:
            check("计划任务", "PASS", f"DSA_Deck_Intraday 状态: {status_line or '已取到健康字样'}")
        else:
            check("计划任务", "FAIL", f"未启用/未找到: {status_line or q.strip()[:80]}")
    except Exception as exc:
        check("计划任务", "WARN", f"查询失败: {exc!r:.80}")

    # 3b. 唤醒收盘任务 DSA_Deck_Close: enabled + WakeToRun + sync launcher + 15:00:30
    try:
        r = subprocess.run(["schtasks", "/Query", "/TN", "DSA_Deck_Close", "/XML"],
                           capture_output=True, timeout=15)
        raw = r.stdout
        if isinstance(raw, bytes):
            if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
                xml = raw.decode("utf-16")
            else:
                xml = raw.decode("utf-8", errors="replace")
        else:
            xml = str(raw or "")
        status, detail = wake_task_status(xml)
        check("唤醒任务", status, detail)
    except Exception as exc:
        check("唤醒任务", "WARN", f"查询失败: {exc!r:.60}")

    # 3c. 任务结果: Task Scheduler 的 LastTaskResult（0x800710E0 等非零结果）
    def _last_result(name: str):
        try:
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"(Get-ScheduledTaskInfo -TaskName '{name}').LastTaskResult"],
                capture_output=True, text=True, timeout=15)
            return int((r.stdout or "").strip())
        except Exception:
            return None

    _retired = set(((led.get("_control") or {}).get("retired_slots") or ())) if isinstance(led, dict) else set()
    _audit_tasks = [
        "DSA_Deck_Intraday", "DSA_Deck_Close", "DSA_Deck_Open",
        "DSA_Ledger_Backup", "DSA_PIT_Daily", "DSA_PIT_Close",
        "DSA_PIT_WeeklyFull", "DSA_Offsite_Copy", "DSA_V6_CrossAsset_1430",
    ]
    if "H_MWU_CB融合" not in _retired:
        _audit_tasks.append("DSA_Deck_Precompute")
    task_results = {n: _last_result(n) for n in _audit_tasks}
    # 0x800710E0 = Task Scheduler 拒绝重复实例（IgnoreNew）。以执行日志为准：
    # 最近一轮 intraday exit=0 时不应把调度器拒绝算成 runner 失败。
    intraday_exit = (recent.get("intraday") or {}).get("exit")
    if (task_results.get("DSA_Deck_Intraday") == 2147946720
            and isinstance(intraday_exit, tuple) and intraday_exit[1] == 0):
        task_results["DSA_Deck_Intraday"] = 0
    # 267014 = SCHED_S_TASK_TERMINATED。2026-11-22 实测：17:20 那轮启动后
    # 脚本连首行 start 都没写就被终止（日志末条是 16:20 exit=0），属
    # MultipleInstances=IgnoreNew 下的轮次重叠被杀，不是 runner 失败。
    # 与 2147946720 同理：以执行日志为准，最近一轮 exit=0 时不判 WARN。
    if (task_results.get("DSA_Deck_Intraday") == 267014
            and isinstance(intraday_exit, tuple) and intraday_exit[1] == 0):
        task_results["DSA_Deck_Intraday"] = 0
    missing_results = [n for n, v in task_results.items() if v is None]
    # 码语义表（与文档 2.7 一致）：状态码与设计性退出不计入失败，只有未登记码才提醒。
    STATE_CODES = {
        267009: "运行中",
        267011: "尚未运行",
        267014: "上次运行被终止",
        2147946720: "任务层拒绝启动",
        3221225786: "已停用任务的历史终止码",
    }
    # 需关注的状态码：运行中意味着本轮结果尚未定稿，被终止意味着上一轮被强杀，
    # 两者都不该判通过；其余登记码（尚未运行、已停用任务的历史终止码）仍按状态说明处理。
    ATTENTION_CODES = {
        267009: "运行中，本轮结果尚未定稿",
        267014: "上次运行被终止（疑似被强杀）",
        2147946720: "任务层拒绝启动",
    }
    # 2026-11-27 修：退出码 1 原本对所有任务无条件归为「设计性退出」，于是
    # 「PIT 部分活跃券失败」（设计）和「脚本压根没跑起来」（故障）无法区分。
    # 实测事故：refresh_pit.ps1 里混入中文注释后 PowerShell 5.1 解析失败，
    # 脚本立即 exit=1、连 start 行都不写，而审计只看到 LastTaskResult=1 →
    # 判「设计性退出」→ 全程 PASS，PIT 数据静默停在 2026-11-26。
    # 判据改为看 pit_refresh.log：真跑过就必有 start/exit 行；只有 start 没有
    # exit 说明被中断；连 start 都没有说明脚本根本没启动，属真实故障。
    _pit_log = PROJECT_DIR / "logs" / "pit_refresh.log"
    _pit_recent: dict = {"start": None, "exit": None, "active_failed": 0, "pruned_tail": False}
    try:
        # 完整扫描 pit_refresh.log（refresh_pit.ps1 已在 5MB 处轮转；单轮 coverage.json
        # 输出约 3800+ 行，旧 [-4000:] 截断会漏掉本轮 start 与 pit_tail_update 汇总行）
        for _ln in _pit_log.read_text(encoding="utf-8", errors="replace").splitlines():
            _m = re.match(r"(\S+) pit-refresh (start|exit=(-?\d+))", _ln)
            if _m:
                if _m.group(2) == "start":
                    _pit_recent = {
                        "start": _m.group(1),
                        "exit": None,
                        "active_failed": 0,
                        "pruned_tail": False,
                    }
                else:
                    _pit_recent["exit"] = (_m.group(1), int(_m.group(3)))
                continue
            if _pit_recent["start"] is not None:
                _mf = re.search(r"pit_tail_update\s*\|\s*完成:.*失败\s+\d+（活跃\s+(\d+)", _ln)
                if _mf:
                    _pit_recent["active_failed"] = int(_mf.group(1))
                elif "部分日截面裁剪" in _ln:
                    _pit_recent["pruned_tail"] = True
    except FileNotFoundError:
        pass
    # 设计性退出仅限「确实运行过且未发生大面积活跃券断供/当日截面裁剪」的轮次。
    _ran_pit = _pit_recent["start"] is not None
    _pit_exit = _pit_recent["exit"]
    _pit_degraded = bool(_pit_recent["pruned_tail"] or int(_pit_recent["active_failed"]) > 15)
    _pit_note = ""
    DESIGN_CODES = {1: "设计性退出"} if (_ran_pit and not _pit_degraded) else {}
    if task_results.get("DSA_PIT_Close") == 1:
        if _pit_exit and _pit_exit[1] == 0 and not _pit_degraded:
            # 日志里最后一轮 PIT 是 exit=0 且未裁剪截面，说明数据已补齐；LastTaskResult=1 是更早残留。
            task_results["DSA_PIT_Close"] = 0
            _pit_note = f"（日志末轮 {_pit_exit[0]} exit=0）"
        elif not _ran_pit:
            # 日志里连 start 行都没有：脚本压根没启动，属真实故障，落入 bad_results 报 WARN。
            _pit_note = "（pit_refresh.log 无 start 记录，脚本未启动）"
        elif _pit_degraded:
            # 活跃券大面积失败（>15 只）或触发尾部截面裁剪：保留 DSA_PIT_Close=1 报 WARN，禁止静默掩盖。
            _reasons = []
            if int(_pit_recent["active_failed"]) > 15:
                _reasons.append(f"活跃券失败 {_pit_recent['active_failed']} 只")
            if _pit_recent["pruned_tail"]:
                _reasons.append("当日截面被裁剪")
            _exit_tag = f"{_pit_exit[0]} exit={_pit_exit[1]}，" if _pit_exit else ""
            _pit_note = f"（日志末轮 {_exit_tag}{'、'.join(_reasons)}）"
        else:
            # 零星停牌/退市活跃券（<=15 只）失败且当日截面完整：设计性退出，不判 WARN。
            task_results["DSA_PIT_Close"] = 0
            _pit_note = f"（日志末轮 {_pit_exit[0]} exit={_pit_exit[1]}）" if _pit_exit else ""
    state_notes = []
    attention_notes = []
    design_notes = []
    bad_results = []
    for _name, _val in task_results.items():
        if _val is None or _val == 0:
            continue
        if _val in ATTENTION_CODES:
            attention_notes.append(f"{_name}={_val}({ATTENTION_CODES[_val]})")
        elif _val in STATE_CODES:
            state_notes.append(f"{_name}={_val}({STATE_CODES[_val]})")
        elif _val in DESIGN_CODES:
            design_notes.append(f"{_name}={_val}({DESIGN_CODES[_val]})")
        else:
            bad_results.append(f"{_name}={_val}")
    bench = []
    if state_notes:
        bench.append("状态码: " + ", ".join(state_notes))
    if design_notes:
        bench.append("设计性退出: " + ", ".join(design_notes))
    tail = ("；" + "；".join(bench)) if bench else ""
    if missing_results:
        check("任务结果", "WARN", f"无法读取: {missing_results}{tail}")
    elif bad_results:
        check("任务结果", "WARN", f"未登记码: {', '.join(bad_results)}{_pit_note}{tail}")
    elif attention_notes:
        check("任务结果", "WARN", f"需关注状态码: {', '.join(attention_notes)}{tail}")
    else:
        check("任务结果", "PASS", f"无未登记码{tail}")

    # 计划新鲜度（E 槽让位现金可见化；与文档 2.30 同一判定：调仓日距 PIT 末端超过一个季度即过期）
    try:
        _plan_path = (PROJECT_DIR.parent / "quant_research" / "output" / "paper_tracking" / "current_plan.json")
        _plan_obj = json.loads(_plan_path.read_text(encoding="utf-8"))
        _reb = str(_plan_obj.get("latest_rebalance") or "")
        _pit = str(_plan_obj.get("pit_end") or "")
        _tg = _plan_obj.get("targets") or {}
        _why = _plan_obj.get("no_action_reason")
        _qi = int(_pit[0:4]) * 4 + (int(_pit[5:7]) - 1) // 3
        _qj = int(_reb[0:4]) * 4 + (int(_reb[5:7]) - 1) // 3
        _gap = _qi - _qj
        _head = "调仓日 %s / PIT 末端 %s / 季度差 %d / 目标 %d 只" % (_reb, _pit, _gap, len(_tg))
        if _gap > 1 and len(_tg) > 0:
            _tail = ("；原因: " + str(_why)) if _why else "；原因为空"
            check("计划新鲜度", "WARN", "计划过期但下发件仍带 %d 只目标（矛盾态）；" % len(_tg) + _head + _tail)
        elif _gap > 1:
            _tail = ("；原因: " + str(_why)) if _why else "；原因为空"
            check("计划新鲜度", "WARN", "计划过期 → 让位现金；" + _head + _tail)
        elif len(_tg) == 0 and not _why:
            check("计划新鲜度", "WARN", "目标为空且原因为空（原因未写）；" + _head)
        else:
            check("计划新鲜度", "PASS", _head)
    except Exception as exc:
        check("计划新鲜度", "WARN", "读取失败: " + repr(exc)[:90])

    # 3e. PIT 新鲜度（E/H 输入；管线有硬门，审计侧留痕并暴露截面不足）
    try:
        import pandas as pd

        pit = pd.read_parquet(PIT_PATH, columns=["as_of", "symbol"])
        as_of = pd.to_datetime(pit["as_of"], errors="coerce").dt.normalize()
        pit_end = as_of.max().date()
        expected = _last_completed_session(now)
        end_symbols = int(pit.loc[as_of.eq(as_of.max()), "symbol"].nunique())
        check("PIT 新鲜度", "PASS" if pit_end >= expected and end_symbols >= 200 else "WARN",
              f"end={pit_end} expected>={expected} 截面{end_symbols}只")
    except Exception as exc:  # noqa: BLE001
        check("PIT 新鲜度", "WARN", f"读取失败: {exc!r:.80}")

    # 3d. 备份与收盘台账快照（数据耐久性）
    today = datetime.now().date()
    backup_dirs = []
    try:
        for p in BACKUP_ROOT.iterdir():
            try:
                backup_dirs.append((date.fromisoformat(p.name), p))
            except ValueError:
                continue
    except OSError:
        pass
    if not backup_dirs:
        check("备份", "WARN", f"无日期备份目录: {BACKUP_ROOT}")
    else:
        latest, _ = max(backup_dirs, key=lambda x: x[0])
        age = (today - latest).days
        # 2026-11-26 修：备份每天只跑一次，当天备份已完成、下一轮未到点时 age 必然为 1，
        # 原判据 age<=0 才 PASS 会让它长期 WARN，并因「备份」在 core 列表里把结论
        # 永久压成「样本不足」。age==1 且未到当日备份时点属正常，判 PASS。
        _bak_due = datetime.now().hour * 100 + datetime.now().minute >= 830
        if age <= 0:
            check("备份", "PASS", f"今日备份 {latest}")
        elif age == 1 and not _bak_due:
            check("备份", "PASS", f"最新备份 {latest}（1 天前）；今日备份时点 08:30 未到")
        elif not trading_today and age <= 3:
            check("备份", "PASS", f"最新备份 {latest}（{age} 天前）；非交易日，容忍至 3 天")
        elif age <= 2:
            check("备份", "WARN", f"最新备份 {latest}（{age} 天前）")
        else:
            check("备份", "FAIL", f"最新备份 {latest}（{age} 天前），超过 2 天")

    def _latest_dated(root: Path):
        found = []
        try:
            for p in root.iterdir():
                try:
                    found.append((date.fromisoformat(p.name), p))
                except ValueError:
                    continue
        except OSError:
            pass
        return max(found, key=lambda x: x[0]) if found else None

    close_latest = _latest_dated(CLOSE_BACKUP_ROOT)
    if close_latest is None:
        check("收盘备份", "WARN", f"无收盘备份目录: {CLOSE_BACKUP_ROOT}")
    else:
        close_day, close_dir = close_latest
        close_age = (today - close_day).days
        # 同上：收盘备份在收盘后跑，凌晨审计时 age=1 属正常。
        _cbak_due = datetime.now().hour * 100 + datetime.now().minute >= 1530
        if close_age <= 0:
            check("收盘备份", "PASS", f"今日收盘备份 {close_day}")
        elif close_age == 1 and not _cbak_due:
            check("收盘备份", "PASS", f"最新收盘备份 {close_day}（1 天前）；今日时点 15:30 未到")
        elif not trading_today and close_age <= 3:
            check("收盘备份", "PASS", f"最新收盘备份 {close_day}（{close_age} 天前）；非交易日，容忍至 3 天")
        elif close_age <= 2:
            check("收盘备份", "WARN", f"最新收盘备份 {close_day}（{close_age} 天前）")
        else:
            check("收盘备份", "FAIL", f"最新收盘备份 {close_day}（{close_age} 天前）")

    # 量化快照备份（非阻断观测项：校验 data/backups_close/quant/<date>/QUANT_MANIFEST.txt）
    quant_backup_root = CLOSE_BACKUP_ROOT / "quant"
    quant_latest = _latest_dated(quant_backup_root)
    if quant_latest is None:
        check("量化快照备份", "WARN", f"无量化快照备份目录: {quant_backup_root}")
    else:
        q_day, q_dir = quant_latest
        q_manifest = q_dir / "QUANT_MANIFEST.txt"
        q_age = (today - q_day).days
        _qbak_due = datetime.now().hour * 100 + datetime.now().minute >= 1730
        if not q_manifest.is_file():
            check("量化快照备份", "WARN", f"{q_day} 缺少 QUANT_MANIFEST.txt")
        elif q_age <= 0:
            check("量化快照备份", "PASS", f"今日量化快照备份 {q_day}（含 SHA-256 清单）")
        elif q_age == 1 and not _qbak_due:
            check("量化快照备份", "PASS", f"最新量化快照备份 {q_day}（1 天前）；今日时点 17:30 未到")
        elif not trading_today and q_age <= 3:
            check("量化快照备份", "PASS", f"最新量化快照备份 {q_day}（{q_age} 天前）；非交易日，容忍至 3 天")
        else:
            check("量化快照备份", "WARN", f"最新量化快照备份 {q_day}（{q_age} 天前）")

    snapshot = LEDGER.parent / "postclose" / f"compare_strategies.{today:%Y%m%d}.json"
    try:
        snap_bytes = snapshot.read_bytes()
        json.loads(snap_bytes.decode("utf-8"))
        snap_at = datetime.fromtimestamp(snapshot.stat().st_mtime)
        live_sha = hashlib.sha256(LEDGER.read_bytes()).hexdigest()
        snap_sha = hashlib.sha256(snap_bytes).hexdigest()
        if live_sha != snap_sha:
            check("收盘快照", "WARN",
                  f"{snapshot.name} 与 live 台账不一致（{snap_at:%H:%M}），等待 17:30/20:00 刷新")
        elif snap_at.hour * 100 + snap_at.minute >= 1500:
            check("收盘快照", "PASS", f"{snapshot.name} @ {snap_at:%H:%M}")
        else:
            check("收盘快照", "WARN",
                  f"{snapshot.name} 生成于 {snap_at:%H:%M}，早于 15:00（盘前/盘中快照）")
    except FileNotFoundError:
        if not trading_today:
            check("收盘快照", "PASS",
                  f"非交易日（{now:%Y-%m-%d} 休市），无 {snapshot.name} 属正常")
        else:
            # 17:30 前快照本就未生成，报 WARN 会让结论恒为「样本不足」；
            # 未到点判 PASS 并说明，到点仍缺才 WARN。
            _snap_due = datetime.now().hour * 100 + datetime.now().minute >= 1730
            if _snap_due:
                check("收盘快照", "WARN", f"今日无快照: {snapshot.name}（17:30 应已生成）")
            else:
                check("收盘快照", "PASS", f"今日快照待生成（17:30），当前 {datetime.now():%H:%M}")
    except Exception as exc:
        check("收盘快照", "FAIL", f"快照无法解析: {exc!r:.80}")

    # 4. 抽样净值
    samples = []
    for sym in ("510300.SH", "512890.SH", "SZ301578"):
        for name, s in led.get("strategies", {}).items():
            for h in s.get("holds", []):
                if h["symbol"] == sym:
                    samples.append((name, h))
    live = tencent_live(["sh510300", "sh512890", "sz301578"])
    drifts = []
    checked = 0
    for sym6, sym_full in (("510300", "510300.SH"), ("512890", "512890.SH"), ("301578", "SZ301578")):
        live_p = live.get(sym6)
        if not live_p:
            continue
        for name, s in led.get("strategies", {}).items():
            holds = s.get("holds", [])
            if not any(h["symbol"] == sym_full for h in holds):
                continue
            approx = s.get("cash", 0) + sum(
                x["qty"] * (live_p if x["symbol"] == sym_full else x.get("price", 0)) for x in holds)
            eq = s.get("equity", 0)
            drift = abs(approx - eq) / max(eq, 1) * 100
            checked += 1
            drifts.append(f"{name}:{drift:.1f}%")
            if drift > 3:
                check("抽样净值", "FAIL", f"{name} 偏差 {drift:.1f}% (现价{live_p})")
    if checked == 0:
        check("抽样净值", "WARN", "无可抽样持仓(行情缺失)")
    elif not any(r["check"] == "抽样净值" and r["status"] == "FAIL" for r in results):
        check("抽样净值", "PASS", "; ".join(drifts))
    # 4b. 多源交叉验证: baostock vs 腾讯 同一行情日收盘价（带硬超时防 baostock 卡死）
    stamp = exchange_stamp()
    try:
        today = datetime.now().date()
        bs_rows = _fetch_baostock_close_rows(
            "sh.510300",
            (today - timedelta(days=10)).isoformat(),
            today.isoformat(),
        )
        tt = tencent_live(["sh510300"]).get("510300")
        status, detail = source_consistency(bs_rows, tt, stamp, datetime.now())
        check("多源一致性", status, detail)
    except Exception as exc:
        check("多源一致性", "WARN", f"交叉验证不可用: {exc!r:.60}")

    # 5. 时间健康（跨日旧戳只标注，不把日期边界误报成时钟偏差）
    status, detail = time_health(stamp, datetime.now())
    check("时间健康", status, detail)
    # 2.72 提示项：下发件目标为空是设计分支（见 strategy-compare-deck.md 2.70），只提示、不判失败
    _plan_p = Path(__file__).resolve().parents[2].joinpath("quant_research", "output", "paper_tracking", "current_plan.json")
    if not _plan_p.exists():
        check("下发件目标", "WARN", "current_plan.json 缺失: %s" % _plan_p)
    else:
        try:
            _plan_obj = json.loads(_plan_p.read_text(encoding="utf-8"))
            _plan_tgt = _plan_obj.get("targets") or {}
            _plan_cnt = len(_plan_tgt)
            _plan_why = str(_plan_obj.get("no_action_reason") or "-")
            if _plan_cnt > 0:
                check("下发件目标", "PASS", "%d 个目标" % _plan_cnt)
            else:
                check("下发件目标", "WARN", "目标为空: %s" % _plan_why[:40])
        except Exception as exc:
            check("下发件目标", "WARN", "current_plan.json 解析失败: %r" % exc)

    # 2.74：日历降级可见性——只提示不判失败，判定口径未变
    if _CALENDAR_DEGRADED["hits"] > 0:
        check("交易日历降级", "WARN",
              "本地日历不可用 %d 次，按工作日放行: %s"
              % (_CALENDAR_DEGRADED["hits"], _CALENDAR_DEGRADED["reason"]))
    else:
        check("交易日历降级", "PASS", "本地日历可用")
    # 2.79：runner 交易日门可见性——静态确认会话判定仍接交易日判定，并报出今日判定
    _runner_p = PROJECT_DIR / "scripts" / "compare_deck_runner.py"
    _today = _is_exchange_trading_day(datetime.now().date())
    if not _runner_p.exists():
        check("runner 交易日门", "WARN", "compare_deck_runner.py 缺失；今日交易日=%s" % _today)
    else:
        _runner_txt = _runner_p.read_text(encoding="utf-8")
        if "if not is_exchange_trading_day(now.date()):" in _runner_txt:
            check("runner 交易日门", "PASS", "会话判定已接交易日判定；今日交易日=%s" % _today)
        else:
            check("runner 交易日门", "WARN", "会话判定未接交易日判定；今日交易日=%s" % _today)
    # 2.80：runner 日历兜底可见性——查任务日志尾部有无今日「交易日历获取失败」
    # 2.82：日志缺失或读失败改为告警——原先把「日志缺失」也报成通过，与它存在的理由相反
    _rfb_tag = datetime.now().strftime("%Y-%m-%d")
    _rfb_n = 4000
    _rfb_dated = False
    _rfb_hits = []
    _rfb_note = "日志缺失"
    _rfb_ok = False
    try:
        if TASK_LOG.exists():
            with TASK_LOG.open("r", encoding="utf-8", errors="replace") as _rfb_fh:
                _rfb_tail = _rfb_fh.readlines()[-_rfb_n:]
            _rfb_dated = any(_rfb_tag in _ln for _ln in _rfb_tail)
            _rfb_hits = [
                _ln.strip() for _ln in _rfb_tail
                # 2026-11-27 修：原先只匹配「交易日历获取失败」，漏掉了
                # runner 里更常见的一层降级「本地交易日历不可用, 回退 tushare」。
                # 那一层发生时日历已经不可用了，只是 tushare 兜住了，审计却报
                # PASS，用户看不到降级发生过。两条都要算。
                if ("交易日历获取失败" in _ln or "本地交易日历不可用" in _ln)
                and _rfb_tag in _ln
            ]
            _rfb_note = "尾部 %d 行，按日匹配=%s" % (len(_rfb_tail), _rfb_dated)
            _rfb_ok = True
    except OSError as _rfb_exc:
        _rfb_note = "日志读取失败: %r" % _rfb_exc
    if _rfb_hits:
        check("runner 日历兜底", "WARN", "今日日历兜底 %d 次: %s" % (len(_rfb_hits), _rfb_hits[-1][:70]))
    elif not _rfb_ok:
        check("runner 日历兜底", "WARN", "%s；今日兜底状态无法确认" % _rfb_note)
    else:
        check("runner 日历兜底", "PASS", "%s；今日未观察到兜底" % _rfb_note)
    # v6.0 六赛道前向纸面验证台账新鲜度与熔断门禁检查（非阻断观测项）
    _v6_p = PROJECT_DIR / "output" / "v6_paper_ledger.json"
    if _v6_p.exists():
        try:
            _v6_d = json.loads(_v6_p.read_text(encoding="utf-8"))
            _v6_marks = _v6_d.get("marks") or []
            _v6_last = _v6_marks[-1].get("date") if _v6_marks else "空"
            _v6_sleeves = len(_v6_d.get("sleeves") or {})
            check("v6 前向台账", "PASS", f"latest={_v6_last} 共 {len(_v6_marks)} 交易日 · {_v6_sleeves} 真实赛道")
            try:
                import sys as _sys
                if str(PROJECT_DIR) not in _sys.path:
                    _sys.path.insert(0, str(PROJECT_DIR))
                from src.services.v6_lab_service import load_v6_lab_snapshot
                _v6_gate = (load_v6_lab_snapshot(paper_ledger_path=_v6_p) or {}).get("forward_gate")
                if isinstance(_v6_gate, dict):
                    _g_st = "WARN" if _v6_gate.get("status") == "KILL_ALERT" else "PASS"
                    check("v6 前向门禁", _g_st, f"{_v6_gate.get('status')} | {_v6_gate.get('summary')}")
            except Exception as _gate_exc:  # noqa: BLE001
                check("v6 前向门禁", "WARN", f"评估异常: {_gate_exc!r}")
        except Exception as _v6_exc:  # noqa: BLE001
            check("v6 前向台账", "WARN", f"解析失败: {_v6_exc!r}")
    _exp_p = PROJECT_DIR / "output" / "v6_experimental_ledger.json"
    if _exp_p.exists():
        try:
            _exp_d = json.loads(_exp_p.read_text(encoding="utf-8"))
            _exp_marks = _exp_d.get("marks") or []
            _exp_last = _exp_marks[-1].get("date") if _exp_marks else "空"
            _exp_sleeves = len(_exp_d.get("sleeves") or {})
            check(
                "v6 实验观察轨",
                "PASS",
                f"latest={_exp_last} 共 {len(_exp_marks)} 交易日 · {_exp_sleeves} 赛道（物理隔离）",
            )
        except Exception as _exp_exc:  # noqa: BLE001
            check("v6 实验观察轨", "WARN", f"解析失败: {_exp_exc!r}")
    _emit()
    n_fail = sum(1 for r in results if r["status"] == "FAIL")
    return 1 if n_fail else 0


def _emit() -> None:
    n_fail = sum(1 for r in results if r["status"] == "FAIL")
    print("=== 对比盘审计报告 ===")
    for r in results:
        mark = {"PASS": "✓", "WARN": "⚠", "FAIL": "✗"}[r["status"]]
        print(f"{mark} {r['check']}: {r['detail']}")
    # 三态结论: 有 FAIL → 异常; 核心证据任一非 PASS → 样本不足;
    # 其余 WARN 属提醒项不阻断判定。注册表/主动槽/任务结果/唤醒任务都是首次全建仓
    # 的必要证据，不能让"只成交 C/D"或任务非零结果被"正常"掩盖。
    core = ("marks 最新", "marks 连续性", "执行日志", "抽样净值", "注册表",
            "主动槽覆盖", "任务结果", "唤醒任务", "备份", "收盘备份", "收盘快照")
    if n_fail:
        verdict = f"【异常】{n_fail} 项 FAIL"
    elif any(r["status"] != "PASS" and r["check"] in core for r in results):
        verdict = "样本不足, 无法判定"
    else:
        verdict = "正常"
    print(f"结论: {verdict}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.json:
        results.clear()

        def _emit():  # noqa: F811  --json 模式: 以 JSON 数组替代文本报告
            print(json.dumps(results, ensure_ascii=False, indent=2))
    # 退出码传播: FAIL 存在 → 1 (供计划任务/CI 感知), 台账不可读 → 2。
    raise SystemExit(main())
