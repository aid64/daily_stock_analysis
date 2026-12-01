"""
inf in the ETF premium produced either an infinite alert or a plausible number.

compute_premium_pct guarded with `if price <= 0 or iopv <= 0`, which is the right
shape and cannot see non-finite values. Measured:

  price = inf -> inf
  iopv  = inf -> -100.0
  either nan  -> nan

The iopv case is the dangerous one. (price / inf - 1) * 100 is exactly -100.0 - a
clean, ordinary-looking premium of minus one hundred percent, produced from a
value that was never read. Nothing about it looks wrong in a log line.

Downstream, run_once compared the premium to a threshold. With premium = inf the
comparison is always true and the monitor alerts every single run; with a
non-finite threshold the comparison collapses in the other direction and it never
alerts at all.

All four sites now require finite values and fall back to the existing "missing"
semantics: compute_premium_pct returns None, run_once skips the judgement, and the
threshold falls back to its documented default.
"""

from __future__ import annotations

import math

import pytest

from src.services.etf_premium_monitor import (
    DEFAULT_MAX_PREMIUM_PCT,
    EtfPremiumMonitorService,
    compute_premium_pct,
)


@pytest.mark.parametrize(
    "price,iopv",
    [
        (float("inf"), 0.99),
        (1.0, float("inf")),
        (float("nan"), 0.99),
        (1.0, float("nan")),
        (float("inf"), float("inf")),
    ],
)
def test_non_finite_inputs_yield_no_premium(price, iopv) -> None:
    """iopv=inf used to return a clean-looking -100.0."""
    assert compute_premium_pct(price, iopv) is None


def test_healthy_inputs_still_compute() -> None:
    result = compute_premium_pct(1.0, 0.99)
    assert result is not None
    assert result == pytest.approx(1.0101, abs=1e-3)


@pytest.mark.parametrize("price,iopv", [(0, 1.0), (1.0, 0), (-1.0, 1.0), (1.0, -1.0)])
def test_non_positive_inputs_still_yield_none(price, iopv) -> None:
    assert compute_premium_pct(price, iopv) is None


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_non_finite_threshold_falls_back_to_default(value) -> None:
    """A non-finite threshold silently disabled or always-fired the alert."""
    service = EtfPremiumMonitorService(max_premium_pct=value)
    assert service.max_premium_pct == DEFAULT_MAX_PREMIUM_PCT


def test_valid_threshold_is_kept() -> None:
    assert EtfPremiumMonitorService(max_premium_pct=2.5).max_premium_pct == 2.5


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_non_finite_premium_is_not_judged(tmp_path, value) -> None:
    """inf > threshold is always true - the monitor alerted on every run."""
    service = EtfPremiumMonitorService(
        notifier=object(),
        state_path=tmp_path / "state.json",
        premium_fetcher=lambda: value,
    )
    stats = service.run_once()
    assert stats["notified"] == 0
    # The key is present and None - that is the module's "no premium" marker,
    # and it must never carry the inf through to the caller.
    assert stats.get("premium_pct") is None


def test_high_finite_premium_is_still_judged(tmp_path) -> None:
    service = EtfPremiumMonitorService(
        notifier=object(),
        state_path=tmp_path / "state.json",
        premium_fetcher=lambda: 9.9,
    )
    stats = service.run_once()
    assert stats.get("premium_pct") == 9.9
    assert math.isfinite(stats["premium_pct"])
