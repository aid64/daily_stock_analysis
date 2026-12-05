# -*- coding: utf-8 -*-
"""真实生产代码回归测试：替代 10 个零生产导入的镜像测试 + 验证 v6_lab 服务/Bot/API 与 simulation_ledger 路径修复。"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from api.v1.endpoints.assistant import get_v6_lab
from bot.commands import ALL_COMMANDS, V6LabCommand
from bot.models import BotMessage, ChatType
from src.config import parse_env_float
from src.agent.disagreement import _safe_confidence
from src.services.simulation_ledger import _ROOT as SIM_REPO_ROOT, load_fees
from src.services.v6_lab_service import load_v6_lab_snapshot, render_v6_lab_text


class TestRealProductionNumericGuards:
    @pytest.mark.parametrize("raw", ["inf", "-inf", "nan", "abc", ""])
    def test_parse_env_float_rejects_non_finite(self, raw: str):
        assert parse_env_float(raw, default=3.5, field_name="TEST_FIELD", minimum=1.0, maximum=10.0) == 3.5

    @pytest.mark.parametrize("bad", [float("inf"), float("-inf"), float("nan"), None, "nan"])
    def test_disagreement_safe_confidence_rejects_non_finite(self, bad):
        val = _safe_confidence(bad)
        assert 0.0 <= val <= 1.0
        assert val != 1.0  # 不能把 inf/nan 洗成最高置信度 1.0


class TestSimulationLedgerRootFix:
    def test_simulation_ledger_resolves_real_repo_mandate(self):
        assert (SIM_REPO_ROOT / "mandate.yaml").exists()
        fees = load_fees()
        assert fees["min_commission"] >= 5.0
        assert fees["commission"] > 0


class TestV6LabServiceBotAndApi:
    def test_v6_lab_snapshot_and_text_render(self, tmp_path: Path):
        ledger_p = tmp_path / "v6_paper_ledger.json"
        b1_p = tmp_path / "b1.json"
        c_p = tmp_path / "c.json"
        cmp_p = tmp_path / "cmp.json"

        ledger_p.write_text(json.dumps({
            "start_date": "2026-12-04",
            "initial_capital": 13000.0,
            "sleeves": {
                "B1_跨资产ETF_VolAdj": {
                    "cash": 200.0, "equity_peak": 13000.0, "total_fees": 5.0,
                    "trades": [{}], "positions": {"159985.SZ": {"shares": 5800}},
                },
                "C_主板真高股息9M_Top2": {
                    "cash": 300.0, "equity_peak": 13000.0, "total_fees": 10.0,
                    "trades": [{}, {}], "positions": {"601838.SH": {"shares": 300}},
                },
                "BENCH_红利低波512890": {
                    "cash": 40.0, "equity_peak": 13000.0, "total_fees": 5.0,
                    "trades": [{}], "positions": {"512890.SH": {"shares": 10400}},
                },
            },
            "marks": [
                {
                    "date": "2026-12-04",
                    "nav": {
                        "B1_跨资产ETF_VolAdj": 14300.0,
                        "C_主板真高股息9M_Top2": 13000.0,
                        "BENCH_红利低波512890": 13000.0,
                    },
                }
            ],
        }), encoding="utf-8")
        b1_p.write_text(json.dumps({
            "data_as_of": "2026-12-04", "selected": ["159985.SZ"],
            "blocked_high_premium": [{"symbol": "513100.SH", "premium_pct": 15.9}],
        }), encoding="utf-8")
        c_p.write_text(json.dumps({
            "rebalance_ym": "202612",
            "selected_details": [{"symbol": "601838.SH", "name": "成都银行", "dv_ttm_pct": 6.75}],
        }), encoding="utf-8")
        cmp_p.write_text(json.dumps({
            "dsr_n_trials": 17,
            "strategies": {
                "方向B1: 跨资产ETF(Score/Vol Top1)": {"cagr_pct": 26.23, "mdd_pct": -15.45, "sharpe": 1.11, "dsr_prob": 0.922},
            },
        }), encoding="utf-8")

        snap = load_v6_lab_snapshot(
            paper_ledger_path=ledger_p,
            b1_signal_path=b1_p,
            c_signal_path=c_p,
            direction_cmp_path=cmp_p,
        )
        assert snap["paper_tracking"]["trading_days"] == 1
        # B1 +10%、C +0% → 50/50 合成双引擎应精确等于 +5.00%（¥13,650.00）
        d_row = next(s for s in snap["paper_tracking"]["sleeves"] if s["name"] == "D_50_50_双引擎(合成)")
        assert d_row["nav"] == 13650.0
        assert d_row["return_pct"] == 5.0
        text = render_v6_lab_text(snap)
        assert "B1_跨资产ETF_VolAdj" in text
        assert "D_50_50_双引擎(合成)" in text
        assert "成都银行" in text
        assert "159985.SZ" in text
        assert "26.2%" in text

    def test_v6_lab_command_registered_and_api_returns_dict(self):
        assert V6LabCommand in ALL_COMMANDS
        cmd = V6LabCommand()
        msg = BotMessage(
            platform="feishu",
            message_id="m1",
            user_id="u1",
            user_name="tester",
            chat_id="c1",
            chat_type=ChatType.PRIVATE,
            content="/v6验证",
            raw_content="/v6验证",
        )
        resp = cmd.execute(msg, [])
        assert "v6.0 策略验证实验室" in resp.text
        api_out = asyncio.run(get_v6_lab())
        assert isinstance(api_out, dict)
        assert {"paper_tracking", "b1_signal", "c_signal", "direction_comparison", "walk_forward_audit"} <= set(api_out.keys())

    def test_v6_lab_fastapi_route_http_200(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from api.v1.endpoints.assistant import router as assistant_router

        app = FastAPI()
        app.include_router(assistant_router, prefix="/api/v1/assistant")
        client = TestClient(app)
        resp = client.get("/api/v1/assistant/v6-lab")
        assert resp.status_code == 200
        body = resp.json()
        assert {"paper_tracking", "b1_signal", "c_signal", "direction_comparison", "walk_forward_audit"} <= set(body.keys())
