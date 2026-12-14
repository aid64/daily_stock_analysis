# -*- coding: utf-8 -*-
"""构建 2018–2026 A 股主板逐日复权行情缓存（供日频 ATR 追踪止损与事件短波段高保真回测）

特性：
- 按自然年断点续传（`output/_daily_cache/mainboard_daily_{year}.parquet`），中断后重跑零重复消耗；
- 严格仅保留主板 A 股（600/601/603/605/000/001/002/003，涵盖历史退市股，零幸存者偏差）；
- 同步拉取沪深 300 指数日线（`output/csi300_daily_2018_2026.parquet`）用于大盘趋势择时闸；
- 紧凑 float32 存储 + 原子落盘至 `output/mainboard_daily_2018_2026.parquet`。
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import date
from pathlib import Path
from typing import Callable, List

import numpy as np
import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _QUANT_ROOT.parent
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.backtest.high_dividend_momentum import is_main_board  # noqa: E402

CACHE_DIR = _QUANT_ROOT / "output" / "_daily_cache"
DEFAULT_OUT = _QUANT_ROOT / "output" / "mainboard_daily_2018_2026.parquet"
CSI300_OUT = _QUANT_ROOT / "output" / "csi300_daily_2018_2026.parquet"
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


def _call_with_retry(fn: Callable, *args, retries: int = 4, sleep_s: float = 0.13, **kwargs):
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="构建 2018–2026 主板全量逐日 OHLCV + 复权因子缓存")
    ap.add_argument("--start-date", default="20180701")
    ap.add_argument("--end-date", default=date.today().strftime("%Y%m%d"))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--csi300-out", default=str(CSI300_OUT))
    ap.add_argument("--force-rebuild-year", type=int, default=None, help="强制重拉指定年份缓存")
    args = ap.parse_args(argv)

    _ensure_cn_api_no_proxy()
    import tushare as ts

    pro = ts.pro_api(_load_tushare_token())
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. 拉取沪深 300 指数日线（大盘择时闸）
    print(f"1/2 拉取沪深 300 日线 ({args.start_date}..{args.end_date})...")
    idx_df = _call_with_retry(
        pro.index_daily,
        ts_code="000300.SH",
        start_date="20180101",
        end_date=args.end_date,
        fields="ts_code,trade_date,open,high,low,close,pre_close,pct_chg,vol,amount",
    )
    idx_df = idx_df.sort_values("trade_date").reset_index(drop=True)
    idx_out = Path(args.csi300_out)
    idx_out.parent.mkdir(parents=True, exist_ok=True)
    tmp_idx = idx_out.with_suffix(".parquet.tmp")
    idx_df.to_parquet(tmp_idx, index=False)
    os.replace(tmp_idx, idx_out)
    print(f"   Saved {idx_out} ({len(idx_df)} trading days)")

    # 2. 按交易日历分组按年拉取全市场日线 + 复权因子，仅保留主板
    cal = _call_with_retry(
        pro.trade_cal,
        exchange="SSE",
        start_date=args.start_date,
        end_date=args.end_date,
        is_open="1",
    )
    all_tds = sorted(cal["cal_date"].astype(str).tolist())
    # 剔除今日盘中尚未收盘的日期（若当前早于 15:30）
    today_ymd = date.today().strftime("%Y%m%d")
    if time.localtime().tm_hour * 100 + time.localtime().tm_min < 1530:
        all_tds = [d for d in all_tds if d < today_ymd]

    by_year: dict[int, List[str]] = {}
    for d in all_tds:
        by_year.setdefault(int(d[:4]), []).append(d)

    cur_year = date.today().year
    yearly_files: List[Path] = []
    print(f"2/2 分年拉取主板日线 ({len(all_tds)} 交易日，覆盖 {min(by_year)}..{max(by_year)})...")
    for yr in sorted(by_year):
        tds = by_year[yr]
        cache_p = CACHE_DIR / f"mainboard_daily_{yr}.parquet"
        need_fetch = (
            (not cache_p.exists())
            or (yr == cur_year)
            or (args.force_rebuild_year == yr)
        )
        if not need_fetch:
            existing_yr = pd.read_parquet(cache_p, columns=["trade_date"])
            if existing_yr["trade_date"].nunique() >= len(tds) - 1:
                print(f"   [CACHE] {yr} 已完整缓存 ({len(existing_yr):,} 行)，跳过拉取")
                yearly_files.append(cache_p)
                continue

        # 增量续拉当年已有日期（仅补缺失日）
        existing_df = pd.DataFrame()
        done_dates: set[str] = set()
        if cache_p.exists() and args.force_rebuild_year != yr:
            existing_df = pd.read_parquet(cache_p)
            done_dates = set(existing_df["trade_date"].astype(str).unique())

        todo = [d for d in tds if d not in done_dates]
        print(f"   [FETCH] {yr}: 共 {len(tds)} 日，需拉 {len(todo)} 日...")
        frames: List[pd.DataFrame] = [existing_df] if not existing_df.empty else []
        t0 = time.time()
        for i, td in enumerate(todo, 1):
            d_df = _call_with_retry(
                pro.daily,
                trade_date=td,
                fields="ts_code,trade_date,open,high,low,close,pre_close,pct_chg,vol,amount",
            )
            a_df = _call_with_retry(
                pro.adj_factor,
                trade_date=td,
                fields="ts_code,trade_date,adj_factor",
            )
            if d_df is None or d_df.empty:
                continue
            d_df = d_df[d_df["ts_code"].map(is_main_board)]
            if d_df.empty:
                continue
            if a_df is not None and not a_df.empty:
                a_df = a_df[a_df["ts_code"].map(is_main_board)][["ts_code", "adj_factor"]]
                merged = d_df.merge(a_df, on="ts_code", how="inner")
            else:
                continue
            for col in ("open", "high", "low", "close", "pre_close", "pct_chg", "vol", "amount", "adj_factor"):
                merged[col] = pd.to_numeric(merged[col], errors="coerce").astype(np.float32)
            merged = merged.dropna(subset=["open", "high", "low", "close", "adj_factor"])
            frames.append(merged)
            if i % 60 == 0 or i == len(todo):
                elapsed = time.time() - t0
                print(f"      {yr}: {i}/{len(todo)} 日 ({td}), 耗时 {elapsed:.1f}s")

        if frames:
            yr_df = pd.concat(frames, ignore_index=True)
            yr_df = yr_df.drop_duplicates(["trade_date", "ts_code"], keep="last")
            yr_df = yr_df.sort_values(["trade_date", "ts_code"]).reset_index(drop=True)
            tmp_yr = cache_p.with_suffix(".parquet.tmp")
            yr_df.to_parquet(tmp_yr, index=False)
            os.replace(tmp_yr, cache_p)
            yearly_files.append(cache_p)
            print(f"   [OK] {yr} 落盘 {len(yr_df):,} 行")

    all_df = pd.concat([pd.read_parquet(p) for p in yearly_files], ignore_index=True)
    all_df = all_df.sort_values(["trade_date", "ts_code"]).reset_index(drop=True)
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = out_p.with_suffix(".parquet.tmp")
    all_df.to_parquet(tmp_out, index=False)
    os.replace(tmp_out, out_p)
    sz_mb = out_p.stat().st_size / (1024 * 1024)
    print(f"\nSaved {out_p} ({len(all_df):,} rows, {all_df['trade_date'].nunique()} days, {sz_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
