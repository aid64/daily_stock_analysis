# -*- coding: utf-8 -*-
"""Tushare Pro 统一防静默截断分页工具

实测（2026-12-19）Tushare Pro 多项核心接口存在不同且静默的单页行数上限：
- `stk_holdernumber`: 5,500 行（全市场单季 6,400+ 行，不翻页截丢 ~14%）
- `cashflow_vip`: 6,400 行（全市场单年 9,300+ 行，不翻页截丢 ~31%、近 1,900 只个股！）
- `balancesheet_vip`: 7,000 行（历史单年 10,800+ 行，不翻页截丢 ~36%）
- `income_vip`: 9,000 行（历史单年 10,900+ 行，不翻页截丢 ~18%）
- `namechange`: 10,000 行（全历史 14,297 行，不翻页截丢 ~30%）

本模块统一使用显式 `limit=page_size` + `offset=0, page_size, 2*page_size, ...` 自动翻页直至返回行数
`< page_size`（或空表），并内置有限次退避重试，彻底根除不同接口各自硬上限导致的静默截断。
"""
from __future__ import annotations

import logging
import time
from typing import Any, Callable, List

import pandas as pd

logger = logging.getLogger(__name__)

DEFAULT_PAGE_SIZE = 5000


def call_with_retry(
    fn: Callable[..., Any],
    *args: Any,
    attempts: int = 4,
    sleep_s: float = 0.14,
    backoff_s: float = 1.5,
    **kwargs: Any,
) -> Any:
    """对单次 Tushare 接口调用执行有限次退避重试。"""
    last_exc: Exception | None = None
    for i in range(max(1, attempts)):
        try:
            res = fn(*args, **kwargs)
            if sleep_s > 0:
                time.sleep(sleep_s)
            return res
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if i + 1 < attempts:
                time.sleep(backoff_s * (i + 1))
    assert last_exc is not None
    raise last_exc


def fetch_tushare_paginated(
    fn: Callable[..., pd.DataFrame],
    *,
    page_size: int = DEFAULT_PAGE_SIZE,
    max_pages: int = 20,
    attempts: int = 4,
    sleep_s: float = 0.14,
    backoff_s: float = 1.5,
    **kwargs: Any,
) -> pd.DataFrame:
    """自动按 `limit=page_size` + `offset` 翻页拉取全量 Tushare 表，杜绝静默行数截断。"""
    size = max(1, int(page_size))
    pages: List[pd.DataFrame] = []
    offset = 0
    for page_idx in range(max(1, int(max_pages))):
        call_kw = dict(kwargs)
        call_kw["limit"] = size
        call_kw["offset"] = offset
        chunk = call_with_retry(
            fn,
            attempts=attempts,
            sleep_s=sleep_s,
            backoff_s=backoff_s,
            **call_kw,
        )
        if chunk is None or chunk.empty:
            break
        pages.append(chunk)
        if len(chunk) < size:
            break
        offset += size
        if page_idx + 1 >= max_pages:
            logger.warning(
                "[tushare_pagination] 达到最大页数上限 max_pages=%d (rows=%d)，可能仍有未取尽数据",
                max_pages,
                sum(len(p) for p in pages),
            )
    if not pages:
        return pd.DataFrame()
    if len(pages) == 1:
        return pages[0].reset_index(drop=True)
    return pd.concat(pages, ignore_index=True)
