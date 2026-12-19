# -*- coding: utf-8 -*-
"""构建 2017–2026 全市场主板股东户数 PIT 快照 holder_pit_snapshot.pkl

严格遵循 Point-in-Time（PIT）原则与零静默截断策略：
- 按公告日窗口（`start_date`..`end_date`）自适应二分拉取 `pro.stk_holdernumber`，
  若单日峰值命中 5,400 行阈值则自动叠加 `offset` 翻页，100% 杜绝 Tushare 5,500 行单页截断；
- 完整保留 `ts_code`、`ann_date`、`end_date`、`holder_num`，供季报同比/环比及旬度筹码集中度严格按 `ann_date <= signal_date` 回测；
- 采用 `.tmp` + `os.replace` 原子落盘。
"""
from __future__ import annotations

import argparse
import os
import pickle
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, List

import pandas as pd

_QUANT_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _QUANT_ROOT.parent
if str(_QUANT_ROOT) not in sys.path:
    sys.path.insert(0, str(_QUANT_ROOT))

from quant_research.backtest.high_dividend_momentum import is_main_board  # noqa: E402

DEFAULT_OUT = _QUANT_ROOT / "output" / "holder_pit_snapshot.pkl"
_CN_NO_PROXY_HOSTS = ("api.waditu.com", ".waditu.com", "qt.gtimg.cn")
_PAGE_LIMIT = 5500
_BISECT_THRESHOLD = 5400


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


def _call_with_retry(fn: Callable, *args, retries: int = 4, sleep_s: float = 0.14, **kwargs):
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


def fetch_stk_holdernumber_pit(pro, start_d: date, end_d: date, *, step_days: int = 60) -> pd.DataFrame:
    """自适应日期二分 + 单日超限 offset 翻页拉取 stk_holdernumber，确保零截断。"""
    frames: List[pd.DataFrame] = []
    fields = "ts_code,ann_date,end_date,holder_num"

    def _pull(a: date, b: date) -> None:
        s_str, e_str = a.strftime("%Y%m%d"), b.strftime("%Y%m%d")
        df = _call_with_retry(pro.stk_holdernumber, start_date=s_str, end_date=e_str, fields=fields)
        if df is None or df.empty:
            return
        if len(df) >= _BISECT_THRESHOLD:
            if a < b:
                mid = a + timedelta(days=(b - a).days // 2)
                _pull(a, mid)
                _pull(mid + timedelta(days=1), b)
                return
            # 单日行数已达上限：继续按 offset 翻页直至取尽
            frames.append(df)
            offset = _PAGE_LIMIT
            for _ in range(8):
                extra = _call_with_retry(
                    pro.stk_holdernumber,
                    start_date=s_str,
                    end_date=e_str,
                    offset=offset,
                    fields=fields,
                )
                if extra is None or extra.empty:
                    break
                frames.append(extra)
                if len(extra) < _PAGE_LIMIT:
                    break
                offset += _PAGE_LIMIT
            return
        frames.append(df)

    cur = start_d
    while cur <= end_d:
        nxt = min(end_d, cur + timedelta(days=step_days - 1))
        _pull(cur, nxt)
        cur = nxt + timedelta(days=1)

    if not frames:
        return pd.DataFrame(columns=["ts_code", "ann_date", "end_date", "holder_num"])
    out = pd.concat(frames, ignore_index=True)
    out = out[out["ts_code"].astype(str).map(is_main_board)].copy()
    out["ann_date"] = out["ann_date"].fillna("").astype(str)
    out["end_date"] = out["end_date"].fillna("").astype(str)
    out["holder_num"] = pd.to_numeric(out["holder_num"], errors="coerce")
    out = out.dropna(subset=["holder_num"])
    out = out[(out["holder_num"] > 0) & (out["ann_date"].str.len() == 8) & (out["end_date"].str.len() == 8)]
    out = out.sort_values(["ts_code", "end_date", "ann_date"], kind="stable")
    out = out.drop_duplicates(subset=["ts_code", "end_date", "ann_date"], keep="last").reset_index(drop=True)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="构建 2017–2026 主板股东户数 PIT 快照")
    ap.add_argument("--start-year", type=int, default=2017)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)

    _ensure_cn_api_no_proxy()
    import tushare as ts

    pro = ts.pro_api(_load_tushare_token())
    start_d = date(args.start_year, 1, 1)
    end_d = date.today()
    print(f"拉取主板 stk_holdernumber PIT 明细 ({start_d} → {end_d})...")
    df = fetch_stk_holdernumber_pit(pro, start_d, end_d)
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "start_date": start_d.strftime("%Y%m%d"),
        "end_date": end_d.strftime("%Y%m%d"),
        "rows": int(len(df)),
        "distinct_symbols": int(df["ts_code"].nunique()) if not df.empty else 0,
        "stk_holdernumber": df,
    }
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_p = out_p.with_name(out_p.name + ".tmp")
    with tmp_p.open("wb") as fh:
        pickle.dump(payload, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp_p, out_p)
    print(f"已输出 {out_p}（共 {len(df):,} 行，覆盖 {payload['distinct_symbols']} 只主板股票）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
