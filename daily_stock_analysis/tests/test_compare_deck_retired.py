# -*- coding: utf-8 -*-
"""验证对比盘 _control.retired_slots 退役槽位跳过逻辑（不拉数据、不调仓、不阻塞注册表收敛）。"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "compare_deck_runner.py"


def _load_runner():
    spec = importlib.util.spec_from_file_location("compare_deck_runner_retired_test", _SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_subtask_registry_skips_retired_slots_and_converges_to_all():
    mod = _load_runner()
    called: list[str] = []
    led = {
        "_control": {"retired_slots": ["H_MWU_CB融合", "N_技术形态对照"]},
        "strategies": {
            "A_动量": {"holds": [], "cash": 12411.0},
            "H_MWU_CB融合": {"holds": [], "cash": 12411.0},
            "N_技术形态对照": {"holds": [], "cash": 12411.0},
        },
    }
    ctrl = led["_control"]
    tasks = [
        ("momentum", ("A_动量",), lambda: (called.append("momentum") or ["A ok"])),
        ("mwu_cb", ("H_MWU_CB融合",), lambda: (called.append("mwu_cb") or ["H ok"])),
        ("sequoia", ("N_技术形态对照",), lambda: (called.append("sequoia") or ["N ok"])),
    ]
    msgs = mod._subtask_registry_pass(
        led, ctrl, "rebalance_done", "2026-12", tasks,
        tag="月度", fills_ok=True, defer_labels=("mwu_cb",),
    )
    assert called == ["momentum"]
    assert msgs == ["A ok"]
    assert ctrl["rebalance_done"]["2026-12"] == "all"


def test_north_rebalance_and_e2_gate_skip_when_retired():
    mod = _load_runner()
    led = {
        "_control": {"retired_slots": ["L_北向择时", "E_可转债双低"]},
        "strategies": {
            "L_北向择时": {"holds": [], "cash": 12411.0},
            "E_可转债双低": {"holds": [], "cash": 12411.0},
        },
    }
    assert mod.north_rebalance(led, {}, dry=True) == []
    assert mod.e2_gate(led, {}, dry=True) == []
    assert mod.e_take_profit_pass(led, {}, dry=True) == []


def test_slot_prices_missing_quotes_and_risk_round_skip_retired_slots(monkeypatch):
    mod = _load_runner()
    fetched: list[str] = []
    monkeypatch.setattr(mod, "realtime_quotes", lambda codes: (fetched.extend(codes), {c: {"price": 1.5} for c in codes})[1])
    monkeypatch.setattr(mod, "_fill_cb_prices", lambda q, codes: q)
    monkeypatch.setattr(mod, "tencent_quotes", lambda _codes: (_ for _ in ()).throw(AssertionError("retired F/E must not call tencent_quotes")))

    led = {
        "_control": {"retired_slots": ["F_小市值20", "F2_小市值5只神帖对照", "E_可转债双低"]},
        "strategies": {
            "A_动量": {"holds": [{"symbol": "510300.SH", "qty": 100}], "cash": 1000.0},
            "F_小市值20": {"holds": [{"symbol": "000001.SZ", "qty": 100}], "cash": 1000.0},
            "F2_小市值5只神帖对照": {"holds": [{"symbol": "000002.SZ", "qty": 100}], "cash": 1000.0},
            "E_可转债双低": {"holds": [{"symbol": "113062.SH", "qty": 10}], "cash": 1000.0},
        },
    }
    px = mod.slot_prices(led)
    assert fetched == ["510300.SH"]
    assert list(px.keys()) == ["510300.SH"]
    assert mod._missing_hold_quotes(led, {}) == ["510300.SH"]
    assert mod.risk_round(led, px, dry=True) == []
