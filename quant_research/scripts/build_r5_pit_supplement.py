# -*- coding: utf-8 -*-
"""构建 R5 激进个股多流派 PIT 增量财务/业绩预告快照 r5_pit_supplement.pkl

严格增量、只读复用 `dividend_pit_snapshot.pkl`，不破坏现有高股息 PIT 快照：
1. `fina_indicator_quarterly`: 2017Q4–2026Q3 全部季度财务指标（`roe`, `roe_dt`, `netprofit_yoy`,
   `q_profit_yoy`, `q_profit_qoq`, `ocfps`, `eps`，带真实公告日 `ann_date`）
2. `forecast_all`: 2018Q4–2026Q4 全部业绩预告（`type`, `p_change_min`, `p_change_max`，带真实 `ann_date`）
3. `warmup_2018_monthly`: 2018-01 至 2018-09 共 9 个月末的 `daily` + `adj_factor`，使 2019-01 起即有完整 12 个月 52 周高点与 6M-1M 动量预热。
"""
from __future__ import annotations

import argparse
import os
import pickle
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _QUANT_ROOT.parent
DEFAULT_OUT = _QUANT_ROOT / "output" / "r5_pit_supplement.pkl"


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


def _call_with_retry(fn, *args, retries: int = 4, sleep_s: float = 0.2, **kwargs):
    last_exc = None
    for i in range(retries):
        try:
            df = fn(*args, **kwargs)
            if sleep_s > 0:
                time.sleep(sleep_s)
            return df
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"Tushare 调用失败: {last_exc!r}")


def _quarterly_periods(start_year: int, end_year: int) -> List[str]:
    out: List[str] = []
    for y in range(start_year, end_year + 1):
        for md in ("0331", "0630", "0930", "1231"):
            out.append(f"{y}{md}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="构建 R5 激进个股 PIT 财务与业绩预告增量快照")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)

    import tushare as ts

    pro = ts.pro_api(_load_tushare_token())
    cur_year = date.today().year
    periods = _quarterly_periods(2017, cur_year)

    print(f"1/3 拉取 {len(periods)} 期季度财务指标 fina_indicator_vip (2017–{cur_year})...")
    fi_frames: List[pd.DataFrame] = []
    fi_fields = "ts_code,ann_date,end_date,roe,roe_dt,netprofit_yoy,q_profit_yoy,q_profit_qoq,ocfps,eps"
    for i, p in enumerate(periods, 1):
        df = _call_with_retry(pro.fina_indicator_vip, period=p, fields=fi_fields, sleep_s=0.18)
        if df is not None and not df.empty:
            fi_frames.append(df)
        if i % 12 == 0 or i == len(periods):
            print(f"   fina_indicator_vip {i}/{len(periods)} ({p})")
    fina_df = pd.concat(fi_frames, ignore_index=True) if fi_frames else pd.DataFrame()

    fc_periods = _quarterly_periods(2018, cur_year)
    print(f"2/3 拉取 {len(fc_periods)} 期业绩预告 forecast_vip (2018–{cur_year})...")
    fc_frames: List[pd.DataFrame] = []
    fc_fields = "ts_code,ann_date,end_date,type,p_change_min,p_change_max,last_parent_net"
    for i, p in enumerate(fc_periods, 1):
        df = _call_with_retry(pro.forecast_vip, period=p, fields=fc_fields, sleep_s=0.18)
        if df is not None and not df.empty:
            fc_frames.append(df)
        if i % 12 == 0 or i == len(fc_periods):
            print(f"   forecast_vip {i}/{len(fc_periods)} ({p})")
    forecast_df = pd.concat(fc_frames, ignore_index=True) if fc_frames else pd.DataFrame()

    print("3/3 拉取 2018-01..2018-09 月末行情与复权因子（供 2019-01 完整 12M 52 周高点预热）...")
    cal = _call_with_retry(
        pro.trade_cal, exchange="SSE", start_date="20180101", end_date="20180930", is_open="1", sleep_s=0.15
    )
    by_ym: Dict[str, List[str]] = {}
    for d in sorted(cal["cal_date"].astype(str).tolist()):
        by_ym.setdefault(d[:6], []).append(d)
    warmup_dates = [by_ym[ym][-1] for ym in sorted(by_ym.keys())]
    warmup_daily: Dict[str, pd.DataFrame] = {}
    warmup_adj: Dict[str, pd.DataFrame] = {}
    for td in warmup_dates:
        warmup_daily[td] = _call_with_retry(
            pro.daily, trade_date=td, fields="ts_code,open,high,low,close,pct_chg,vol,amount", sleep_s=0.15
        )
        warmup_adj[td] = _call_with_retry(
            pro.adj_factor, trade_date=td, fields="ts_code,adj_factor", sleep_s=0.15
        )

    payload: Dict[str, Any] = {
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "fina_indicator_quarterly": fina_df,
        "forecast_all": forecast_df,
        "warmup_2018_dates": warmup_dates,
        "warmup_2018_daily": warmup_daily,
        "warmup_2018_adj": warmup_adj,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")
    with open(tmp_path, "wb") as f:
        pickle.dump(payload, f)
    os.replace(tmp_path, out_path)
    print(
        f"完成！已原子保存至 {out_path}（{out_path.stat().st_size / 1024 / 1024:.2f} MB，"
        f"fina_indicator={len(fina_df)} 行，forecast={len(forecast_df)} 行，warmup={len(warmup_dates)} 月）"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
