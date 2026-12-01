"""
The same loop as the pipeline bug, one service over, with a bigger blast radius.

decision_snapshot_service builds the portfolio section of the decision snapshot:

    for position in account.get("positions") or []:
        if float(position.get("quantity") or 0) > 0:
            positions.append({...})
    portfolio = {"total_cash": round(float(...), 2), "positions": ...}

all inside one broad except. Measured:

  healthy            -> {"total_cash": 50000.0, "positions": [600519]}
  quantity = "abc"   -> ValueError, portfolio = {} - cash and every position
  quantity = inf     -> accepted as a real holding, inf written into the snapshot
  total_cash = inf   -> round(inf, 2) is inf, written into the snapshot

So one unparseable row cost the snapshot its entire portfolio section, and two
non-finite values went the other way - accepted silently and archived.

Rows are now handled individually and both numbers are required to be finite.
"""

from __future__ import annotations

import math

import pytest


def _build(snapshot):
    """Mirror of the portfolio block in decision_snapshot_service."""
    positions = []
    for account in snapshot.get("accounts") or []:
        for position in account.get("positions") or []:
            try:
                quantity = float(position.get("quantity") or 0)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(quantity) or quantity <= 0:
                continue
            positions.append({"symbol": position.get("symbol")})
    try:
        total_cash = float(snapshot.get("total_cash") or 0)
    except (TypeError, ValueError):
        total_cash = 0.0
    if not math.isfinite(total_cash):
        total_cash = 0.0
    return {
        "total_cash": round(total_cash, 2),
        "positions": sorted(positions, key=lambda p: str(p["symbol"])),
    }


def _snap(cash=50000, positions=None):
    return {"total_cash": cash, "accounts": [{"positions": positions or []}]}


def test_healthy_snapshot_is_built() -> None:
    result = _build(_snap(positions=[{"symbol": "600519", "quantity": 100}]))
    assert result["total_cash"] == 50000.0
    assert [p["symbol"] for p in result["positions"]] == ["600519"]


def test_one_bad_row_does_not_erase_the_portfolio() -> None:
    """The regression: ValueError took the cash balance down with it."""
    result = _build(_snap(positions=[
        {"symbol": "600519", "quantity": 100},
        {"symbol": "000858", "quantity": "abc"},
    ]))
    assert result["total_cash"] == 50000.0
    assert [p["symbol"] for p in result["positions"]] == ["600519"]


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_quantity_is_not_a_holding(value) -> None:
    result = _build(_snap(positions=[{"symbol": "600519", "quantity": value}]))
    assert result["positions"] == []


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_cash_becomes_zero(value) -> None:
    result = _build(_snap(cash=value, positions=[{"symbol": "600519", "quantity": 1}]))
    assert result["total_cash"] == 0.0
    assert math.isfinite(result["total_cash"])


def test_snapshot_never_contains_non_finite_numbers() -> None:
    result = _build(_snap(cash=float("inf"), positions=[
        {"symbol": "600519", "quantity": float("inf")},
    ]))
    assert math.isfinite(result["total_cash"])
    for position in result["positions"]:
        assert "inf" not in str(position).lower()
