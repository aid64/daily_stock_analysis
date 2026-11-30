"""
One order failing must not cancel the rest of the rebalance.

The submit loop caught only BrokerError. Executor is a generic engine over
AbstractBroker, so a future broker implementation may raise anything else.
Measured with a broker that raises ValueError on the first send_order:

  before: exception propagated; the second order was never sent; the account was
          left having sold without buying (naked), and reconcile() never ran
  after : both orders attempted, message reports "1 笔委托，1 笔失败", and
          reconcile() runs and reports the divergence
"""

from __future__ import annotations

import logging

import pytest

from quant_research.trade.broker import BrokerError, PaperBroker
from quant_research.trade.executor import Executor, ExecutorConfig


class _FlakyBroker(PaperBroker):
    """Fails the Nth send_order call with the given exception."""

    def __init__(self, fail_at: int = 1, exc: BaseException | None = None, **kwargs):
        super().__init__(**kwargs)
        self.calls = 0
        self.fail_at = fail_at
        self.exc = exc or ValueError("unexpected broker failure")

    def send_order(self, order):
        self.calls += 1
        if self.calls == self.fail_at:
            raise self.exc
        return super().send_order(order)


PRICES = {"510300.SH": 4.0, "510500.SH": 6.0}
WEIGHTS = {"510300.SH": 0.5, "510500.SH": 0.5}


def _run(broker) -> object:
    cfg = ExecutorConfig(broker=broker, total_value=10000.0, logger=logging.getLogger("t"))
    return Executor(cfg).rebalance(WEIGHTS, PRICES, allow_outside_hours=True)


def test_non_broker_error_does_not_abort_the_round() -> None:
    broker = _FlakyBroker(fail_at=1, initial_cash=10000.0)
    action = _run(broker)
    # Both orders were attempted; the failure was recorded, not raised.
    assert broker.calls == 2
    assert len(action.orders) == 1
    assert "1 笔失败" in action.message


def test_broker_error_still_recorded_and_round_continues() -> None:
    broker = _FlakyBroker(fail_at=1, exc=BrokerError("simulated rejection"),
                          initial_cash=10000.0)
    action = _run(broker)
    assert broker.calls == 2
    assert "1 笔失败" in action.message


def test_successful_round_reports_no_failures() -> None:
    broker = _FlakyBroker(fail_at=0, initial_cash=10000.0)
    action = _run(broker)
    assert broker.calls == 2
    assert len(action.orders) == 2
    assert "失败" not in action.message


def test_reconcile_runs_even_after_a_failed_order(caplog) -> None:
    broker = _FlakyBroker(fail_at=1, initial_cash=10000.0)
    with caplog.at_level(logging.WARNING):
        _run(broker)
    assert any("不一致" in rec.message or "对账" in rec.message for rec in caplog.records), \
        "reconcile must still run and report the divergence"
