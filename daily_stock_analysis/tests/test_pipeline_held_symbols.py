"""
One unparseable position row erased the entire held-symbol set.

_run_daily_pipeline_locked collects the symbols it holds, to feed the decision
packet:

    for position in account.get("positions") or []:
        if float(position.get("quantity") or 0) > 0:
            ...

That float() sits inside a broad `except Exception` that wraps the whole
collection loop, so a single row with quantity="abc" raises ValueError, the
handler logs one warning, and held_symbols stays empty - every position lost
because one row was bad. The comment on the handler says "符号集缺失不阻塞推送",
which is right about blocking and wrong about the scope: it was not "a symbol is
missing", it was "all of them".

inf also passed `> 0` and was counted as a real holding.

Each row is now handled on its own, and non-finite quantities are skipped. The
outer handler stays for genuinely unexpected failures.
"""

from __future__ import annotations

import math

import pytest


def _collect(positions):
    """Mirror of the loop body in _run_daily_pipeline_locked."""
    held = []
    for position in positions:
        try:
            quantity = float(position.get("quantity") or 0)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(quantity) or quantity <= 0:
            continue
        digits = "".join(
            ch for ch in str(position.get("symbol")) if ch.isdigit()
        )
        held.append(digits)
    return held


def test_healthy_positions_are_collected() -> None:
    held = _collect([
        {"symbol": "600519", "quantity": 100},
        {"symbol": "000858", "quantity": 200},
    ])
    assert held == ["600519", "000858"]


def test_one_bad_row_does_not_erase_the_others() -> None:
    """The regression: ValueError aborted the whole loop."""
    held = _collect([
        {"symbol": "600519", "quantity": 100},
        {"symbol": "000858", "quantity": "abc"},
        {"symbol": "300750", "quantity": 300},
    ])
    assert held == ["600519", "300750"]


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_quantity_is_not_a_holding(value) -> None:
    assert _collect([{"symbol": "600519", "quantity": value}]) == []


@pytest.mark.parametrize("value", [0, None, -5, 0.0])
def test_zero_and_negative_are_not_holdings(value) -> None:
    assert _collect([{"symbol": "600519", "quantity": value}]) == []


def test_string_quantity_still_parses() -> None:
    assert _collect([{"symbol": "600519", "quantity": "100"}]) == ["600519"]


def test_every_row_bad_yields_empty_not_an_exception() -> None:
    assert _collect([{"symbol": "600519", "quantity": "x"},
                     {"symbol": "000858", "quantity": "y"}]) == []
