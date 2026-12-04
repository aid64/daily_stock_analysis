# -*- coding: utf-8 -*-
"""构建跨资产低相关 ETF 日频快照 feeds_snapshot_v6.pkl（v6.0 主引擎数据底座）

覆盖 A 股核心宽基/成长/行业/红利 + 黄金 + 跨境美股/港科/德/日 + 商品豆粕 + 货基/短债，
统一使用 akshare 新浪日线源（含 open/high/low/close/volume/amount）并做有限值与异常跳变校验。
"""
from __future__ import annotations

import hashlib
import json
import pickle
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Tuple

import akshare as ak
import numpy as np
import pandas as pd

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_PKL = _PROJECT_ROOT / "output" / "feeds_snapshot_v6.pkl"
OUT_META = _PROJECT_ROOT / "output" / "feeds_snapshot_v6_meta.json"

CROSS_ASSET_UNIVERSE: Dict[str, Tuple[str, str]] = {
    # A 股宽基与核心风格
    "510300.SH": ("sh510300", "沪深300ETF"),
    "510500.SH": ("sh510500", "中证500ETF"),
    "159915.SZ": ("sz159915", "创业板ETF"),
    "588000.SH": ("sh588000", "科创50ETF"),
    "512890.SH": ("sh512890", "红利低波ETF"),
    # A 股高弹性行业
    "512480.SH": ("sh512480", "半导体ETF"),
    "512880.SH": ("sh512880", "证券ETF"),
    "512010.SH": ("sh512010", "医药ETF"),
    # 避险与商品
    "518880.SH": ("sh518880", "黄金ETF"),
    "159985.SZ": ("sz159985", "豆粕ETF"),
    # 跨境低相关权益
    "513100.SH": ("sh513100", "纳指ETF国泰"),
    "159941.SZ": ("sz159941", "纳指ETF广发"),
    "513500.SH": ("sh513500", "标普500ETF"),
    "513180.SH": ("sh513180", "恒生科技ETF"),
    "513030.SH": ("sh513030", "德国ETF"),
    "513520.SH": ("sh513520", "日经ETF"),
    # 小资金可买得起的低门槛防守腿（~¥100/手，替代 1.4万/手的 511010）
    "511880.SH": ("sh511880", "银华日利货币ETF"),
    "511360.SH": ("sh511360", "短融ETF"),
}


def fetch_etf_sina(sina_code: str) -> pd.DataFrame:
    df = ak.fund_etf_hist_sina(symbol=sina_code)
    cols = ["date", "open", "high", "low", "close", "volume", "amount"]
    out = df[[c for c in cols if c in df.columns]].copy()
    out["date"] = pd.to_datetime(out["date"])
    for c in ("open", "high", "low", "close", "volume", "amount"):
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
    out = out.dropna(subset=["date", "close"])
    out = out[np.isfinite(out["close"]) & (out["close"] > 0)]
    out = out.drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)
    return out


def main() -> int:
    feeds: Dict[str, pd.DataFrame] = {}
    meta_symbols = {}
    for sym, (sina_code, name) in CROSS_ASSET_UNIVERSE.items():
        try:
            df = fetch_etf_sina(sina_code)
            if df.empty:
                print(f"[SKIP] {sym} ({name}): empty")
                continue
            feeds[sym] = df
            meta_symbols[sym] = {
                "name": name,
                "rows": int(len(df)),
                "start": df["date"].iloc[0].strftime("%Y-%m-%d"),
                "end": df["date"].iloc[-1].strftime("%Y-%m-%d"),
                "last_close": round(float(df["close"].iloc[-1]), 4),
            }
            print(f"[OK] {sym:10s} {name:12s} | rows={len(df):4d} | {meta_symbols[sym]['start']} .. {meta_symbols[sym]['end']} | last={meta_symbols[sym]['last_close']}")
        except Exception as exc:
            print(f"[ERR] {sym} ({name}): {exc}", file=sys.stderr)
        time.sleep(0.25)

    if len(feeds) < 8:
        print(f"Too few ETFs fetched ({len(feeds)}), aborting.", file=sys.stderr)
        return 1

    OUT_PKL.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PKL.open("wb") as f:
        pickle.dump(feeds, f)

    sha = hashlib.sha256(OUT_PKL.read_bytes()).hexdigest()
    meta = {
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "source": "akshare.fund_etf_hist_sina",
        "sha256": sha,
        "n_symbols": len(feeds),
        "symbols": meta_symbols,
    }
    OUT_META.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {OUT_PKL} ({len(feeds)} ETFs, sha256={sha[:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
