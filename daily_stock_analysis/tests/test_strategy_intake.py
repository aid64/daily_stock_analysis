# -*- coding: utf-8 -*-
"""P3 策略准入裁决测试：报告校验 / 数据新鲜度门 / 状态机推进 / autostop 跑输幅度门。

隔离纪律：注册表写盘全部指向 tmp（不动真实 strategies.yaml）。
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from src.services import strategy_intake as si
from src.services.strategy_intake import (
    IntakeResult,
    evaluate_intake,
    process_intake_dir,
    set_registry_status,
    validate_report,
)


def _report(**over):
    base = {
        "schema_version": si.INTAKE_SCHEMA,
        "strategy_id": "etf_momentum_rotation4",
        "pit_end": "2026-09-23",
        "data_as_of": date.today().isoformat(),
        "generated_at": date.today().isoformat() + "T08:00:00",
        "oos_window": "2024-01:2026-09",
        "metrics": {"sharpe": 1.2, "max_dd_pct": 18.0},
        "verdict": "promote",
    }
    base.update(over)
    return base


@pytest.fixture()
def registry(tmp_path: Path) -> Path:
    import yaml
    p = tmp_path / "strategies.yaml"
    data = {"strategies": [
        {"id": "etf_momentum_rotation4", "name": "ETF四资产", "status": "registered"},
        {"id": "cb_ytm_floor", "name": "转债高YTM", "status": "shadow"},
        {"id": "reverse_repo_window", "name": "逆回购", "status": "active"},
    ]}
    p.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return p


class TestValidateReport:
    def test_valid(self):
        ok, reasons = validate_report(_report())
        assert ok and reasons == []

    def test_bad_schema(self):
        ok, reasons = validate_report(_report(schema_version="v999"))
        assert not ok and any("schema_version" in r for r in reasons)

    def test_missing_field(self):
        r = _report()
        del r["metrics"]
        ok, reasons = validate_report(r)
        assert not ok and any("metrics" in r for r in reasons)

    def test_bad_verdict(self):
        ok, reasons = validate_report(_report(verdict="launch"))
        assert not ok and any("verdict" in r for r in reasons)

    def test_non_dict(self):
        ok, reasons = validate_report(["not", "a", "dict"])
        assert not ok


class TestFreshnessGate:
    def test_fresh_promote_succeeds(self, registry):
        res = evaluate_intake(_report(), registry_path=registry, apply=True)
        assert res.action == "promoted"
        assert res.from_status == "registered" and res.to_status == "shadow"
        # 落盘生效
        import yaml
        data = yaml.safe_load(registry.read_text(encoding="utf-8"))
        entry = next(e for e in data["strategies"]
                     if e["id"] == "etf_momentum_rotation4")
        assert entry["status"] == "shadow"

    def test_stale_data_blocks_promote(self, registry):
        stale = (date.today() - timedelta(days=30)).isoformat()
        res = evaluate_intake(_report(data_as_of=stale), registry_path=registry,
                              stale_days_threshold=5, apply=True)
        assert res.action == "rejected"
        assert res.stale_days is not None and res.stale_days > 5
        assert any("新鲜度门" in r for r in res.reasons)
        # 未落盘：状态仍 registered
        import yaml
        data = yaml.safe_load(registry.read_text(encoding="utf-8"))
        entry = next(e for e in data["strategies"]
                     if e["id"] == "etf_momentum_rotation4")
        assert entry["status"] == "registered"

    def test_unparseable_data_as_of_rejected(self, registry):
        res = evaluate_intake(_report(data_as_of="garbage"),
                              registry_path=registry, apply=True)
        assert res.action == "rejected"


class TestPromotionCap:
    """promotion_cap 上限（2026-09-27）：报告声明的推进上限机器化强制。"""

    def test_cap_shadow_blocks_shadow_to_active(self, registry):
        res = evaluate_intake(
            _report(strategy_id="cb_ytm_floor", promotion_cap="shadow"),
            registry_path=registry, apply=True)
        assert res.action == "held" and res.to_status == "shadow"
        assert any("promotion_cap" in r for r in res.reasons)
        import yaml
        data = yaml.safe_load(registry.read_text(encoding="utf-8"))
        entry = next(e for e in data["strategies"] if e["id"] == "cb_ytm_floor")
        assert entry["status"] == "shadow"   # 未落盘推进

    def test_cap_shadow_allows_registered_to_shadow(self, registry):
        res = evaluate_intake(_report(promotion_cap="shadow"),
                              registry_path=registry, apply=True)
        assert res.action == "promoted" and res.to_status == "shadow"

    def test_invalid_cap_fail_closed(self, registry):
        res = evaluate_intake(
            _report(strategy_id="cb_ytm_floor", promotion_cap="yolo"),
            registry_path=registry, apply=True)
        assert res.action == "held"
        assert any("promotion_cap" in r for r in res.reasons)


class TestStateMachine:
    def test_shadow_promotes_to_active(self, registry):
        res = evaluate_intake(_report(strategy_id="cb_ytm_floor"),
                              registry_path=registry, apply=True)
        assert res.to_status == "active"

    def test_active_has_no_promote_path(self, registry):
        res = evaluate_intake(_report(strategy_id="reverse_repo_window"),
                              registry_path=registry, apply=True)
        assert res.action == "held"

    def test_reject_demotes(self, registry):
        res = evaluate_intake(_report(verdict="reject"),
                              registry_path=registry, apply=True)
        assert res.action == "demoted" and res.to_status == "rejected"

    def test_hold_keeps_status(self, registry):
        res = evaluate_intake(_report(verdict="hold"),
                              registry_path=registry, apply=True)
        assert res.action == "held" and res.to_status == "registered"

    def test_unknown_strategy(self, registry):
        res = evaluate_intake(_report(strategy_id="nonexistent"),
                              registry_path=registry, apply=True)
        assert not res.accepted and any("注册表无此策略" in r for r in res.reasons)

    def test_dry_run_does_not_write(self, registry):
        evaluate_intake(_report(), registry_path=registry, apply=False)
        import yaml
        data = yaml.safe_load(registry.read_text(encoding="utf-8"))
        entry = next(e for e in data["strategies"]
                     if e["id"] == "etf_momentum_rotation4")
        assert entry["status"] == "registered"    # 未推进


class TestSetRegistryStatus:
    def test_sets_dormant(self, registry):
        assert set_registry_status("reverse_repo_window", "dormant",
                                   registry_path=registry) is True
        import yaml
        data = yaml.safe_load(registry.read_text(encoding="utf-8"))
        entry = next(e for e in data["strategies"]
                     if e["id"] == "reverse_repo_window")
        assert entry["status"] == "dormant"

    def test_idempotent_no_write(self, registry):
        # 已是 active，设 active 返回 False
        assert set_registry_status("reverse_repo_window", "active",
                                   registry_path=registry) is False

    def test_unknown_strategy_false(self, registry):
        assert set_registry_status("nope", "dormant",
                                   registry_path=registry) is False


class TestProcessIntakeDir:
    def test_batch(self, registry, tmp_path: Path):
        d = tmp_path / "intake"
        d.mkdir()
        (d / "a.json").write_text(json.dumps(_report()), encoding="utf-8")
        (d / "b.json").write_text(
            json.dumps(_report(strategy_id="cb_ytm_floor", verdict="reject")),
            encoding="utf-8")
        (d / "c.json").write_text("{bad json", encoding="utf-8")
        results = process_intake_dir(d, registry_path=registry, apply=True)
        assert len(results) == 3
        actions = {r.strategy_id: r.action for r in results}
        assert actions["etf_momentum_rotation4"] == "promoted"
        assert actions["cb_ytm_floor"] == "demoted"
        assert any(not r.accepted for r in results)   # 坏 JSON

    def test_missing_dir_empty(self, registry, tmp_path: Path):
        assert process_intake_dir(tmp_path / "nope",
                                  registry_path=registry) == []

    def test_settled_verdicts_are_idempotent_even_when_old(self, registry, tmp_path: Path):
        """已达 promotion_cap=shadow 或已 rejected 的策略在后续运行中保持 held，不报伪过期且不重写 YAML。"""
        from datetime import date

        d = tmp_path / "intake_idempotent"
        d.mkdir()
        (d / "a.json").write_text(
            json.dumps(_report(strategy_id="etf_momentum_rotation4",
                               promotion_cap="shadow", data_as_of="2026-12-04")),
            encoding="utf-8",
        )
        (d / "b.json").write_text(
            json.dumps(_report(strategy_id="cb_ytm_floor", verdict="reject",
                               data_as_of="2026-12-04")),
            encoding="utf-8",
        )
        # 第一次：registered->shadow，shadow->rejected
        r1 = process_intake_dir(d, registry_path=registry, apply=True, today=date(2026, 12, 5))
        assert {r.strategy_id: r.action for r in r1} == {
            "etf_momentum_rotation4": "promoted",
            "cb_ytm_floor": "demoted",
        }
        mtime_after_first = registry.stat().st_mtime_ns

        # 30 天后再次执行：全部幂等 held，不得触发过期告警或重复改写 strategies.yaml
        r2 = process_intake_dir(d, registry_path=registry, apply=True, today=date(2027, 1, 15))
        assert {r.strategy_id: r.action for r in r2} == {
            "etf_momentum_rotation4": "held",
            "cb_ytm_floor": "held",
        }
        assert registry.stat().st_mtime_ns == mtime_after_first

    def test_status_updates_preserve_yaml_comments_and_fallback_on_flow_style(self, tmp_path: Path):
        """准入推进与 autostop 写回必须保留 strategies.yaml 头注释、分组注释与行尾注释，且兼容 flow 语法。"""
        import yaml

        commented = (
            "# ============================================================\n"
            "# strategies.yaml — 策略部署注册表（唯一真源）\n"
            "# ============================================================\n"
            "buy_side:\n"
            "  intent: observe  # 默认只读\n"
            "strategies:\n"
            "  # ── 卫星候选 ──\n"
            "  - id: etf_momentum_rotation4\n"
            "    name: ETF四资产\n"
            "    status: registered  # 待准入\n"
            "    evidence: |\n"
            "      多行说明保留\n"
            "  - id: reverse_repo_window\n"
            "    name: 逆回购\n"
            "    status: active\n"
        )
        reg = tmp_path / "strategies.yaml"
        reg.write_text(commented, encoding="utf-8")

        res = evaluate_intake(_report(), registry_path=reg, apply=True)
        assert res.action == "promoted" and res.to_status == "shadow"
        after_promote = reg.read_text(encoding="utf-8")
        assert "# strategies.yaml — 策略部署注册表（唯一真源）" in after_promote
        assert "# ── 卫星候选 ──" in after_promote
        assert "status: shadow  # 待准入" in after_promote
        assert "intent: observe  # 默认只读" in after_promote

        assert set_registry_status("reverse_repo_window", "dormant", registry_path=reg) is True
        after_dormant = reg.read_text(encoding="utf-8")
        assert "# strategies.yaml — 策略部署注册表（唯一真源）" in after_dormant
        parsed = yaml.safe_load(after_dormant)
        by_id = {e["id"]: e["status"] for e in parsed["strategies"]}
        assert by_id == {"etf_momentum_rotation4": "shadow", "reverse_repo_window": "dormant"}

        # Flow-style inline mapping safely falls back to safe_dump
        flow_reg = tmp_path / "flow.yaml"
        flow_reg.write_text("strategies:\n  - {id: etf_momentum_rotation4, status: registered}\n", encoding="utf-8")
        res_flow = evaluate_intake(_report(), registry_path=flow_reg, apply=True)
        assert res_flow.action == "promoted"
        assert yaml.safe_load(flow_reg.read_text(encoding="utf-8"))["strategies"][0]["status"] == "shadow"


class TestAutostopUnderperformMargin:
    def test_within_margin_not_underperforming(self):
        from src.services.strategy_autostop_service import StrategyAutostopService
        # 跑输 0.5% < 1% 幅度门 → 不算跑输
        assert StrategyAutostopService._is_underperforming(9.5, 10.0, 1.0) is False

    def test_beyond_margin_underperforming(self):
        from src.services.strategy_autostop_service import StrategyAutostopService
        # 跑输 2% > 1% → 算跑输
        assert StrategyAutostopService._is_underperforming(8.0, 10.0, 1.0) is True

    def test_missing_returns_not_underperforming(self):
        from src.services.strategy_autostop_service import StrategyAutostopService
        assert StrategyAutostopService._is_underperforming(None, 10.0, 1.0) is False
