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
import os
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _PROJECT_ROOT.parent
_QUANT_SCRIPTS = _REPO_ROOT / "quant_research" / "scripts"
_LIVE_PORTFOLIO_JSON = _PROJECT_ROOT / "output" / "v6_live_portfolio.json"
_SIGNAL_JSON = _REPO_ROOT / "quant_research" / "output" / "cross_asset_v6_latest_signal.json"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("v6_daily_1430")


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


def _is_cn_trading_day(today: date) -> bool:
    sys.path.insert(0, str(_PROJECT_ROOT))
    try:
        from src.core.trading_calendar import is_trading_day  # noqa: E402
        return bool(is_trading_day(today))
    except Exception as exc:  # noqa: BLE001
        logger.warning("交易日历模块不可用，降级为工作日判定: %r", exc)
        return today.weekday() < 5


def export_live_portfolio(out_path: Path, default_capital: float = 13000.0) -> Dict[str, Any]:
    """从 stock_analysis.db 活跃账户导出真实可用资金、总权益与持仓。"""
    os.chdir(_PROJECT_ROOT)
    sys.path.insert(0, str(_PROJECT_ROOT))
    from src.services.portfolio_service import PortfolioService  # noqa: E402

    svc = PortfolioService()
    accounts = svc.list_accounts(include_inactive=False)
    active = accounts[-1] if accounts else None

    total_cash = default_capital
    total_equity = default_capital
    positions: Dict[str, Dict[str, Any]] = {}
    account_name = "default"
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

    payload = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "account_name": account_name,
        "total_cash": round(total_cash, 2),
        "total_equity": round(total_equity, 2),
        "capital": round(total_equity, 2),
        "positions": positions,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info(
        "已导出实盘账户快照: account=%s total_equity=%.2f cash=%.2f positions=%d",
        account_name, total_equity, total_cash, len(positions),
    )
    return payload


def _run_step(cmd: list[str], label: str) -> None:
    logger.info("执行 %s: %s", label, " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(_REPO_ROOT), check=False)
    if res.returncode != 0:
        raise RuntimeError(f"{label} failed with exit code {res.returncode}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="v6.0 跨资产 ETF 每日 14:30 自动信号与推送")
    ap.add_argument("--skip-fetch", action="store_true", help="跳过新浪日线刷新，复用现有 feeds_snapshot_v6.pkl")
    ap.add_argument("--send", action="store_true", help="将行动卡推送到飞书")
    ap.add_argument("--always-send", action="store_true", help="即便今日无换仓动作也推送飞书（默认仅在有操作时推）")
    ap.add_argument("--force", action="store_true", help="忽略非交易日守卫强制运行")
    ap.add_argument("--capital", type=float, default=13000.0, help="无活跃账户时的兜底资金")
    args = ap.parse_args(argv)

    today = date.today()
    if not args.force and not _is_cn_trading_day(today):
        logger.info("非交易日 (%s)，v6 14:30 任务跳过。", today.isoformat())
        return 0

    export_live_portfolio(_LIVE_PORTFOLIO_JSON, default_capital=args.capital)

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
