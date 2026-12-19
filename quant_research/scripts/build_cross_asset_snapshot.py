# -*- coding: utf-8 -*-
"""构建跨资产低相关 ETF 日频复权快照 feeds_snapshot_v6.pkl（v6.0 主引擎数据底座）

数据源策略：
- 优先使用 Tushare Pro `fund_daily` + `fund_adj`（官方复权因子，彻底消除 512890/513100/512480 等份额拆分造成的伪 -50%~-80% 暴跌），
  输出前复权（最新日与实盘现价严格一致，保留 `raw_close` 与 `adj_factor` 列）日线；
- 无 `TUSHARE_TOKEN` 或单只拉取失败时自动降级至 akshare 新浪日线源。
"""
from __future__ import annotations

import hashlib
import json
import os
import pickle
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Dict, Optional, Tuple

import akshare as ak
import numpy as np
import pandas as pd

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _PROJECT_ROOT.parent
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
    # 小资金可买得起的低门槛防守腿（511220 城投债 ~¥1,036/手；511880/511360 ~¥10,100–¥11,400/手）
    "511220.SH": ("sh511220", "城投债ETF"),
    "511880.SH": ("sh511880", "银华日利货币ETF"),
    "511360.SH": ("sh511360", "短融ETF"),
}


_CN_NO_PROXY_HOSTS = ("api.waditu.com", ".waditu.com", "qt.gtimg.cn")


def _ensure_cn_api_no_proxy() -> None:
    """为 Tushare/腾讯直连域名补充 NO_PROXY，防止本地系统代理停服（WinError 10061）阻断国内接口。"""
    raw = ",".join(filter(None, (os.environ.get("NO_PROXY", ""), os.environ.get("no_proxy", ""))))
    cur = []
    seen = set()
    for part in [*raw.split(","), *_CN_NO_PROXY_HOSTS]:
        p = part.strip()
        if p and p.lower() not in seen:
            cur.append(p)
            seen.add(p.lower())
    merged = ",".join(cur)
    os.environ["NO_PROXY"] = merged
    if os.name != "nt":
        os.environ["no_proxy"] = merged


def _load_tushare_token() -> Optional[str]:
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
    return None


def _iter_year_chunks(start_date: str, end_date: str, span_years: int = 4) -> list[Tuple[str, str]]:
    """按固定年宽（默认 4 年，约 ~980 交易日 < Tushare 2,000 行上限）动态切分日期区间，杜绝 2028+ 静默截断。"""
    s_yr = int(start_date[:4])
    e_yr = int(end_date[:4])
    step = max(1, int(span_years))
    chunks: list[Tuple[str, str]] = []
    cur = s_yr
    while cur <= e_yr:
        nxt = min(e_yr, cur + step - 1)
        c_start = start_date if cur == s_yr else f"{cur}0101"
        c_end = end_date if nxt == e_yr else f"{nxt}1231"
        if c_start <= c_end:
            chunks.append((c_start, c_end))
        cur = nxt + 1
    return chunks


def fetch_etf_tushare_qfq(pro, ts_code: str, start_date: str = "20150101") -> pd.DataFrame:
    """使用 Tushare fund_daily + fund_adj 构建无拆分畸变的前复权 ETF 日线。"""
    end_d = date.today().strftime("%Y%m%d")
    # Tushare 单次 fund_daily 上限约 2000 行，按动态 4 年分片拉取（每片 <= ~1000 交易日），永久防截断
    chunks_d = []
    chunks_a = []
    for s_d, e_d in _iter_year_chunks(start_date, end_d, span_years=4):
        fd = pro.fund_daily(ts_code=ts_code, start_date=s_d, end_date=e_d)
        fa = pro.fund_adj(ts_code=ts_code, start_date=s_d, end_date=e_d)
        if fd is not None and not fd.empty:
            chunks_d.append(fd)
        if fa is not None and not fa.empty:
            chunks_a.append(fa)
        time.sleep(0.15)
    if not chunks_d or not chunks_a:
        return pd.DataFrame()
    df_d = pd.concat(chunks_d, ignore_index=True).drop_duplicates("trade_date", keep="last")
    df_a = pd.concat(chunks_a, ignore_index=True).drop_duplicates("trade_date", keep="last")
    m = df_d.merge(df_a[["trade_date", "adj_factor"]], on="trade_date", how="inner")
    m["date"] = pd.to_datetime(m["trade_date"])
    m = m.sort_values("date").reset_index(drop=True)
    for c in ("open", "high", "low", "close", "vol", "amount", "adj_factor"):
        if c in m.columns:
            m[c] = pd.to_numeric(m[c], errors="coerce")
    m = m.dropna(subset=["date", "close", "adj_factor"])
    m = m[np.isfinite(m["close"]) & (m["close"] > 0) & np.isfinite(m["adj_factor"]) & (m["adj_factor"] > 0)]
    if m.empty:
        return pd.DataFrame()

    latest_adj = float(m["adj_factor"].iloc[-1])
    scale = m["adj_factor"] / latest_adj
    out = pd.DataFrame({
        "date": m["date"],
        "open": m["open"] * scale,
        "high": m["high"] * scale,
        "low": m["low"] * scale,
        "close": m["close"] * scale,
        "raw_close": m["close"],
        "adj_factor": m["adj_factor"],
        "volume": m["vol"] * 100.0 if "vol" in m.columns else np.nan,
        "amount": m["amount"] * 1000.0 if "amount" in m.columns else np.nan,
    })
    return out.reset_index(drop=True)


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
    _ensure_cn_api_no_proxy()
    tok = _load_tushare_token()
    pro = None
    if tok:
        try:
            import tushare as ts
            pro = ts.pro_api(tok)
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] Tushare 初始化失败，降级新浪源: {exc}", file=sys.stderr)

    # 预加载现有复权快照作为兜底缓存，防止 Tushare 瞬时限流时静默降级为未复权新浪源导致伪拆分跳变
    existing_feeds: Dict[str, pd.DataFrame] = {}
    if OUT_PKL.exists():
        try:
            with OUT_PKL.open("rb") as f:
                loaded = pickle.load(f)
            if isinstance(loaded, dict):
                existing_feeds = loaded
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] 读取旧快照失败（将全新构建）: {exc}", file=sys.stderr)

    feeds: Dict[str, pd.DataFrame] = {}
    meta_symbols = {}
    src_counts = {"tushare_qfq": 0, "cached_qfq": 0, "sina_raw": 0}
    for sym, (sina_code, name) in CROSS_ASSET_UNIVERSE.items():
        df = pd.DataFrame()
        used_src = "sina_raw"
        if pro is not None:
            for attempt in range(2):
                try:
                    df = fetch_etf_tushare_qfq(pro, sym)
                    if not df.empty:
                        used_src = "tushare_qfq"
                        break
                except Exception as exc:  # noqa: BLE001
                    if attempt == 0:
                        time.sleep(1.0)
                    else:
                        print(f"[WARN] Tushare {sym} 重试仍失败: {exc}", file=sys.stderr)
        if df.empty and sym in existing_feeds and isinstance(existing_feeds[sym], pd.DataFrame) and not existing_feeds[sym].empty:
            prev_df = existing_feeds[sym]
            if "adj_factor" in prev_df.columns:
                df = prev_df
                used_src = "cached_qfq"
                print(f"[KEEP] {sym} ({name}): 保留现有复权缓存（避免降级未复权源）", file=sys.stderr)
        if df.empty:
            try:
                df = fetch_etf_sina(sina_code)
                used_src = "sina_raw"
            except Exception as exc:  # noqa: BLE001
                print(f"[ERR] {sym} ({name}): {exc}", file=sys.stderr)
                continue
        if df.empty:
            print(f"[SKIP] {sym} ({name}): empty")
            continue
        feeds[sym] = df
        src_counts[used_src] += 1
        meta_symbols[sym] = {
            "name": name,
            "source": used_src,
            "rows": int(len(df)),
            "start": df["date"].iloc[0].strftime("%Y-%m-%d"),
            "end": df["date"].iloc[-1].strftime("%Y-%m-%d"),
            "last_close": round(float(df["close"].iloc[-1]), 4),
        }
        print(
            f"[OK] {sym:10s} {name:12s} | {used_src:11s} | rows={len(df):4d} | "
            f"{meta_symbols[sym]['start']} .. {meta_symbols[sym]['end']} | last={meta_symbols[sym]['last_close']}"
        )
        time.sleep(0.1)

    if len(feeds) < 8:
        print(f"Too few ETFs fetched ({len(feeds)}), aborting.", file=sys.stderr)
        return 1

    OUT_PKL.parent.mkdir(parents=True, exist_ok=True)
    tmp_pkl = OUT_PKL.with_suffix(".pkl.tmp")
    with tmp_pkl.open("wb") as f:
        pickle.dump(feeds, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp_pkl, OUT_PKL)

    sha = hashlib.sha256(OUT_PKL.read_bytes()).hexdigest()
    meta = {
        "built_at": datetime.now().isoformat(timespec="seconds"),
        "source": (
            "tushare.fund_daily+fund_adj(qfq)"
            if (src_counts["tushare_qfq"] or src_counts["cached_qfq"])
            else "akshare.fund_etf_hist_sina"
        ),
        "source_counts": src_counts,
        "sha256": sha,
        "n_symbols": len(feeds),
        "symbols": meta_symbols,
    }
    tmp_meta = OUT_META.with_suffix(".json.tmp")
    tmp_meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_meta, OUT_META)
    print(f"\nSaved {OUT_PKL} ({len(feeds)} ETFs, sources={src_counts}, sha256={sha[:16]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
