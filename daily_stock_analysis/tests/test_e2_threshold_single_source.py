"""
The E2 defensive threshold must come from one place.

E2_DEFENSIVE_THRESHOLD lives in e2_timing.py. Both bot/commands/health.py and
bot/commands/buy.py compared against a literal 0.80 instead, and buy.py also
hardcoded ">80%" into its user-facing warning. Raising the constant would have
left both call sites silently on the old value while their text still claimed 80%.
"""

from __future__ import annotations

import inspect

import pytest

import src.services.strategies.e2_timing as e2
from bot.commands import health


def _code_lines(func) -> str:
    """Source with comment lines removed - a comment may name the old value."""
    kept = [
        ln for ln in inspect.getsource(func).splitlines()
        if not ln.lstrip().startswith("#")
    ]
    return "\n".join(kept)


def test_health_source_uses_the_constant() -> None:
    code = _code_lines(health._timing_line)
    assert "E2_DEFENSIVE_THRESHOLD" in code
    assert "0.80" not in code


def test_buy_source_uses_the_constant() -> None:
    from bot.commands import buy

    code = _code_lines(buy)
    assert "E2_DEFENSIVE_THRESHOLD" in code
    assert "> 0.80" not in code


@pytest.mark.parametrize("threshold,expect_defensive", [(0.50, True), (0.95, False)])
def test_health_verdict_follows_the_constant(monkeypatch, threshold, expect_defensive) -> None:
    from src.services.strategies.e2_timing import compute_e2_percentile

    pct, _as_of = compute_e2_percentile()
    if pct is None:
        pytest.skip("no PIT data in this checkout")

    monkeypatch.setattr(e2, "E2_DEFENSIVE_THRESHOLD", threshold)
    line = health._timing_line()
    if expect_defensive:
        assert "减半仓" in line, line
    else:
        assert "正常仓位" in line, line
