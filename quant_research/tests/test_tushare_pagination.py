# -*- coding: utf-8 -*-
"""Tushare 统一防截断分页器离线单元测试"""
from __future__ import annotations

import pandas as pd

from quant_research.core.tushare_pagination import fetch_tushare_paginated


def test_fetch_tushare_paginated_collects_multiple_pages_without_truncation():
    calls = []

    def _fake_api(**kwargs):
        calls.append(dict(kwargs))
        limit = kwargs["limit"]
        offset = kwargs["offset"]
        total = 11
        if offset >= total:
            return pd.DataFrame()
        end = min(total, offset + limit)
        return pd.DataFrame({"ts_code": [f"{i:06d}.SZ" for i in range(offset, end)]})

    df = fetch_tushare_paginated(_fake_api, page_size=5, sleep_s=0.0, period="20251231")
    assert len(df) == 11
    assert [c["offset"] for c in calls] == [0, 5, 10]
    assert all(c["limit"] == 5 and c["period"] == "20251231" for c in calls)


def test_fetch_tushare_paginated_retries_transient_error_and_handles_empty():
    state = {"tries": 0}

    def _flaky_api(**kwargs):
        state["tries"] += 1
        if state["tries"] == 1:
            raise RuntimeError("rate limit")
        if kwargs["offset"] == 0:
            return pd.DataFrame({"ts_code": ["000001.SZ", "600000.SH"]})
        return pd.DataFrame()

    df = fetch_tushare_paginated(_flaky_api, page_size=5, attempts=3, sleep_s=0.0, backoff_s=0.0)
    assert state["tries"] == 2
    assert list(df["ts_code"]) == ["000001.SZ", "600000.SH"]

    empty = fetch_tushare_paginated(lambda **kw: pd.DataFrame(), page_size=5, sleep_s=0.0)
    assert empty.empty


def test_build_cross_asset_iter_year_chunks_prevents_2028_truncation():
    import importlib.util
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "build_cross_asset_snapshot.py"
    spec = importlib.util.spec_from_file_location("build_cross_asset_snapshot_chunks_test", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    chunks = mod._iter_year_chunks("20150101", "20301231", span_years=4)
    assert chunks == [
        ("20150101", "20181231"),
        ("20190101", "20221231"),
        ("20230101", "20261231"),
        ("20270101", "20301231"),
    ]
    assert mod._iter_year_chunks("20260115", "20270104", span_years=4) == [("20260115", "20270104")]
