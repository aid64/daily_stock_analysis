# -*- coding: utf-8 -*-
"""构建 2019–2026 A 股主板月度 PIT 高股息+动量快照（零幸存者偏差、严格按 ann_date）

用途：
- 一次性从 Tushare Pro（VIP 全市场批量接口）拉取 2019-01 至最新交易日的：
  1. 股票基础表（含上市 L + 退市 D，杜绝幸存者偏差）
  2. 每月末信号日（signal_date）与次月首个交易日（exec_date）的 `daily_basic`、`daily`、`adj_factor`
  3. 2018–2026 全部年报（1231）与三季报（0930）的 `income_vip`、`cashflow_vip`（带真实 `ann_date`）
- 落盘至 `quant_research/output/dividend_pit_snapshot.pkl`，后续回测与单测完全离线运行。
"""
from __future__ import annotations

import argparse
import os
import pickle
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _QUANT_ROOT.parent
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.core.tushare_pagination import (  # noqa: E402
    call_with_retry,
    fetch_tushare_paginated,
)

DEFAULT_OUT = _QUANT_ROOT / "output" / "dividend_pit_snapshot.pkl"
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
    raise RuntimeError("未找到 TUSHARE_TOKEN（请设置环境变量或配置 daily_stock_analysis/.env）")


def _call_with_retry(fn, *args, retries: int = 4, sleep_s: float = 0.35, **kwargs):
    return call_with_retry(fn, *args, attempts=retries, sleep_s=sleep_s, **kwargs)


def _fetch_annual_financials_and_namechange(pro: Any, start_year: int, end_year: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """统一使用 limit=5000 + offset 自动翻页拉取全量年报利润表、现金流表与 ST 更名记录，彻底杜绝静默截断。"""
    inc_frames: List[pd.DataFrame] = []
    cf_frames: List[pd.DataFrame] = []
    for yr in range(start_year, end_year + 1):
        period = f"{yr}1231"
        inc = fetch_tushare_paginated(
            pro.income_vip,
            period=period,
            report_type="1",
            fields="ts_code,ann_date,f_ann_date,end_date,n_income_attr_p",
            sleep_s=0.14,
        )
        cf = fetch_tushare_paginated(
            pro.cashflow_vip,
            period=period,
            report_type="1",
            fields="ts_code,ann_date,f_ann_date,end_date,n_cashflow_act",
            sleep_s=0.14,
        )
        print(f"   period={period}: income_vip={len(inc)}, cashflow_vip={len(cf)}")
        if inc is not None and not inc.empty:
            inc_frames.append(inc)
        if cf is not None and not cf.empty:
            cf_frames.append(cf)
    income_df = pd.concat(inc_frames, ignore_index=True) if inc_frames else pd.DataFrame()
    cashflow_df = pd.concat(cf_frames, ignore_index=True) if cf_frames else pd.DataFrame()
    namechange = fetch_tushare_paginated(
        pro.namechange,
        fields="ts_code,name,start_date,end_date",
        sleep_s=0.14,
    )
    print(f"   namechange={len(namechange)}")
    return income_df, cashflow_df, namechange


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="构建 2019–2026 月度 PIT 高股息快照")
    ap.add_argument("--start", default="20181001", help="起始日期（含动量预热期）")
    ap.add_argument("--end", default=date.today().strftime("%Y%m%d"))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument(
        "--refresh-financials-only",
        action="store_true",
        help="保留既有行情/估值矩阵，仅用全量分页刷新 income_annual、cashflow_annual 与 namechange",
    )
    args = ap.parse_args(argv)

    _ensure_cn_api_no_proxy()
    import tushare as ts

    pro = ts.pro_api(_load_tushare_token())
    out_path = Path(args.out)

    if args.refresh_financials_only:
        if not out_path.exists():
            raise FileNotFoundError(f"无法增量刷新，现有快照不存在: {out_path}")
        with open(out_path, "rb") as f:
            payload = pickle.load(f)
        print(f"增量分页刷新 {out_path.name} 财务表与 ST 更名表 (2017..{date.today().year})...")
        income_df, cashflow_df, namechange = _fetch_annual_financials_and_namechange(pro, 2017, date.today().year)
        payload["income_annual"] = income_df
        payload["cashflow_annual"] = cashflow_df
        payload["namechange"] = namechange
        payload["financials_refreshed_at"] = datetime.now().isoformat(timespec="seconds")
        tmp_path = out_path.with_suffix(".pkl.tmp")
        with open(tmp_path, "wb") as f:
            pickle.dump(payload, f)
        os.replace(tmp_path, out_path)
        print(
            f"完成增量刷新！{out_path}（{out_path.stat().st_size / 1024 / 1024:.2f} MB，"
            f"income={len(income_df)} 行，cashflow={len(cashflow_df)} 行，namechange={len(namechange)} 行）"
        )
        return 0

    print("1/4 拉取交易日历与全市场股票列表（含退市）...")
    cal = _call_with_retry(
        pro.trade_cal, exchange="SSE", start_date=args.start, end_date=args.end, is_open="1"
    )
    trade_dates = sorted(cal["cal_date"].astype(str).tolist())

    sb_l = fetch_tushare_paginated(
        pro.stock_basic, list_status="L", fields="ts_code,name,industry,list_date,delist_date,market", sleep_s=0.14
    )
    sb_d = fetch_tushare_paginated(
        pro.stock_basic, list_status="D", fields="ts_code,name,industry,list_date,delist_date,market", sleep_s=0.14
    )
    sb_p = fetch_tushare_paginated(
        pro.stock_basic, list_status="P", fields="ts_code,name,industry,list_date,delist_date,market", sleep_s=0.14
    )
    stock_basic = pd.concat([sb_l, sb_d, sb_p], ignore_index=True).drop_duplicates("ts_code")

    # 按自然月分组：每月最后一个交易日 = signal_date，次月第一个交易日 = exec_date
    by_ym: Dict[str, List[str]] = {}
    for d in trade_dates:
        by_ym.setdefault(d[:6], []).append(d)
    yms = sorted(by_ym.keys())
    month_pairs: List[Dict[str, str]] = []
    dates_needed: set[str] = set()
    for idx in range(len(yms) - 1):
        sig_d = by_ym[yms[idx]][-1]
        exe_d = by_ym[yms[idx + 1]][0]
        month_pairs.append({"ym": yms[idx + 1], "signal_date": sig_d, "exec_date": exe_d})
        dates_needed.add(sig_d)
        dates_needed.add(exe_d)
    # 最后一个月也加期末日用于净值估值
    last_d = by_ym[yms[-1]][-1]
    dates_needed.add(last_d)

    sorted_dates = sorted(dates_needed)
    print(f"2/4 拉取 {len(sorted_dates)} 个关键交易日（月末信号日+月初开盘日）的 daily / daily_basic / adj_factor...")
    daily_basic_map: Dict[str, pd.DataFrame] = {}
    daily_map: Dict[str, pd.DataFrame] = {}
    adj_map: Dict[str, pd.DataFrame] = {}
    for i, td in enumerate(sorted_dates, 1):
        db = fetch_tushare_paginated(
            pro.daily_basic,
            trade_date=td,
            fields="ts_code,close,dv_ttm,pe_ttm,pb,total_mv,turnover_rate",
            sleep_s=0.1,
        )
        dl = fetch_tushare_paginated(
            pro.daily,
            trade_date=td,
            fields="ts_code,open,high,low,close,pct_chg,vol,amount",
            sleep_s=0.1,
        )
        af = fetch_tushare_paginated(
            pro.adj_factor,
            trade_date=td,
            fields="ts_code,adj_factor",
            sleep_s=0.1,
        )
        daily_basic_map[td] = db
        daily_map[td] = dl
        adj_map[td] = af
        if i % 30 == 0 or i == len(sorted_dates):
            print(f"   进度 {i}/{len(sorted_dates)} ({td})")

    print("3/4-4/4 分页拉取 2017–今 年报（1231）利润表、现金流量表与 ST 更名记录...")
    income_df, cashflow_df, namechange = _fetch_annual_financials_and_namechange(pro, 2017, date.today().year)

    payload = {
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "start_date": args.start,
        "end_date": args.end,
        "last_trade_date": last_d,
        "month_pairs": month_pairs,
        "stock_basic": stock_basic,
        "namechange": namechange,
        "daily_basic": daily_basic_map,
        "daily": daily_map,
        "adj_factor": adj_map,
        "income_annual": income_df,
        "cashflow_annual": cashflow_df,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".pkl.tmp")
    with open(tmp_path, "wb") as f:
        pickle.dump(payload, f)
    os.replace(tmp_path, out_path)
    print(
        f"完成！已原子保存至 {out_path}（{out_path.stat().st_size / 1024 / 1024:.2f} MB，"
        f"{len(month_pairs)} 个月度调仓对，年报利润表 {len(income_df)} 行，现金流 {len(cashflow_df)} 行）"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
