# -*- coding: utf-8 -*-
"""v6.0 跨资产集中动量 ETF 每日 14:30 自动编排入口（DSA 侧）

职责：
1. 交易日守卫：非 A 股交易日直接跳过退出（0 噪音、0 无效请求）；
2. 读取 stock_analysis.db 当前活跃账户真实资金与持仓，导出 v6_live_portfolio.json；
3. 子进程调用 quant_research/scripts/build_cross_asset_snapshot.py 刷新快照（支持 --skip-fetch）；
4. 子进程调用 quant_research/scripts/run_cross_asset_v6.py --signal-only --portfolio-json ... 计算带缓冲带/冷却期的今日信号；
5. 调用 render_v6_action_card.py 渲染行动卡，默认仅在有实际操作（BUY_NEW/SWITCH/EXIT_TO_DEFENSIVE）时推飞书。

双项目边界：不跨项目 import quant_research，严格通过子进程与文件契约通信。
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import os
import subprocess
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Sequence

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _PROJECT_ROOT.parent
_QUANT_SCRIPTS = _REPO_ROOT / "quant_research" / "scripts"
_LIVE_PORTFOLIO_JSON = _PROJECT_ROOT / "output" / "v6_live_portfolio.json"
_SIGNAL_JSON = _REPO_ROOT / "quant_research" / "output" / "cross_asset_v6_latest_signal.json"

V6_CORE_ETF_SYMBOLS = (
    "510300.SH", "510500.SH", "159915.SZ", "512480.SH",
    "512890.SH", "518880.SH", "513100.SH", "513180.SH", "159985.SZ",
)
# 当主跨境 ETF 高溢价被拦截时的替补池 + R1/R4 多风险档位对照标的（同一次 qt.gtimg.cn 批量拉取，零额外延迟）
V6_QDII_SUBSTITUTE_SYMBOLS = ("159941.SZ", "513500.SH", "513520.SH")
V6_RISK_SPECTRUM_EXTRA_SYMBOLS = ("511220.SH", "588000.SH", "512880.SH")
V6_LIVE_QUOTE_SYMBOLS = V6_CORE_ETF_SYMBOLS + V6_QDII_SUBSTITUTE_SYMBOLS + V6_RISK_SPECTRUM_EXTRA_SYMBOLS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("v6_daily_1430")


def _to_tencent_code(sym: str) -> str:
    code, _, exch = sym.upper().partition(".")
    prefix = "sh" if exch == "SH" else "sz"
    return f"{prefix}{code}"


_CN_NO_PROXY_HOSTS = ("api.waditu.com", ".waditu.com", "qt.gtimg.cn")


def _ensure_cn_api_no_proxy() -> None:
    """为国内直连行情/Tushare 域名补充 NO_PROXY，防止本地代理停服阻断自身及子进程。"""
    raw = ",".join(filter(None, (os.environ.get("NO_PROXY", ""), os.environ.get("no_proxy", ""))))
    cur: list[str] = []
    seen: set[str] = set()
    for part in [*raw.split(","), *_CN_NO_PROXY_HOSTS]:
        p = part.strip()
        if p and p.lower() not in seen:
            cur.append(p)
            seen.add(p.lower())
    merged = ",".join(cur)
    os.environ["NO_PROXY"] = merged
    if os.name != "nt":
        os.environ["no_proxy"] = merged


def _urlopen_with_direct_fallback(req: urllib.request.Request, timeout: float = 8.0) -> bytes:
    """优先走默认 urlopen；若系统配置了代理且连接失败，自动直连重试一次。"""
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except Exception:  # noqa: BLE001
        if not urllib.request.getproxies():
            raise
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as resp:
            return resp.read()


def fetch_live_etf_quotes_tencent(
    symbols: Sequence[str] = V6_CORE_ETF_SYMBOLS,
    timeout: float = 8.0,
) -> Dict[str, Dict[str, float]]:
    """通过腾讯实时行情接口一次抓取盘中现价、实时 IOPV 与实时溢价率（失败 fail-open 返回空字典）。"""
    if not symbols:
        return {}
    code_to_sym = {_to_tencent_code(s): s for s in symbols}
    url = "https://qt.gtimg.cn/q=" + ",".join(code_to_sym.keys())
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = _urlopen_with_direct_fallback(req, timeout=timeout).decode("gbk", errors="ignore")
    except Exception as exc:  # noqa: BLE001
        logger.warning("腾讯实时行情抓取失败（降级使用日线收盘价）: %r", exc)
        return {}

    out: Dict[str, Dict[str, float]] = {}
    for line in raw.strip().splitlines():
        if "~" not in line:
            continue
        parts = line.split("~")
        if len(parts) < 40:
            continue
        raw_code = parts[2].strip()
        matched_sym = next((s for s in symbols if s.startswith(raw_code + ".")), None)
        if not matched_sym:
            continue
        try:
            last_px = float(parts[3])
        except (TypeError, ValueError):
            continue
        if not math.isfinite(last_px) or last_px <= 0:
            continue
        entry: Dict[str, float] = {"price": last_px}
        iopv = None
        if len(parts) > 78 and parts[78]:
            try:
                cand = float(parts[78])
                if math.isfinite(cand) and cand > 0:
                    iopv = cand
            except (TypeError, ValueError):
                iopv = None
        if iopv is not None:
            entry["iopv"] = iopv
            entry["premium_pct"] = round((last_px / iopv - 1.0) * 100.0, 2)
        elif len(parts) > 77 and parts[77]:
            try:
                prem_f = float(parts[77])
                if math.isfinite(prem_f):
                    entry["premium_pct"] = round(prem_f, 2)
            except (TypeError, ValueError):
                pass
        out[matched_sym] = entry
    return out


def _normalize_cn_etf_symbol(sym: str) -> str:
    s = str(sym or "").strip().upper()
    if "." in s:
        return s
    if len(s) == 6 and s.isdigit():
        if s.startswith(("5", "6")):
            return f"{s}.SH"
        if s.startswith(("1", "0", "3")):
            return f"{s}.SZ"
    return s


_TRADE_CAL_CACHE = _PROJECT_ROOT / "output" / "sse_trade_cal_cache.json"


def _load_tushare_token_from_env() -> str:
    tok = os.environ.get("TUSHARE_TOKEN", "").strip()
    if tok:
        return tok
    env_p = _PROJECT_ROOT / ".env"
    if env_p.exists():
        for line in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("TUSHARE_TOKEN="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def _is_sse_trading_day_tushare(today: date, cache_path: Path | None = None) -> bool | None:
    """当 exchange-calendars 日历越界（如 2027 年初）时，按年缓存 Tushare SSE 交易日历判定法定节假日。"""
    resolved_cache = cache_path if cache_path is not None else _TRADE_CAL_CACHE
    yr = str(today.year)
    ymd = today.strftime("%Y%m%d")
    cache: Dict[str, Dict[str, int]] = {}
    if resolved_cache.exists():
        try:
            loaded = json.loads(resolved_cache.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cache = loaded
        except Exception:  # noqa: BLE001
            cache = {}

    if yr not in cache or ymd not in cache[yr]:
        tok = _load_tushare_token_from_env()
        if not tok:
            return None
        _ensure_cn_api_no_proxy()
        try:
            import tushare as ts

            pro = ts.pro_api(tok)
            df = pro.trade_cal(exchange="SSE", start_date=f"{yr}0101", end_date=f"{yr}1231")
            if df is None or df.empty:
                return None
            year_map = {str(r.cal_date): int(r.is_open) for r in df.itertuples(index=False)}
            cache[yr] = year_map
            resolved_cache.parent.mkdir(parents=True, exist_ok=True)
            tmp = resolved_cache.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, resolved_cache)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Tushare 年度交易日历拉取失败: %r", exc)
            return None

    val = (cache.get(yr) or {}).get(ymd)
    return bool(val) if val is not None else None


def _is_cn_trading_day(today: date) -> bool:
    """精确判定 A 股交易日：优先 exchange-calendars (is_market_open)，越界年份走 Tushare 年度缓存，均不可用才退化工作日。"""
    sys.path.insert(0, str(_PROJECT_ROOT))
    try:
        import exchange_calendars as xcals
        from src.core.trading_calendar import is_market_open  # noqa: E402

        cal = xcals.get_calendar("XSHG")
        if cal.first_session.date() <= today <= cal.last_session.date():
            return bool(is_market_open("cn", today))
        logger.info("日期 %s 超出本地 XSHG 日历范围（%s..%s），切换 Tushare 年度日历判定", today, cal.first_session.date(), cal.last_session.date())
    except Exception as exc:  # noqa: BLE001
        logger.warning("本地交易日历判定异常，尝试 Tushare 兜底: %r", exc)

    ts_res = _is_sse_trading_day_tushare(today)
    if ts_res is not None:
        return ts_res
    logger.warning("所有交易日历源均不可用，降级为工作日判定 (%s)", today)
    return today.weekday() < 5


def export_live_portfolio(
    out_path: Path,
    default_capital: float = 13000.0,
    include_live_quotes: bool = True,
    paper_ledger_path: Path | None = None,
) -> Dict[str, Any]:
    """导出账户可用资金、总权益、持仓与盘中实时行情/溢价率（支持实盘 DB 或纸面验证账本）。"""
    total_cash = default_capital
    total_equity = default_capital
    positions: Dict[str, Dict[str, Any]] = {}
    r4_positions: Dict[str, Dict[str, Any]] = {}
    r4_equity = default_capital
    account_name = "default"

    if paper_ledger_path is not None and paper_ledger_path.exists():
        pdata = json.loads(paper_ledger_path.read_text(encoding="utf-8"))
        sl = (pdata.get("sleeves") or {}).get("B1_跨资产ETF_VolAdj") or {}
        marks = pdata.get("marks") or []
        latest_nav = (marks[-1].get("nav") or {}).get("B1_跨资产ETF_VolAdj") if marks else None
        total_cash = float(sl.get("cash") or default_capital)
        total_equity = float(latest_nav or total_cash or default_capital)
        account_name = "v6_paper_B1"
        for sym, pos in (sl.get("positions") or {}).items():
            qty = int(pos.get("shares") or 0)
            if qty > 0:
                positions[sym] = {
                    "shares": qty,
                    "avg_cost": float(pos.get("avg_cost") or 0.0),
                    "hold_days": int(pos.get("hold_days") or 0),
                }
        r4_sl = (pdata.get("sleeves") or {}).get("R4_激进进攻ETF(对照)") or {}
        r4_nav = (marks[-1].get("nav") or {}).get("R4_激进进攻ETF(对照)") if marks else None
        r4_equity = float(r4_nav or r4_sl.get("cash") or default_capital)
        for sym, pos in (r4_sl.get("positions") or {}).items():
            qty = int(pos.get("shares") or 0)
            if qty > 0:
                r4_positions[sym] = {
                    "shares": qty,
                    "avg_cost": float(pos.get("avg_cost") or 0.0),
                    "hold_days": int(pos.get("hold_days") or 0),
                }
    elif paper_ledger_path is not None:
        account_name = "v6_paper_B1"
    else:
        os.chdir(_PROJECT_ROOT)
        sys.path.insert(0, str(_PROJECT_ROOT))
        from src.services.portfolio_service import PortfolioService  # noqa: E402

        svc = PortfolioService()
        accounts = svc.list_accounts(include_inactive=False)
        active = accounts[-1] if accounts else None
        if active is not None:
            acc_id = active["id"] if isinstance(active, dict) else active.id
            account_name = active.get("name", str(acc_id)) if isinstance(active, dict) else getattr(active, "name", str(acc_id))
            snap = svc.get_portfolio_snapshot(account_id=acc_id)
            total_cash = float(snap.get("total_cash") or 0.0)
            total_equity = float(snap.get("total_equity") or total_cash or default_capital)
            for pos in snap.get("positions") or []:
                qty = int(float(pos.get("quantity") or 0))
                if qty <= 0:
                    continue
                sym = _normalize_cn_etf_symbol(pos.get("symbol", ""))
                positions[sym] = {
                    "shares": qty,
                    "avg_cost": float(pos.get("avg_cost") or 0.0),
                    "hold_days": int(pos.get("hold_days") or 5),
                }

    live_quotes = fetch_live_etf_quotes_tencent(V6_LIVE_QUOTE_SYMBOLS) if include_live_quotes else {}
    live_prices = {s: q["price"] for s, q in live_quotes.items() if "price" in q}
    live_iopvs = {s: q["iopv"] for s, q in live_quotes.items() if "iopv" in q}
    live_premiums = {s: q["premium_pct"] for s, q in live_quotes.items() if "premium_pct" in q}

    payload = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "account_name": account_name,
        "total_cash": round(total_cash, 2),
        "total_equity": round(total_equity, 2),
        "capital": round(total_equity, 2),
        "positions": positions,
        "r4_equity": round(r4_equity, 2),
        "r4_positions": r4_positions,
        "live_prices": live_prices,
        "live_iopvs": live_iopvs,
        "live_premiums": live_premiums,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    high_prem = {s: p for s, p in live_premiums.items() if p > 5.0}
    logger.info(
        "已导出实盘账户快照: account=%s total_equity=%.2f cash=%.2f positions=%d live_quotes=%d high_premium=%s",
        account_name, total_equity, total_cash, len(positions), len(live_prices), high_prem or "无",
    )
    return payload


def _is_postclose_catchup(now: datetime | None = None) -> bool:
    """判断当前是否处于 15:00 收盘后的休眠补跑时段（禁止当日收盘前视成交，自动降级 --mark-only）。"""
    cur = now if now is not None else datetime.now()
    return (cur.hour * 100 + cur.minute) >= 1500


def _run_step(cmd: list[str], label: str) -> None:
    logger.info("执行 %s: %s", label, " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(_REPO_ROOT), check=False)
    if res.returncode != 0:
        raise RuntimeError(f"{label} failed with exit code {res.returncode}")


def main(argv: list[str] | None = None) -> int:
    _ensure_cn_api_no_proxy()
    for _stream in (sys.stdout, sys.stderr):
        _reconf = getattr(_stream, "reconfigure", None)
        if callable(_reconf):
            try:
                _reconf(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass
    ap = argparse.ArgumentParser(description="v6.0 跨资产 ETF 每日 14:30 自动信号与推送")
    ap.add_argument("--skip-fetch", action="store_true", help="跳过ETF复权日线刷新，复用现有 feeds_snapshot_v6.pkl")
    ap.add_argument("--skip-live-quotes", action="store_true", help="跳过腾讯盘中实时行情与 IOPV 溢价率抓取")
    ap.add_argument("--paper-ledger", action="store_true", help="前向纸面验证模式：同步更新 B1/C/双基准 4 赛道虚拟台账")
    ap.add_argument("--send", action="store_true", help="将行动卡推送到飞书")
    ap.add_argument("--always-send", action="store_true", help="即便今日无换仓动作也推送飞书（默认仅在有操作时推）")
    ap.add_argument("--force", action="store_true", help="忽略非交易日守卫强制运行")
    ap.add_argument("--allow-postclose-fill", action="store_true", help="显式允许 15:00 后补跑写入纸面成交（默认降级 --mark-only 防前视）")
    ap.add_argument("--capital", type=float, default=13000.0, help="无活跃账户时的兜底资金")
    args = ap.parse_args(argv)

    today = date.today()
    if not args.force and not _is_cn_trading_day(today):
        logger.info("非交易日 (%s)，v6 14:30 任务跳过。", today.isoformat())
        return 0

    paper_ledger_path = (_PROJECT_ROOT / "output" / "v6_paper_ledger.json") if args.paper_ledger else None
    export_live_portfolio(
        _LIVE_PORTFOLIO_JSON,
        default_capital=args.capital,
        include_live_quotes=not args.skip_live_quotes,
        paper_ledger_path=paper_ledger_path,
    )

    py_exe = sys.executable
    if not args.skip_fetch:
        _run_step([py_exe, str(_QUANT_SCRIPTS / "build_cross_asset_snapshot.py")], "refresh_etf_v6")

    _run_step(
        [
            py_exe,
            str(_QUANT_SCRIPTS / "run_cross_asset_v6.py"),
            "--signal-only",
            "--portfolio-json",
            str(_LIVE_PORTFOLIO_JSON),
        ],
        "compute_v6_signal",
    )

    if args.paper_ledger:
        # 仅在进入新自然月（或尚无月度信号文件）时调用轻量 --live 增量刷新 Satellite B（~3 秒，零重拉 8 年快照）
        c_holds: list[str] = []
        last_c_ym = ""
        if paper_ledger_path and paper_ledger_path.exists():
            pdata = json.loads(paper_ledger_path.read_text(encoding="utf-8"))
            c_sl = (pdata.get("sleeves") or {}).get("C_主板真高股息9M_Top2") or {}
            c_holds = list((c_sl.get("positions") or {}).keys())
            last_c_ym = str(c_sl.get("last_rebalance_ym") or "")
        cur_ym = today.strftime("%Y%m")
        sat_sig_path = _REPO_ROOT / "quant_research" / "output" / "satellite_b_v6_latest_signal.json"
        if (not sat_sig_path.exists()) or (last_c_ym != cur_ym):
            sat_cmd = [py_exe, str(_QUANT_SCRIPTS / "export_satellite_b_signal.py")]
            if not args.skip_fetch:
                sat_cmd.append("--live")
            if c_holds:
                sat_cmd.extend(["--holds", ",".join(c_holds)])
            _run_step(sat_cmd, "export_satellite_b_signal")
        tracker_cmd = [
            py_exe,
            str(_PROJECT_ROOT / "scripts" / "v6_paper_tracker.py"),
            "--capital",
            str(args.capital),
            "--trade-date",
            today.isoformat(),
        ]
        if _is_postclose_catchup() and not args.allow_postclose_fill:
            logger.warning(
                "当前时间已过 15:00 收盘（休眠补跑时段），自动以 --mark-only 仅估值记账，跳过今日调仓成交以防前视偏差。"
            )
            tracker_cmd.append("--mark-only")
        _run_step(tracker_cmd, "update_v6_paper_ledger")
        # 前向晋级与风控熔断门禁：日常 OBSERVING 保持绝对静默；仅触发 -20% 回撤熔断或
        # 首次达成 60 交易日可评审里程碑时发送单次去重飞书提醒（失败不影响主任务）。
        try:
            from src.services.v6_lab_service import load_v6_lab_snapshot

            gate = (load_v6_lab_snapshot() or {}).get("forward_gate")
            if isinstance(gate, dict):
                g_status = str(gate.get("status") or "OBSERVING")
                logger.info("[v6-gate] %s: %s", g_status, gate.get("summary"))
                should_alert = (
                    g_status == "KILL_ALERT"
                    or (
                        g_status == "READY_FOR_REVIEW"
                        and int(gate.get("trading_days") or 0) == int(gate.get("min_days") or 60)
                    )
                )
                if should_alert:
                    from src.notification import NotificationService

                    title = (
                        "【v6.0 前向验证触发风控熔断】"
                        if g_status == "KILL_ALERT"
                        else "【v6.0 前向验证满 60 日 · 可人工评审晋级】"
                    )
                    NotificationService().send(
                        f"{title}\n{gate.get('summary')}\n详见 Web `/assistant/compare` 或飞书 `/v6验证`。",
                        route_type="strategy_autostop",
                        severity="critical" if g_status == "KILL_ALERT" else "warning",
                        dedup_key=f"v6_forward_gate:{g_status}:{today.isoformat()}",
                    )
        except Exception as exc:  # noqa: BLE001 - 门禁提醒失败不拖垮每日纸面记账
            logger.warning("[v6-gate] 前向门禁检查/告警异常（已跳过）: %r", exc)

        # 纯个股独立实验观察轨（V1-E / V1-D / SW-B1 / T1-A）：严格非阻断、独立落盘 v6_experimental_ledger.json，
        # 绝不触碰核心 60 日纸面账本或晋级熔断门禁。
        try:
            exp_ledger_p = _PROJECT_ROOT / "output" / "v6_experimental_ledger.json"
            exp_holds: Dict[str, list[str]] = {"v1_e": [], "v1_d": [], "t1_a": [], "sw_b1": []}
            if exp_ledger_p.exists():
                edata = json.loads(exp_ledger_p.read_text(encoding="utf-8"))
                esl = edata.get("sleeves") or {}
                exp_holds["v1_e"] = list(((esl.get("V1-E_深度净现金_6M动量") or {}).get("positions") or {}).keys())
                exp_holds["v1_d"] = list(((esl.get("V1-D_深度净现金_纯左侧") or {}).get("positions") or {}).keys())
                exp_holds["t1_a"] = list(((esl.get("T1-A_20日放量突破_ATR止损") or {}).get("positions") or {}).keys())
                exp_holds["sw_b1"] = list(((esl.get("SW-B1_市场宽度极恐慌抄底") or {}).get("positions") or {}).keys())
            exp_sig_cmd = [py_exe, str(_QUANT_SCRIPTS / "export_experimental_stock_signal.py")]
            if not args.skip_fetch:
                exp_sig_cmd.append("--live")
            if exp_holds["v1_e"]:
                exp_sig_cmd.extend(["--v1-e-holds", ",".join(exp_holds["v1_e"])])
            if exp_holds["v1_d"]:
                exp_sig_cmd.extend(["--v1-d-holds", ",".join(exp_holds["v1_d"])])
            if exp_holds["t1_a"]:
                exp_sig_cmd.extend(["--t1-a-holds", ",".join(exp_holds["t1_a"])])
            if exp_holds["sw_b1"]:
                exp_sig_cmd.extend(["--sw-b1-holds", ",".join(exp_holds["sw_b1"])])
            _run_step(exp_sig_cmd, "export_experimental_stock_signal")

            exp_trk_cmd = [
                py_exe,
                str(_PROJECT_ROOT / "scripts" / "v6_experimental_tracker.py"),
                "--capital",
                str(args.capital),
                "--trade-date",
                today.isoformat(),
            ]
            if _is_postclose_catchup() and not args.allow_postclose_fill:
                exp_trk_cmd.append("--mark-only")
            _run_step(exp_trk_cmd, "update_v6_experimental_ledger")
        except Exception as exc:  # noqa: BLE001 - 实验轨异常绝不影响主任务退出码
            logger.warning("[v6-exp] 纯个股实验观察轨更新异常（已隔离跳过）: %r", exc)

    render_cmd = [
        py_exe,
        str(_PROJECT_ROOT / "scripts" / "render_v6_action_card.py"),
        "--signal",
        str(_SIGNAL_JSON),
    ]
    if args.send:
        render_cmd.append("--send")
        if not args.always_send:
            render_cmd.append("--only-when-actionable")
    _run_step(render_cmd, "render_v6_action_card")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
