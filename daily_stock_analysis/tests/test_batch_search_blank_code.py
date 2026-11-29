"""
batch_search must not silently collapse stocks that have no code.

The loop read stock.get("code", "") and keyed results by it. Measured with three
entries - one with an empty code, one real code, one missing the field - the dict
came back with two keys: the empty string and 600519. Both blank entries landed on
"" and the later one overwrote the earlier, so a result disappeared with no
warning. The blank entry also ran a real search first, spending quota on a query
with no stock in it.

Blanks are now skipped with a warning naming the position and the count, so the
caller can tell "searched and found nothing" from "never searched".
"""

from __future__ import annotations

import logging

import pytest

from src.search_service import SearchService, SearchResponse


class _Recorder:
    """Stands in for search_stock_news and records every call."""

    def __init__(self) -> None:
        self.calls = []

    def __call__(self, code, name, max_results=5, **kwargs):
        self.calls.append((code, name))
        return SearchResponse(
            query=f"{name} {code}", results=[], provider="test", success=True,
        )


@pytest.fixture
def service():
    svc = SearchService.__new__(SearchService)
    svc.search_stock_news = _Recorder()
    return svc


def test_empty_code_is_skipped(service) -> None:
    service.batch_search(
        [{"code": "", "name": "空代码"}, {"code": "600519", "name": "茅台"}],
        max_results_per_stock=1, delay_between=0,
    )
    codes = [c for c, _ in service.search_stock_news.calls]
    assert codes == ["600519"], f"blank code still searched: {codes}"


def test_missing_code_field_is_skipped(service) -> None:
    service.batch_search(
        [{"name": "没有code字段"}, {"code": "600519", "name": "茅台"}],
        max_results_per_stock=1, delay_between=0,
    )
    codes = [c for c, _ in service.search_stock_news.calls]
    assert codes == ["600519"]


def test_whitespace_code_is_skipped(service) -> None:
    service.batch_search(
        [{"code": "   ", "name": "空白"}, {"code": "600519", "name": "茅台"}],
        max_results_per_stock=1, delay_between=0,
    )
    codes = [c for c, _ in service.search_stock_news.calls]
    assert codes == ["600519"]


def test_two_blank_entries_no_longer_collide(service) -> None:
    """The regression: both blanks mapped to "" and one result vanished."""
    out = service.batch_search(
        [
            {"code": "", "name": "空代码"},
            {"code": "600519", "name": "茅台"},
            {"name": "没有code字段"},
        ],
        max_results_per_stock=1, delay_between=0,
    )
    assert list(out.keys()) == ["600519"]


def test_skips_are_logged(service, caplog) -> None:
    with caplog.at_level(logging.WARNING):
        service.batch_search(
            [{"code": "", "name": "空代码"}, {"code": "600519", "name": "茅台"}],
            max_results_per_stock=1, delay_between=0,
        )
    text = caplog.text
    assert "跳过" in text
    assert "1 条" in text or "共跳过 1" in text


def test_normal_batch_still_works(service) -> None:
    out = service.batch_search(
        [{"code": "600519", "name": "茅台"}, {"code": "000001", "name": "平安"}],
        max_results_per_stock=1, delay_between=0,
    )
    assert list(out.keys()) == ["600519", "000001"]
    assert all(r.success for r in out.values())
