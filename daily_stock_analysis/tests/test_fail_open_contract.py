"""
Fail-open sites must stay documented and must stay fail-open.

Several guards deliberately return True when their dependency is unavailable: the
trading calendar, the rule ledger, the strategy engine day check, process-liveness
probes. That is policy - a missing calendar library must not silence the whole
decision pipeline - and most of these say so in their docstrings.

The risk is drift in both directions: tightening one into fail-closed would stop
the pipeline on a hiccup, and adding a new bare `return True` would do it without
the accompanying rationale. This pins the current set so any change is deliberate.
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"

# relative path -> function names permitted to `return True` inside an except block
ALLOWED = {
    "agent/codex_app_server_transport.py": {"_process_group_alive"},
    "agent/codex_tool_process.py": {"_pid_alive", "_process_group_alive"},
    "agent/skills/aggregator.py": {"_use_outcome_autoweight"},
    "core/market_review_lock.py": {"_is_process_alive", "_is_windows_process_alive"},
    # core/trading_calendar.py::is_market_open 已移除：它不再是裸 `return True`。
    # 2026-11-27 改为 `return check_date.weekday() < 5`——越界时仍 fail-open，
    # 但保留周末判定（XSHG 只到 2026-12-31，越界后周末曾被误判为交易日）。
    # 因此本扫描器（只认 Constant True）不再匹配它，这是预期的。
    "llm/local_cli_backend.py": {"_has_sensitive_url_params", "_is_sensitive_diagnostic_url"},
    "search_service.py": {"_is_within_days"},
    "services/agent_backend_status_service.py": {"_probe_process_group_alive"},
    "services/daily_pipeline_service.py": {"_check_cross_section_coverage"},
    "services/data_capability_service.py": {"_daily_source_available"},
    "services/notification_events.py": {"is_trading_day"},
    "services/strategy_engine.py": {"_is_cn_trading_day"},
}


def _fail_open_functions(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for node in ast.walk(fn):
            if not isinstance(node, ast.ExceptHandler):
                continue
            for stmt in node.body:
                if (isinstance(stmt, ast.Return)
                        and isinstance(stmt.value, ast.Constant)
                        and stmt.value.value is True):
                    yield fn.name
                    break


def _suffix(path: Path) -> str:
    return str(path.relative_to(SRC)).replace("\\", "/")


def _scan():
    found = {}
    for path in SRC.rglob("*.py"):
        try:
            names = set(_fail_open_functions(path))
        except SyntaxError:
            continue
        if names:
            found[_suffix(path)] = names
    return found


def test_fail_open_set_is_unchanged() -> None:
    found = _scan()
    unexpected = {k: sorted(v) for k, v in found.items() if k not in ALLOWED}
    assert not unexpected, (
        "new fail-open site(s) - add to ALLOWED with a documented reason: "
        f"{unexpected}"
    )


def test_allowed_entries_still_exist() -> None:
    found = _scan()
    missing = []
    for suffix, names in ALLOWED.items():
        actual = found.get(suffix, set())
        for name in names:
            if name not in actual:
                missing.append(f"{suffix}::{name}")
    assert not missing, f"stale ALLOWED entries: {missing}"


def test_trading_calendar_keeps_weekend_semantics_outside_range() -> None:
    """is_market_open still fails open past the calendar, but not on weekends.

    XSHG only covers through 2026-12-31. Past that, is_session raises and the
    function used to return a bare True, which made Saturdays and Sundays look
    like trading days. Weekend-ness does not need a calendar, so it is kept.
    """
    from datetime import date

    from src.core import trading_calendar as tc

    # In range: the calendar answers, and a weekend is a weekend.
    assert tc.is_market_open("cn", date(2026, 12, 5)) is False
    # Out of range: still fail-open on weekdays...
    assert tc.is_market_open("cn", date(2027, 1, 15)) is True
    # ...but a weekend stays closed.
    assert tc.is_market_open("cn", date(2027, 1, 16)) is False
    assert tc.is_market_open("cn", date(2027, 1, 17)) is False


def test_scan_finds_something() -> None:
    assert _scan(), "scan returned nothing - the AST walk is broken"
