# -*- coding: utf-8 -*-
"""v6.0 跨资产集中轮动 14:30 飞书行动卡渲染与推送脚本

严格遵循双项目文件契约（不跨项目 import quant_research）：
- 读取 quant_research/output/cross_asset_v6_latest_signal.json
- 输出精简可执行的行动卡（精确 100 份整手数、QDII 溢价红线、华泰涨乐财富通智能条件单参数）
- 支持 --only-when-actionable：仅在 BUY_NEW / SWITCH / EXIT_TO_DEFENSIVE 时推飞书，零噪音。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _PROJECT_ROOT.parent
DEFAULT_SIGNAL_PATH = _REPO_ROOT / "quant_research" / "output" / "cross_asset_v6_latest_signal.json"

ACTIONABLE_TYPES = frozenset({"BUY_NEW", "SWITCH", "EXIT_TO_DEFENSIVE"})


def is_actionable_signal(signal: Dict[str, Any]) -> bool:
    """判断当日信号是否需要用户实际下单操作（静默日返回 False）。"""
    action_type = str(signal.get("action_type") or "")
    if action_type:
        return action_type in ACTIONABLE_TYPES
    return str(signal.get("mode") or "") == "INVEST" and bool(signal.get("actionable_orders"))


def render_action_card_markdown(signal: Dict[str, Any]) -> str:
    """将 cross_asset_v6_latest_signal.json 渲染为高信噪比飞书行动卡 Markdown。"""
    as_of = str(signal.get("data_as_of") or "unknown")
    capital = float(signal.get("capital") or 0.0)
    mode = str(signal.get("mode") or "UNKNOWN")
    action_type = str(signal.get("action_type") or ("BUY_NEW" if mode == "INVEST" else "STAY_DEFENSIVE"))
    sell_symbols = list(signal.get("sell_symbols") or [])
    orders = list(signal.get("actionable_orders") or [])
    ranked = list(signal.get("ranked_scores") or [])

    action_labels = {
        "BUY_NEW": "新开仓买入",
        "SWITCH": "换仓（先卖旧仓，再买新仓）",
        "EXIT_TO_DEFENSIVE": "清仓转防守（现金 / 国债逆回购）",
        "HOLD_UNCHANGED": "继续持有（未触发换仓缓冲带，今日不动）",
        "STAY_DEFENSIVE": "空仓防守（不动 / 资金做国债逆回购 GC001 / R-001）",
    }

    lines = [
        f"## 🎯 v6.0 跨资产集中轮动 · 14:30 行动卡（数据截至 {as_of}）",
        f"- **测算资金**：¥{capital:,.0f}（华泰不免五最低 ¥5 口径）",
        f"- **今日动作**：**{action_labels.get(action_type, action_type)}**",
    ]

    if sell_symbols:
        lines.append(f"- **先卖出清仓**：`{', '.join(sell_symbols)}`（14:30–14:50 按对手价/最新价出清）")

    blocked_prems = list(signal.get("blocked_high_premium") or [])
    if blocked_prems:
        blk_str = "、".join(
            f"{b.get('name', b.get('symbol'))}(`{b.get('symbol', '')}`) 溢价 `{float(b.get('premium_pct', 0.0)):+.2f}%` > `{b.get('threshold_pct', 5.0)}%`"
            for b in blocked_prems
        )
        lines.append(f"- **🛡 已自动拦截高溢价标的**：{blk_str}")

    blocked_missing = list(signal.get("blocked_missing_premium") or [])
    if blocked_missing:
        miss_str = "、".join(
            f"{b.get('name', b.get('symbol'))}(`{b.get('symbol', '')}`)"
            for b in blocked_missing
        )
        lines.append(f"- **🔒 已自动拦截缺实时 IOPV 跨境标的（fail-closed）**：{miss_str}")

    blocked_crashes = list(signal.get("blocked_intraday_crash") or [])
    if blocked_crashes:
        crash_str = "、".join(
            f"{b.get('name', b.get('symbol'))}(`{b.get('symbol', '')}`) 盘中 `{float(b.get('intraday_pct', 0.0)):+.2f}%` ≤ `{float(b.get('threshold_pct', -4.0)):+.1f}%`"
            for b in blocked_crashes
        )
        lines.append(f"- **⚡ 已自动拦截盘中急跌标的**：{crash_str}")

    subs = list(signal.get("qdii_substitutions") or [])
    if subs:
        sub_str = "、".join(
            f"`{s.get('blocked_symbol', '')}` → 替补启用 {s.get('substitute_name', s.get('substitute_symbol'))}(`{s.get('substitute_symbol', '')}`"
            + (f" 溢价 `{float(s['substitute_premium_pct']):+.2f}%`" if s.get("substitute_premium_pct") is not None else "")
            + ")"
            for s in subs
        )
        lines.append(f"- **🔄 跨境高溢价自动替补**：{sub_str}")

    if mode != "INVEST" or not orders:
        lines.append("- **防守说明**：跨资产核心池无正动量过闸标的，空仓规避下行磨损，14:30–15:00 可顺手做 1 天期国债逆回购（沪 `204001` / 深 `131810`）。")
    else:
        for idx, o in enumerate(orders, 1):
            sym = o.get("symbol", "")
            name = o.get("name", sym)
            score = o.get("score", 0.0)
            ref_px = o.get("ref_price", 0.0)
            px_tag = "盘中实时价" if o.get("price_source") == "intraday_live" else "昨日收盘价"
            shares = int(o.get("suggested_shares") or 0)
            notional = float(o.get("estimated_notional") or 0.0)
            fee = float(o.get("estimated_fee_huatai") or 0.0)
            held_tag = "【当前已持有】" if o.get("already_held") else ""
            iopv = o.get("live_iopv")
            prem = o.get("qdii_premium_pct")
            iopv_str = (
                f" ｜ 实时 IOPV `{iopv:.4f}` / 溢价 `{prem:+.2f}%`"
                if (iopv is not None and prem is not None) else ""
            )
            lines.append(
                f"\n### {idx}. {name}（`{sym}`）{held_tag}｜得分 `{score:+.3f}`"
            )
            if o.get("already_held"):
                lines.append(f"- **建议操作**：继续持有，维持既有止损/回落卖出条件单（{px_tag} `{ref_px:.3f}`{iopv_str}）。")
            else:
                lines.append(
                    f"- **建议下单**：买入 `{shares:,}` 份（{px_tag} `{ref_px:.3f}`{iopv_str}，约 `¥{notional:,.0f}`，华泰预估佣金 `¥{fee:.2f}`）"
                )
            if o.get("qdii_warning"):
                prem_str = f"（当前实时溢价 `{prem:+.2f}%`）" if prem is not None else ""
                lines.append(f"- **⚠ 溢价提示**：{o['qdii_warning']}{prem_str}")

            cond = o.get("zhangle_conditional_orders") or {}
            hs = cond.get("hard_stop_order") or {}
            tp = cond.get("trailing_take_profit_order") or {}
            if (hs or tp) and not o.get("already_held"):
                lines.append("- **华泰涨乐财富通配套条件单（成交后立即挂单）**：")
                if hs:
                    lines.append(
                        f"  - **硬止损**：{hs.get('type')} → 跌破 `{hs.get('trigger_price')}`（`{hs.get('stop_loss_pct')}%`）按{hs.get('order_price_mode')}全仓卖出"
                    )
                if tp:
                    lines.append(
                        f"  - **移动止盈**：{tp.get('type')} → 涨至 `{tp.get('activate_price')}`（`+{tp.get('activate_gain_pct')}%`）启动，最高点回落 `{tp.get('pullback_pct')}%` 自动卖出"
                    )

    if ranked:
        top_str = " ｜ ".join(
            f"{r.get('name', r.get('symbol'))} `{r.get('score', 0):+.2f}`"
            for r in ranked[:5]
        )
        lines.append(f"\n**动量前 5 速览**：{top_str}")

    return "\n".join(lines) + "\n"


def load_signal(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Signal file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdio()
    ap = argparse.ArgumentParser(description="渲染/推送 v6.0 跨资产轮动 14:30 飞书行动卡")
    ap.add_argument("--signal", default=str(DEFAULT_SIGNAL_PATH))
    ap.add_argument("--send", action="store_true", help="经既有 NotificationService 发送至飞书")
    ap.add_argument(
        "--only-when-actionable",
        action="store_true",
        help="仅当 action_type 为 BUY_NEW/SWITCH/EXIT_TO_DEFENSIVE 时才推送飞书",
    )
    args = ap.parse_args(argv)

    sig = load_signal(Path(args.signal))
    md = render_action_card_markdown(sig)
    try:
        print(md)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "utf-8"
        print(md.encode(enc, errors="replace").decode(enc, errors="replace"))

    if args.send:
        if args.only_when_actionable and not is_actionable_signal(sig):
            print(f"Skip Feishu send: action_type={sig.get('action_type')} is not actionable.")
            return 0
        sys.path.insert(0, str(_PROJECT_ROOT))
        from src.notification import NotificationService  # noqa: E402

        svc = NotificationService()
        ok = svc.send_to_feishu(md)
        if not ok:
            print("Feishu delivery failed.", file=sys.stderr)
            return 1
        print("Feishu delivery succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
