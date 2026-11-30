"""
A persisted alert rule with a broken parameter must degrade, not abort the round.

_to_runtime_rule read rule parameters directly:

    price=float(parameters["price"])

Measured:

  missing price  -> KeyError
  price = None   -> TypeError: float() argument must be a string or a real number
  price = "abc"  -> ValueError
  price = inf    -> accepted silently (an infinite trigger price)

build_runtime_payloads wraps only expand_symbol_targets in try/except; both
_to_runtime_rule calls sit outside it, so one bad rule aborted the whole alert round
for every other rule too.

Now the parameters go through _required_finite_float, which raises
InvalidAlertRuleParameters naming the field, and build_runtime_payloads converts that
into a failed payload for the offending rule while the rest continue.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from src.services.alert_service import (
    AlertService,
    InvalidAlertRuleParameters,
    _required_finite_float,
)


def _service() -> AlertService:
    svc = AlertService.__new__(AlertService)
    svc._sanitize_text = staticmethod(lambda s: s)
    return svc


def _row(params, alert_type="price_cross"):
    return SimpleNamespace(
        id=1, name="r", target_scope="symbol", target="600519",
        alert_type=alert_type, parameters=json.dumps(params), severity="info",
        enabled=True, source="api", cooldown_policy=None, notification_policy=None,
        created_at=None, updated_at=None,
    )


@pytest.mark.parametrize("params,needle", [
    ({"direction": "above"}, "is missing"),
    ({"direction": "above", "price": None}, "is missing"),
    ({"direction": "above", "price": "abc"}, "is not a number"),
    ({"direction": "above", "price": float("inf")}, "is not finite"),
    ({"direction": "above", "price": float("nan")}, "is not finite"),
])
def test_invalid_price_raises_a_named_error(params, needle) -> None:
    with pytest.raises(InvalidAlertRuleParameters) as excinfo:
        _service()._to_runtime_rule(SimpleNamespace(target="600519"), {
            "id": 1, "target": "600519", "alert_type": "price_cross",
            "parameters": params,
        })
    assert excinfo.value.field == "price"
    assert needle in str(excinfo.value)


def test_valid_price_is_accepted() -> None:
    rule = _service()._to_runtime_rule(SimpleNamespace(target="600519"), {
        "id": 1, "target": "600519", "alert_type": "price_cross",
        "parameters": {"direction": "above", "price": 100.5},
    })
    assert rule.price == 100.5


@pytest.mark.parametrize("params", [
    {"direction": "above"},
    {"direction": "above", "price": "abc"},
    {"direction": "above", "price": float("inf")},
])
def test_build_payloads_degrades_instead_of_raising(params) -> None:
    payloads = _service().build_runtime_payloads(_row(params))
    assert len(payloads) == 1
    # The rule is reported as failed rather than taking the round down.
    assert getattr(payloads[0].rule, "record_status", None) == "failed"


def test_build_payloads_still_works_for_a_valid_rule() -> None:
    payloads = _service().build_runtime_payloads(
        _row({"direction": "above", "price": 100.0})
    )
    assert len(payloads) == 1
    assert getattr(payloads[0].rule, "record_status", None) != "failed"


@pytest.mark.parametrize("params,expected", [
    ({"price": 10}, 10.0),
    ({"price": "10.5"}, 10.5),
    ({"price": 0}, 0.0),
])
def test_required_finite_float_accepts_valid_numbers(params, expected) -> None:
    assert _required_finite_float(params, "price") == expected
