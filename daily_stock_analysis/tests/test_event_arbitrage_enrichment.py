# -*- coding: utf-8 -*-
"""事件套利监控（卫星 A）正文要约价提取与腾讯现价富化离线回归测试。"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd

from src.services.event_arbitrage_monitor import (
    EventArbitrageMonitorService,
    _parse_tencent_stock_price,
    _to_tencent_stock_code,
    extract_eastmoney_art_code,
    extract_offer_price_from_body,
)


def test_extract_eastmoney_art_code():
    assert (
        extract_eastmoney_art_code(
            "https://data.eastmoney.com/notices/detail/603213/AN202612081832482962.html"
        )
        == "AN202612081832482962"
    )
    assert extract_eastmoney_art_code("https://example.invalid/no-code") is None


def test_extract_offer_price_from_body_real_share_vs_bond_and_deposit():
    # 1) 真实 603213 镇洋发展现金选择权公告片段：同时含行权价 12.96 与收盘价 14.75，必须只提 12.96
    share_body = (
        "公司本次 A 股异议股东现金选择权行权\n"
        "价格为 12.96 元/股，成功申报行使现金选择权的 A 股异议股东将以 12.96 元/股的行权价格获得现金对价。"
        "2026 年 12 月 3 日，公司股票收盘价为 14.75 元/股。"
    )
    assert extract_offer_price_from_body(share_body) == 12.96

    # 2) 真实镇洋转债回购请求权公告片段（元/张）：严禁误当作每股股票价差（防 +600% 假套利）
    bond_body = (
        "本次行使回购请求权的行权价格为 118.36 元/张，2026 年 12 月 3 日，"
        "本公司发行的镇洋转债收盘价为 134.491 元/张。"
    )
    assert extract_offer_price_from_body(bond_body) is None

    # 3) 真实宇邦新材保证金进度说明：严禁误提 28,709,280 元履约保证金
    deposit_body = "已将人民币 28,709,280 元作为履约保证金存入证券登记结算机构指定的账户。"
    assert extract_offer_price_from_body(deposit_body) is None

    # 4) 全面要约收购标准正文表述
    tender_body = "本次全面要约收购价格确定为人民币 8.50 元/股。"
    assert extract_offer_price_from_body(tender_body) == 8.50


def test_tencent_stock_code_and_price_parser():
    assert _to_tencent_stock_code("603213") == "sh603213"
    assert _to_tencent_stock_code("000899.SZ") == "sz000899"
    assert _to_tencent_stock_code("bad") is None

    assert _parse_tencent_stock_price('v_sh603213="1~镇洋发展~603213~14.75~14.80~14.70";') == 14.75
    assert _parse_tencent_stock_price('v_sh603213="1~镇洋发展~603213~nan~14.80~14.70";') is None
    assert _parse_tencent_stock_price("") is None


def test_run_once_enriches_offer_price_from_body_and_classifies_spread(tmp_path: Path):
    rows = [
        {
            "代码": "603213",
            "名称": "镇洋发展",
            "公告标题": "关于异议股东现金选择权实施的第四次提示性公告",
            "公告类型": "吸收合并现金选择权公告",
            "公告日期": "20261209",
            "网址": "https://data.eastmoney.com/notices/detail/603213/AN202612081832482962.html",
        },
        {
            "代码": "600001",
            "名称": "甲公司",
            "公告标题": "关于要约收购报告书摘要的提示性公告",
            "公告类型": "要约收购",
            "公告日期": "20261209",
            "网址": "https://data.eastmoney.com/notices/detail/600001/AN202612090000000001.html",
        },
    ]
    bodies = {
        rows[0]["网址"]: "本次异议股东现金选择权行权价格为 12.96 元/股，收盘价 14.75 元/股。",
        rows[1]["网址"]: "本次要约收购价格为 10.80 元/股。",
    }
    prices = {"603213": 14.75, "600001": 10.00}
    sent_messages = []

    class _FakeNotifier:
        def send_with_results(self, message, **kw):
            sent_messages.append(message)
            return type("R", (), {"success": True})()

    fake_ak = MagicMock()
    fake_ak.stock_notice_report.return_value = pd.DataFrame(rows)
    state_file = tmp_path / "event_arbitrage_state.json"

    svc = EventArbitrageMonitorService(
        notifier=_FakeNotifier(),
        state_path=state_file,
        now_provider=lambda: date(2026, 12, 9),
        lookback_days=0,
        price_fetcher=lambda code: prices.get(code),
        notice_body_fetcher=lambda url: bodies.get(url),
    )
    with patch.dict("sys.modules", {"akshare": fake_ak}):
        stats = svc.run_once()

    assert stats["notified"] == 2
    assert len(sent_messages) == 1
    assert "市价 14.75 已高于要约价 12.96" in sent_messages[0]
    assert "要约价 10.80 vs 现价 10.00（价差 +8.00%" in sent_messages[0]

    saved = json.loads(state_file.read_text(encoding="utf-8"))
    by_code = {r["code"]: r for r in saved["recent_events"]}
    assert by_code["603213"]["signal_class"] == "speculative"
    assert by_code["603213"]["offer_price"] == 12.96
    assert by_code["603213"]["spread_pct"] == -12.14
    assert by_code["600001"]["signal_class"] == "arbitrage"
    assert by_code["600001"]["spread_pct"] == 8.0


def test_expired_tender_offers_and_internal_or_withdrawn_mergers_are_filtered(tmp_path: Path):
    from src.services.event_arbitrage_monitor import is_noise_announcement_title

    noise_titles = [
        "建研院:关于江苏瀚启投资有限公司要约收购公司股份的清算公告",
        "建研院:关于江苏瀚启投资有限公司要约收购结果暨股票复牌的公告",
        "建研院:关于要约收购期满暨股票停牌的公告",
        "上海亚虹:上海亚虹模具股份有限公司关于上海飞科投资有限公司要约收购期满暨股票停牌的公告",
        "中国石油:中国石油天然气股份有限公司关于吸收合并嘉兴市府南加油站有限责任公司等全资子公司的公告",
        "大智慧:关于撤回湘财股份有限公司换股吸收合并公司并募集配套资金暨关联交易申请事项的自查报告公告",
        "镇洋发展:关于换股吸收合并事项异议股东现金选择权股份清算与交割结果的公告",
        "镇洋发展:关于换股吸收合并事项镇洋转债申报还本付息的第二次提示性公告",
        "*ST东珠:关于收到上海证券交易所终止上市事先告知书的公告",
    ]
    for title in noise_titles:
        assert is_noise_announcement_title(title) is True, title
        assert EventArbitrageMonitorService._match_keyword(title) is None, title

    valid_titles = [
        ("山鹰国际:关于程俊先生要约收购公司股份的第二次提示性公告", "要约收购"),
        ("丽尚国潮:要约收购报告书", "要约收购"),
        ("某公司:关于控股股东全资子公司换股吸收合并本公司的预案", "吸收合并"),
        ("某公司:关于以股东大会决议方式主动终止上市的公告", "终止上市"),
    ]
    for title, expected_kw in valid_titles:
        assert is_noise_announcement_title(title) is False, title
        assert EventArbitrageMonitorService._match_keyword(title) == expected_kw, title

    # 历史缓存中已混入的期满/清算假套利记录在加载与保存状态时自动清洗，保留真在途要约
    state_file = tmp_path / "event_arbitrage_state.json"
    state_file.write_text(
        json.dumps(
            {
                "seen": {"603183:a": "20261217", "600567:b": "20261219"},
                "last_scan_at": "2026-12-19 00:07:37",
                "recent_events": [
                    {
                        "fingerprint": "603183:a",
                        "code": "603183",
                        "name": "建研院",
                        "title": "建研院:关于江苏瀚启投资有限公司要约收购公司股份的清算公告",
                        "notice_date": "20261217",
                        "signal_class": "arbitrage",
                        "spread_pct": 9.59,
                    },
                    {
                        "fingerprint": "600567:b",
                        "code": "600567",
                        "name": "山鹰国际",
                        "title": "山鹰国际:关于程俊先生要约收购公司股份的第二次提示性公告",
                        "notice_date": "20261219",
                        "signal_class": "arbitrage",
                        "spread_pct": 37.21,
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    svc = EventArbitrageMonitorService(
        state_path=state_file,
        now_provider=lambda: date(2026, 12, 19),
    )
    svc._load_state()
    svc._save_state()
    cleaned = json.loads(state_file.read_text(encoding="utf-8"))
    assert [r["code"] for r in cleaned["recent_events"]] == ["600567"]
