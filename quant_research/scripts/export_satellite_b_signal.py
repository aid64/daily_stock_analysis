# -*- coding: utf-8 -*-
"""导出 Satellite B（A 股主板真高股息 + 流动性硬闸 + 9M 正动量）最新月度前向信号契约

契约路径（已登记于 docs/agents/domain.md）：
- 输出：`quant_research/output/satellite_b_v6_latest_signal.json`
- 消费方：`daily_stock_analysis/scripts/v6_paper_tracker.py`（严格文件契约，不跨项目 import）
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List

import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _QUANT_ROOT.parent
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.backtest.high_dividend_momentum import (  # noqa: E402
    HighDivConfig,
    _build_st_lookup,
    _prepare_pit_financials,
    select_candidates_pit,
)
from quant_research.core.tushare_pagination import (  # noqa: E402
    call_with_retry,
    fetch_tushare_paginated,
)

SNAPSHOT_PATH = _QUANT_ROOT / "output" / "dividend_pit_snapshot.pkl"
SIGNAL_OUT = _QUANT_ROOT / "output" / "satellite_b_v6_latest_signal.json"


_CN_NO_PROXY_HOSTS = ("api.waditu.com", ".waditu.com", "qt.gtimg.cn")


def _ensure_cn_api_no_proxy() -> None:
    """为 Tushare 直连域名补充 NO_PROXY，防止本地系统代理停服（WinError 10061）阻断国内接口。"""
    raw = ",".join(filter(None, (os.environ.get("NO_PROXY", ""), os.environ.get("no_proxy", ""))))
    cur: List[str] = []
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


def _load_tushare_token() -> str:
    tok = os.environ.get("TUSHARE_TOKEN", "").strip()
    if tok:
        return tok
    env_p = _REPO_ROOT / "daily_stock_analysis" / ".env"
    if env_p.exists():
        for line in env_p.read_text(encoding="utf-8").splitlines():
            if line.startswith("TUSHARE_TOKEN="):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val:
                    return val
    raise RuntimeError("未找到 TUSHARE_TOKEN，无法使用 --live 实时月度增量模式")


def _ts_call(fn: Callable[..., Any], *args: Any, attempts: int = 3, delay_s: float = 1.0, **kwargs: Any) -> Any:
    """对 Tushare 接口做有限次退避重试，避免月初调仓瞬时限流导致整月信号中断。"""
    return call_with_retry(fn, *args, attempts=attempts, sleep_s=0.0, backoff_s=delay_s, **kwargs)


def generate_satellite_b_signal_live(
    cfg: HighDivConfig,
    current_holds: List[str] | None = None,
    as_of: date | None = None,
    pro: Any | None = None,
) -> Dict[str, Any]:
    """轻量实时增量模式（~5 秒）：仅向 Tushare 分页拉取当期与 N 月前两个截面 + 近两年年报，零截断。"""
    if pro is None:
        _ensure_cn_api_no_proxy()
        import tushare as ts

        pro = ts.pro_api(_load_tushare_token())
    ref_day = as_of or date.today()
    start_cal = (ref_day - timedelta(days=400)).strftime("%Y%m%d")
    end_cal = ref_day.strftime("%Y%m%d")
    cal = _ts_call(pro.trade_cal, exchange="SSE", start_date=start_cal, end_date=end_cal, is_open="1")
    tds = sorted(cal["cal_date"].astype(str).tolist())
    if len(tds) < 20:
        raise RuntimeError(f"交易日历不足: {len(tds)}")

    # 信号日 = 最近已完成交易日（若在月初首日盘中，使用上月末最后一个交易日以严格对齐月频 PIT 口径）
    cur_ym = tds[-1][:6]
    prev_month_tds = [d for d in tds if d[:6] < cur_ym]
    sig_d = prev_month_tds[-1] if prev_month_tds else tds[-1]
    exec_d = tds[-1]

    # 找回溯 momentum_months 个月之前的月末交易日
    by_ym: Dict[str, List[str]] = {}
    for d in tds:
        by_ym.setdefault(d[:6], []).append(d)
    sig_ym = sig_d[:6]
    yms = sorted(k for k in by_ym if k <= sig_ym)
    prev_ym_idx = max(0, len(yms) - 1 - cfg.momentum_months)
    prev_sig_d = by_ym[yms[prev_ym_idx]][-1]

    # 全市场接口统一使用 limit=5000 + offset 分页，根除 cashflow_vip(6400)/income_vip(9000)/namechange(10000) 等静默截断
    db_sig = fetch_tushare_paginated(
        pro.daily_basic,
        attempts=3,
        sleep_s=0.1,
        trade_date=sig_d,
        fields="ts_code,close,dv_ttm,pe_ttm,pb,total_mv,turnover_rate",
    )
    dl_sig = fetch_tushare_paginated(
        pro.daily, attempts=3, sleep_s=0.1, trade_date=sig_d, fields="ts_code,open,close,amount"
    )
    af_sig = fetch_tushare_paginated(
        pro.adj_factor, attempts=3, sleep_s=0.1, trade_date=sig_d, fields="ts_code,adj_factor"
    )
    dl_prev = fetch_tushare_paginated(
        pro.daily, attempts=3, sleep_s=0.1, trade_date=prev_sig_d, fields="ts_code,close"
    )
    af_prev = fetch_tushare_paginated(
        pro.adj_factor, attempts=3, sleep_s=0.1, trade_date=prev_sig_d, fields="ts_code,adj_factor"
    )
    sb = fetch_tushare_paginated(
        pro.stock_basic, attempts=3, sleep_s=0.1, list_status="L", fields="ts_code,name,industry,list_date"
    )
    nc = fetch_tushare_paginated(
        pro.namechange, attempts=3, sleep_s=0.1, fields="ts_code,name,start_date,end_date"
    )

    yr = int(sig_d[:4])
    inc_parts, cf_parts = [], []
    for y in (yr - 2, yr - 1):
        inc = fetch_tushare_paginated(
            pro.income_vip,
            attempts=3,
            sleep_s=0.12,
            period=f"{y}1231",
            report_type="1",
            fields="ts_code,ann_date,f_ann_date,end_date,n_income_attr_p",
        )
        cf = fetch_tushare_paginated(
            pro.cashflow_vip,
            attempts=3,
            sleep_s=0.12,
            period=f"{y}1231",
            report_type="1",
            fields="ts_code,ann_date,f_ann_date,end_date,n_cashflow_act",
        )
        if inc is not None and not inc.empty:
            inc_parts.append(inc)
        if cf is not None and not cf.empty:
            cf_parts.append(cf)

    mini_snap = {
        "month_pairs": [
            {"ym": yms[prev_ym_idx], "signal_date": prev_sig_d, "exec_date": prev_sig_d},
            {"ym": cur_ym, "signal_date": sig_d, "exec_date": exec_d},
        ],
        "stock_basic": sb,
        "namechange": nc,
        "daily_basic": {sig_d: db_sig},
        "daily": {sig_d: dl_sig, prev_sig_d: dl_prev},
        "adj_factor": {sig_d: af_sig, prev_sig_d: af_prev},
        "income_annual": pd.concat(inc_parts, ignore_index=True) if inc_parts else pd.DataFrame(),
        "cashflow_annual": pd.concat(cf_parts, ignore_index=True) if cf_parts else pd.DataFrame(),
    }
    # 复用同一纯 PIT 函数，确保 --live 与回测口径 100% 逐位一致
    orig_mm = cfg.momentum_months
    live_cfg = HighDivConfig(
        top_k=cfg.top_k,
        momentum_months=1,  # mini_snap 只有 [prev_sig_d, sig_d] 两项，偏移 1 即精确对应 orig_mm 个月前
        min_dv_ttm=cfg.min_dv_ttm,
        max_pe_ttm=cfg.max_pe_ttm,
        min_total_mv_yi=cfg.min_total_mv_yi,
        min_daily_amount_wan=cfg.min_daily_amount_wan,
        max_stock_price=cfg.max_stock_price,
        require_true_cash_div=cfg.require_true_cash_div,
        min_ocf_to_ni=cfg.min_ocf_to_ni,
        max_payout_ratio=cfg.max_payout_ratio,
        require_pos_momentum=cfg.require_pos_momentum,
        rank_mode=cfg.rank_mode,
        rebalance_buffer_rank=cfg.rebalance_buffer_rank,
        max_per_industry=cfg.max_per_industry,
        exclude_symbols=cfg.exclude_symbols,
        dividend_tax_enabled=cfg.dividend_tax_enabled,
    )
    out = generate_satellite_b_signal(mini_snap, live_cfg, current_holds=current_holds)
    out["config"]["momentum_months"] = orig_mm
    out["source"] = "tushare_live_incremental"
    out["momentum_base_date"] = f"{prev_sig_d[:4]}-{prev_sig_d[4:6]}-{prev_sig_d[6:]}"
    return out


def generate_satellite_b_signal(
    snapshot: Dict[str, Any],
    cfg: HighDivConfig,
    current_holds: List[str] | None = None,
) -> Dict[str, Any]:
    """基于最新月末信号日严格 PIT 生成 Satellite B 目标持仓与备选清单。"""
    month_pairs = snapshot["month_pairs"]
    daily_basic_map = snapshot["daily_basic"]
    daily_map = snapshot["daily"]
    adj_map = snapshot["adj_factor"]
    stock_basic = snapshot["stock_basic"]

    name_map = dict(zip(stock_basic["ts_code"].astype(str), stock_basic["name"].astype(str)))
    ind_map = (
        dict(zip(stock_basic["ts_code"].astype(str), stock_basic["industry"].fillna("未知").astype(str)))
        if "industry" in stock_basic.columns
        else {}
    )
    st_lookup = _build_st_lookup(snapshot.get("namechange", pd.DataFrame()))
    pit_fin = _prepare_pit_financials(snapshot["income_annual"], snapshot["cashflow_annual"])

    latest_idx = len(month_pairs) - 1
    latest_mp = month_pairs[latest_idx]
    sig_d = latest_mp["signal_date"]
    prev_idx = max(0, latest_idx - cfg.momentum_months)
    prev_sig_d = month_pairs[prev_idx]["signal_date"]

    def _adj_close_dict(td: str) -> Dict[str, float]:
        dl = daily_map.get(td)
        af = adj_map.get(td)
        if dl is None or af is None or dl.empty or af.empty:
            return {}
        m = dl[["ts_code", "close"]].merge(af[["ts_code", "adj_factor"]], on="ts_code")
        return dict(zip(m["ts_code"].astype(str), m["close"] * m["adj_factor"]))

    dl_sig = daily_map.get(sig_d)
    amt_map = (
        dict(zip(dl_sig["ts_code"].astype(str), pd.to_numeric(dl_sig["amount"], errors="coerce").fillna(0.0)))
        if (dl_sig is not None and not dl_sig.empty and "amount" in dl_sig.columns)
        else None
    )

    cands = select_candidates_pit(
        signal_date=sig_d,
        db_df=daily_basic_map.get(sig_d, pd.DataFrame()),
        adj_price_now=_adj_close_dict(sig_d),
        adj_price_prev=_adj_close_dict(prev_sig_d),
        pit_fin=pit_fin,
        st_lookup=st_lookup,
        name_map=name_map,
        cfg=cfg,
        daily_amount_qian=amt_map,
    )

    holds_in = list(current_holds or [])
    ranked_codes = [c["ts_code"] for c in cands]
    keep_cutoff = set(ranked_codes[: cfg.top_k + cfg.rebalance_buffer_rank])
    targets: List[str] = []
    ind_cnt: Dict[str, int] = {}
    for s in holds_in:
        if s in keep_cutoff and len(targets) < cfg.top_k:
            ind = ind_map.get(s)
            if cfg.max_per_industry is None or not ind or ind_cnt.get(ind, 0) < cfg.max_per_industry:
                targets.append(s)
                if ind:
                    ind_cnt[ind] = ind_cnt.get(ind, 0) + 1
    for code in ranked_codes:
        if len(targets) >= cfg.top_k:
            break
        if code in targets:
            continue
        ind = ind_map.get(code)
        if cfg.max_per_industry is not None and ind and ind_cnt.get(ind, 0) >= cfg.max_per_industry:
            continue
        targets.append(code)
        if ind:
            ind_cnt[ind] = ind_cnt.get(ind, 0) + 1

    def _format_row(c: Dict[str, Any]) -> Dict[str, Any]:
        sym = c["ts_code"]
        return {
            "symbol": sym,
            "name": name_map.get(sym, sym),
            "industry": ind_map.get(sym, "未知"),
            "dv_ttm_pct": round(float(c["dv_ttm"]), 2),
            "pe_ttm": round(float(c["pe_ttm"]), 2),
            "close": round(float(c["close"]), 2),
            "total_mv_yi": round(float(c["total_mv_yi"]), 1),
            "mom_pct": round(float(c["mom"]) * 100.0, 2),
        }

    row_by_sym = {c["ts_code"]: _format_row(c) for c in cands}
    top_rows = [row_by_sym[c["ts_code"]] for c in cands[:20]]
    selected_details = [row_by_sym[s] for s in targets if s in row_by_sym]

    return {
        "schema_version": "satellite_b_v6_signal_v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "rebalance_ym": latest_mp["ym"],
        "signal_date": f"{sig_d[:4]}-{sig_d[4:6]}-{sig_d[6:]}",
        "exec_date": f"{latest_mp['exec_date'][:4]}-{latest_mp['exec_date'][4:6]}-{latest_mp['exec_date'][6:]}",
        "config": {
            "top_k": cfg.top_k,
            "momentum_months": cfg.momentum_months,
            "min_dv_ttm": cfg.min_dv_ttm,
            "max_pe_ttm": cfg.max_pe_ttm,
            "min_total_mv_yi": cfg.min_total_mv_yi,
            "min_daily_amount_wan": cfg.min_daily_amount_wan,
            "max_stock_price": cfg.max_stock_price,
            "rebalance_buffer_rank": cfg.rebalance_buffer_rank,
            "max_per_industry": cfg.max_per_industry,
        },
        "selected": targets,
        "selected_details": selected_details,
        "top_candidates": top_rows,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="导出 Satellite B 真高股息+9M动量 最新月度信号")
    ap.add_argument("--snapshot", default=str(SNAPSHOT_PATH))
    ap.add_argument("--live", action="store_true", help="轻量实时增量模式：直连 Tushare 仅拉当前与 N 月前两个截面（~3 秒）")
    ap.add_argument("--top-k", type=int, default=2)
    ap.add_argument("--momentum-months", type=int, default=9)
    ap.add_argument("--holds", default="", help="逗号分隔的当前持仓代码，用于换仓缓冲带")
    ap.add_argument("--out", default=str(SIGNAL_OUT))
    args = ap.parse_args(argv)

    cfg = HighDivConfig(
        top_k=args.top_k,
        momentum_months=args.momentum_months,
        require_true_cash_div=True,
        require_pos_momentum=True,
        rank_mode="dv_plus_mom",
        min_daily_amount_wan=5000.0,
        max_stock_price=45.0,
        rebalance_buffer_rank=2,
        dividend_tax_enabled=True,
    )
    holds = [s.strip() for s in args.holds.split(",") if s.strip()]
    if args.live:
        sig = generate_satellite_b_signal_live(cfg, current_holds=holds)
    else:
        with open(args.snapshot, "rb") as f:
            snap = pickle.load(f)
        sig = generate_satellite_b_signal(snap, cfg, current_holds=holds)
        sig["source"] = "snapshot_offline"
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(sig, ensure_ascii=False, indent=2)
    tmp_p = out_p.with_name(out_p.name + ".tmp")
    tmp_p.write_text(text, encoding="utf-8")
    os.replace(tmp_p, out_p)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
