"""Fee baseline for the simulation ledger, and its known divergence.

The comment used to claim these rates matched quant_research trade/broker.py
PaperBroker. They do not: PaperBroker defaults to commission=0.0001 while this
module uses 0.0000845, which is 18.3 percent apart. The other three fields do
match exactly.

At the current per-slot capital both rate sets charge the same 5 yuan floor, so
nothing observable depends on the difference today. These tests keep the
divergence documented and make any future alignment a deliberate change.
"""

from __future__ import annotations

from src.services.simulation_ledger import BASELINE_FEES


def _fee(notional: float, commission: float, side: str = "BUY") -> float:
    c = max(notional * commission, BASELINE_FEES["min_commission"])
    t = notional * BASELINE_FEES["transfer_fee"]
    if side == "SELL":
        return c + t + notional * BASELINE_FEES["stamp_duty"]
    return c + t


def test_baseline_fields_are_the_documented_ones() -> None:
    assert BASELINE_FEES["commission"] == 0.0000845
    assert BASELINE_FEES["min_commission"] == 5.0
    assert BASELINE_FEES["stamp_duty"] == 0.0005
    assert BASELINE_FEES["transfer_fee"] == 0.00002


def test_stamp_duty_applies_only_on_sell() -> None:
    buy = _fee(100_000, BASELINE_FEES["commission"], "BUY")
    sell = _fee(100_000, BASELINE_FEES["commission"], "SELL")
    assert sell - buy == 100_000 * BASELINE_FEES["stamp_duty"]


def test_minimum_commission_dominates_at_current_slot_capital() -> None:
    notional = 12_411.0
    ours = _fee(notional, BASELINE_FEES["commission"])
    theirs = _fee(notional, 0.0001)
    assert ours == theirs


def test_divergence_becomes_visible_above_the_floor() -> None:
    notional = 500_000.0
    ours = _fee(notional, BASELINE_FEES["commission"])
    theirs = _fee(notional, 0.0001)
    assert theirs > ours
    assert round(theirs - ours, 2) == 7.75
