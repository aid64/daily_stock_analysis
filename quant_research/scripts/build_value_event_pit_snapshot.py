# -*- coding: utf-8 -*-
"""构建价值投资与事件催化 PIT 增量快照 value_event_pit_snapshot.pkl

严格遵循 Point-in-Time（PIT）原则与零静默截断分页策略：
1. `balancesheet_annual`（2015–2026 年报，report_type=1 合并报表）：总资产、总负债、商誉、货币资金、有息负债、归母净资产；
2. `cashflow_annual`（2015–2026 年报，report_type=1 合并报表）：经营现金流净额 + 购建固定/无形/长期资产支付现金（CapEx）；
3. `fina_quality_annual`（2015–2026 年报）：ROE、扣非 ROE、ROIC、毛利率、资产负债率、FCFF/FCFE；
4. `holdertrade_in`（2018–今，自适应日期二分防 3,000 行截断）：主板高管/股东增持明细（含真实 `ann_date`）；
5. `repurchase`（2018–今，自适应日期二分防 2,000 行截断）：主板上市公司回购预案与实施明细（含真实 `ann_date`）。
"""
from __future__ import annotations

import argparse
import os
import pickle
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, List

import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _QUANT_ROOT.parent
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.backtest.high_dividend_momentum import is_main_board  # noqa: E402
from quant_research.core.tushare_pagination import (  # noqa: E402
    call_with_retry,
    fetch_tushare_paginated,
)

DEFAULT_OUT = _QUANT_ROOT / "output" / "value_event_pit_snapshot.pkl"
_CN_NO_PROXY_HOSTS = ("api.waditu.com", ".waditu.com", "qt.gtimg.cn")


def _ensure_cn_api_no_proxy() -> None:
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
    env_path = _REPO_ROOT / "daily_stock_analysis" / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("TUSHARE_TOKEN="):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                if val:
                    return val
    raise RuntimeError("未找到 TUSHARE_TOKEN")


def _call_with_retry(fn: Callable, *args, retries: int = 4, sleep_s: float = 0.16, **kwargs):
    return call_with_retry(fn, *args, attempts=retries, sleep_s=sleep_s, **kwargs)


def _fetch_date_range_adaptive(
    fn: Callable,
    start_d: date,
    end_d: date,
    *,
    cap_threshold: int,
    step_days: int = 90,
    extra_kwargs: dict | None = None,
) -> pd.DataFrame:
    """按日期窗口分段拉取，并在命中单次行数上限时自动二分日期区间，杜绝静默截断。"""
    kwargs = dict(extra_kwargs or {})
    frames: List[pd.DataFrame] = []

    def _pull(a: date, b: date) -> None:
        df = _call_with_retry(
            fn,
            start_date=a.strftime("%Y%m%d"),
            end_date=b.strftime("%Y%m%d"),
            **kwargs,
        )
        if df is None or df.empty:
            return
        if len(df) >= cap_threshold and a < b:
            mid = a + timedelta(days=(b - a).days // 2)
            _pull(a, mid)
            _pull(mid + timedelta(days=1), b)
            return
        frames.append(df)

    cur = start_d
    while cur <= end_d:
        nxt = min(end_d, cur + timedelta(days=step_days - 1))
        _pull(cur, nxt)
        cur = nxt + timedelta(days=1)

    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="构建价值投资与事件催化 PIT 增量快照")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--start-year", type=int, default=2015)
    ap.add_argument("--event-start", default="2018-01-01")
    ap.add_argument(
        "--refresh-financials-only",
        action="store_true",
        help="保留既有增持/回购事件表，仅用全量分页刷新 4 张年报财务表",
    )
    args = ap.parse_args(argv)

    _ensure_cn_api_no_proxy()
    import tushare as ts

    pro = ts.pro_api(_load_tushare_token())
    today = date.today()
    periods = [f"{y}1231" for y in range(args.start_year, today.year + 1)]
    out_p = Path(args.out)

    existing_payload = None
    if args.refresh_financials_only:
        if not out_p.exists():
            raise FileNotFoundError(f"无法增量刷新，现有快照不存在: {out_p}")
        with out_p.open("rb") as f:
            existing_payload = pickle.load(f)

    print(f"1/6 分页拉取 {len(periods)} 期年报利润表 income_vip ({args.start_year}..{today.year})...")
    inc_fields = "ts_code,ann_date,f_ann_date,end_date,report_type,n_income_attr_p"
    inc_frames: List[pd.DataFrame] = []
    for p in periods:
        df = fetch_tushare_paginated(pro.income_vip, period=p, report_type="1", fields=inc_fields, sleep_s=0.14)
        if df is not None and not df.empty:
            inc_frames.append(df[df["ts_code"].map(is_main_board)])
    inc_df = pd.concat(inc_frames, ignore_index=True) if inc_frames else pd.DataFrame()
    print(f"   income_annual rows={len(inc_df)}")

    print(f"2/6 分页拉取 {len(periods)} 期年报资产负债表 balancesheet_vip ({args.start_year}..{today.year})...")
    bs_fields = (
        "ts_code,ann_date,f_ann_date,end_date,report_type,"
        "total_assets,total_liab,goodwill,money_cap,st_borr,lt_borr,bond_payable,"
        "non_cur_liab_due_1y,total_hldr_eqy_exc_min_int"
    )
    bs_frames: List[pd.DataFrame] = []
    for p in periods:
        df = fetch_tushare_paginated(pro.balancesheet_vip, period=p, report_type="1", fields=bs_fields, sleep_s=0.14)
        if df is not None and not df.empty:
            bs_frames.append(df[df["ts_code"].map(is_main_board)])
    bs_df = pd.concat(bs_frames, ignore_index=True) if bs_frames else pd.DataFrame()
    print(f"   balancesheet_annual rows={len(bs_df)}")

    print(f"3/6 分页拉取 {len(periods)} 期年报现金流量表 cashflow_vip ({args.start_year}..{today.year})...")
    cf_fields = "ts_code,ann_date,f_ann_date,end_date,report_type,n_cashflow_act,c_pay_acq_const_fiolta"
    cf_frames: List[pd.DataFrame] = []
    for p in periods:
        df = fetch_tushare_paginated(pro.cashflow_vip, period=p, report_type="1", fields=cf_fields, sleep_s=0.14)
        if df is not None and not df.empty:
            cf_frames.append(df[df["ts_code"].map(is_main_board)])
    cf_df = pd.concat(cf_frames, ignore_index=True) if cf_frames else pd.DataFrame()
    print(f"   cashflow_annual rows={len(cf_df)}")

    print(f"4/6 分页拉取 {len(periods)} 期年报质量指标 fina_indicator_vip ({args.start_year}..{today.year})...")
    fq_fields = "ts_code,ann_date,end_date,roe,roe_dt,roic,grossprofit_margin,debt_to_assets,ocfps,fcff,fcfe"
    fq_frames: List[pd.DataFrame] = []
    for p in periods:
        df = fetch_tushare_paginated(pro.fina_indicator_vip, period=p, fields=fq_fields, sleep_s=0.14)
        if df is not None and not df.empty:
            fq_frames.append(df[df["ts_code"].map(is_main_board)])
    fq_df = pd.concat(fq_frames, ignore_index=True) if fq_frames else pd.DataFrame()
    print(f"   fina_quality_annual rows={len(fq_df)}")

    if args.refresh_financials_only and existing_payload is not None:
        ht_raw = existing_payload.get("holdertrade_in", pd.DataFrame())
        rp_raw = existing_payload.get("repurchase", pd.DataFrame())
        print(f"5/6-6/6 保留既有事件表 (holdertrade_in={len(ht_raw)}, repurchase={len(rp_raw)})")
    else:
        ev_start = date.fromisoformat(args.event_start)
        print(f"5/6 拉取主板增持事件 stk_holdertrade ({ev_start}..{today}, 自适应二分防截断)...")
        ht_raw = _fetch_date_range_adaptive(
            pro.stk_holdertrade,
            ev_start,
            today,
            cap_threshold=2800,
            step_days=60,
            extra_kwargs={"trade_type": "IN"},
        )
        if not ht_raw.empty:
            ht_raw = ht_raw[ht_raw["ts_code"].map(is_main_board)].drop_duplicates().reset_index(drop=True)
        print(f"   holdertrade_in rows={len(ht_raw)}")

        print(f"6/6 拉取主板回购事件 repurchase ({ev_start}..{today}, 自适应二分防截断)...")
        rp_raw = _fetch_date_range_adaptive(
            pro.repurchase,
            ev_start,
            today,
            cap_threshold=1900,
            step_days=45,
        )
        if not rp_raw.empty:
            rp_raw = rp_raw[rp_raw["ts_code"].map(is_main_board)].drop_duplicates().reset_index(drop=True)
        print(f"   repurchase rows={len(rp_raw)}")

    payload = dict(existing_payload) if existing_payload is not None else {}
    payload.update({
        "built_at": payload.get("built_at") or datetime.now().isoformat(timespec="seconds"),
        "financials_refreshed_at": datetime.now().isoformat(timespec="seconds"),
        "start_year": args.start_year,
        "event_start": args.event_start,
        "end_date": today.isoformat(),
        "income_annual": inc_df,
        "balancesheet_annual": bs_df,
        "cashflow_annual": cf_df,
        "fina_quality_annual": fq_df,
        "holdertrade_in": ht_raw,
        "repurchase": rp_raw,
    })
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_p = out_p.with_suffix(".pkl.tmp")
    with tmp_p.open("wb") as f:
        pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp_p, out_p)
    sz_mb = out_p.stat().st_size / (1024 * 1024)
    print(f"\nSaved {out_p} ({sz_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
