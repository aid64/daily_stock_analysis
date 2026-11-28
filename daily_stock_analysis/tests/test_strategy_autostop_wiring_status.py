"""
Two guards for the strategy-autostop wiring status.

1. Its notification route type must be registered.

   strategy_autostop_service.py sends with route_type="strategy_autostop", but the
   route table did not contain that key, so every send fell through to the unknown
   route fallback: a WARNING plus delivery to ALL configured channels. With one
   channel configured this is invisible; add a second and auto-stop notifications
   would ignore NOTIFICATION_*_CHANNELS entirely. Same shape as the
   strategy_compare gap fixed earlier.

2. The documentation must keep saying it is not wired.

   docs/strategy-catalog.md lists strategy_autostop under
   "已建·未接线清单" with "no pipeline call site, no runtime data source". That is
   accurate: nothing in src/, api/, bot/ or scripts/ calls evaluate() on a
   schedule, and the state table contains only test_ rows. The risk is not the
   gap itself - it is documented - but a future edit quietly describing the
   feature as active, or wiring it without updating the catalogue.
"""

from __future__ import annotations

from pathlib import Path

from src.notification_routing import NOTIFICATION_ROUTE_CONFIGS

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_autostop_route_is_registered() -> None:
    assert "strategy_autostop" in NOTIFICATION_ROUTE_CONFIGS
    cfg = NOTIFICATION_ROUTE_CONFIGS["strategy_autostop"]
    assert cfg["env_key"] == "NOTIFICATION_STRATEGY_AUTOSTOP_CHANNELS"
    assert cfg["config_attr"] == "notification_strategy_autostop_channels"


def test_autostop_route_reaches_config() -> None:
    from src.config import Config

    cfg = Config()
    assert hasattr(cfg, "notification_strategy_autostop_channels")
    assert isinstance(cfg.notification_strategy_autostop_channels, list)


def test_service_route_type_matches_registry() -> None:
    # The service hardcodes the route type; if someone renames one side the
    # notification silently degrades to the unknown-route fallback again.
    source = (REPO_ROOT / "src" / "services" / "strategy_autostop_service.py").read_text(
        encoding="utf-8"
    )
    assert 'route_type="strategy_autostop"' in source
    assert "strategy_autostop" in NOTIFICATION_ROUTE_CONFIGS


def test_catalogue_still_marks_autostop_as_not_wired() -> None:
    doc = (REPO_ROOT / "docs" / "strategy-catalog.md").read_text(encoding="utf-8")
    assert "已建·未接线清单" in doc
    # The row that documents this component must still be there.
    assert "strategy_autostop" in doc
    assert "无管线调用点" in doc


def test_no_scheduler_calls_autostop_evaluate() -> None:
    # If this starts failing because someone DID wire it, that is good news -
    # update strategy-catalog.md and this test together.
    watched = [
        REPO_ROOT / "src" / "scheduler.py",
        REPO_ROOT / "src" / "services" / "runtime_scheduler.py",
        REPO_ROOT / "src" / "core" / "pipeline.py",
    ]
    offenders = []
    for path in watched:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        if "strategy_autostop" in text or "autostop.evaluate" in text:
            offenders.append(path.name)
    assert not offenders, (
        "autostop now appears in " + repr(offenders) +
        "; if it is genuinely wired, update docs/strategy-catalog.md"
        " 已建·未接线清单 and remove this assertion."
    )
