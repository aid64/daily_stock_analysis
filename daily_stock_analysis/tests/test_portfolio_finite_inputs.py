"""
NaN passes every "<= 0" and "< 0" guard, so money entry points must check finiteness.

record_trade validated with `quantity <= 0 or price <= 0` and `fee < 0 or tax < 0`.
record_cash_ledger used `amount <= 0`. record_corporate_action used
`cash_dividend_per_share < 0` and `split_ratio <= 0`.

In Python every comparison with nan is False, so all of these passed:

  quantity=nan, price=nan, fee=nan, tax=inf, amount=nan,
  cash_dividend_per_share=nan, split_ratio=nan

Measured before the fix: all seven reached the write path. A nan quantity poisons
every downstream position and cost calculation; split_ratio=nan turns held
quantity into nan, and from then on nothing in the account is usable.

All four money entry points now reject non-finite values by name.
"""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

import pytest

from src.services.portfolio_service import PortfolioService


def _service() -> PortfolioService:
    return PortfolioService(repo=MagicMock())


TRADE = dict(
    account_id=1, symbol="600519", trade_date=date(2026, 1, 5),
    side="buy", market="cn", quantity=100.0, price=10.0,
)


@pytest.mark.parametrize("field", ["quantity", "price", "fee", "tax"])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_record_trade_rejects_non_finite_numbers(field, value) -> None:
    kwargs = dict(TRADE)
    kwargs[field] = value
    with pytest.raises(ValueError) as excinfo:
        _service().record_trade(**kwargs)
    assert field in str(excinfo.value)
    assert "finite" in str(excinfo.value)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_record_cash_ledger_rejects_non_finite_amount(value) -> None:
    with pytest.raises(ValueError) as excinfo:
        _service().record_cash_ledger(
            account_id=1, event_date=date(2026, 1, 5), direction="in", amount=value,
        )
    assert "amount" in str(excinfo.value)
    assert "finite" in str(excinfo.value)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_corporate_action_rejects_non_finite_dividend(value) -> None:
    with pytest.raises(ValueError) as excinfo:
        _service().record_corporate_action(
            account_id=1, symbol="600519", effective_date=date(2026, 1, 5),
            action_type="cash_dividend", market="cn",
            cash_dividend_per_share=value,
        )
    assert "cash_dividend_per_share" in str(excinfo.value)


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_corporate_action_rejects_non_finite_split_ratio(value) -> None:
    with pytest.raises(ValueError) as excinfo:
        _service().record_corporate_action(
            account_id=1, symbol="600519", effective_date=date(2026, 1, 5),
            action_type="split_adjustment", market="cn", split_ratio=value,
        )
    assert "split_ratio" in str(excinfo.value)


def test_ordinary_rejections_are_unchanged() -> None:
    svc = _service()
    with pytest.raises(ValueError, match="quantity and price must be > 0"):
        svc.record_trade(**{**TRADE, "quantity": 0.0})
    with pytest.raises(ValueError, match="fee and tax must be >= 0"):
        svc.record_trade(**{**TRADE, "fee": -1.0})
    with pytest.raises(ValueError, match="amount must be > 0"):
        svc.record_cash_ledger(
            account_id=1, event_date=date(2026, 1, 5), direction="in", amount=0.0,
        )
