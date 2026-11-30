"""
The "untrustworthy price" marker covered only one direction of bad data.

list_positions_text renders each position's unrealised P&L and already had a
guard for corrupt prices:

    pnl_text = f"{float(pnl_pct):+.2f}%" if isinstance(...) else "—"
    if float(pnl_pct) < -100:
        pnl_text = "（现价不可信）"

The intent is explicit - a P&L below -100% cannot be real, so hide it. But the
check is one-sided. Measured:

  -inf -> "（现价不可信）"   caught, by accident
  inf  -> "+inf%"            shown to the user
  nan  -> "+nan%"            shown to the user

nan < -100 is False, so nan - the value that most obviously means "the price is
missing" - was the one rendered as a percentage. -inf happened to be caught only
because it compares less than -100.

Non-finite is now checked first, so all three bad values reach the marker that was
written for exactly this case.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

import src.services.portfolio_analysis_context as context


def _snapshot(pnl_pct):
    return {
        "accounts": [{"account_id": 1, "account_name": "A", "positions": [{
            "symbol": "600519",
            "quantity": 100,
            "avg_cost": 10.0,
            "unrealized_pnl_pct": pnl_pct,
        }]}],
    }


class _Service:
    def __init__(self, snapshot):
        self._snapshot = snapshot

    def get_portfolio_snapshot(self, **kwargs):
        return self._snapshot


def _render(pnl_pct) -> str:
    snapshot = _snapshot(pnl_pct)
    with patch.object(context, "_service", lambda: _Service(snapshot)):
        return context.list_positions_text()


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_pnl_is_marked_untrustworthy(value) -> None:
    rendered = _render(value)
    assert "inf" not in rendered.lower()
    assert "nan" not in rendered.lower()
    assert "现价不可信" in rendered


def test_negative_outlier_still_marked() -> None:
    assert "现价不可信" in _render(-150.0)


@pytest.mark.parametrize(
    "value,expected",
    [(-26.96, "-26.96%"), (12.5, "+12.50%"), (0.0, "+0.00%")],
)
def test_normal_pnl_still_renders(value, expected) -> None:
    rendered = _render(value)
    assert expected in rendered
    assert "现价不可信" not in rendered


def test_missing_pnl_uses_the_dash() -> None:
    assert "—" in _render(None)
