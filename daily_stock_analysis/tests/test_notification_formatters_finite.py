"""
Notification text must never contain "inf" or "nan" as a value.

Four formatters feed directly into what a user reads. Three guarded with the
self-comparison `amount != amount`, which catches nan and lets inf through; the
fourth had no guard at all. Measured before the fix:

  _format_amount_cn(inf)   -> "inf 亿元"
  _format_per_share(inf)   -> "inf 元"
  _format_net_shares(inf)  -> "+inf 亿股"
  _format_percent(inf)     -> "inf%"
  _format_percent(nan)     -> "nan%"

The last one is the worst of the four: it was not a half-guard, it was no guard,
so even nan reached the output - the one case the other three did catch.

A notification saying "目标价 inf 元" is not a missing-data message; it reads as a
real, absurd number. "N/A" is the honest output, and it is what the other
formatters already used for None and unparseable input.
"""

from __future__ import annotations

import pytest

from src.notification import NotificationService


FORMATTERS = [
    "_format_amount_cn",
    "_format_per_share",
    "_format_net_shares",
    "_format_percent",
]


@pytest.mark.parametrize("method", FORMATTERS)
@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_no_formatter_prints_inf_or_nan(method, value) -> None:
    rendered = getattr(NotificationService, method)(value)
    assert "inf" not in rendered.lower()
    assert "nan" not in rendered.lower()
    assert rendered == "N/A"


@pytest.mark.parametrize("method", FORMATTERS)
def test_formatters_keep_their_missing_markers(method) -> None:
    assert getattr(NotificationService, method)(None) == "N/A"
    assert getattr(NotificationService, method)("abc") == "N/A"


def test_amount_still_formats_real_numbers() -> None:
    assert NotificationService._format_amount_cn(1234.5) == "1234 元"
    assert "亿" in NotificationService._format_amount_cn(2.5e8)


def test_per_share_still_formats_real_numbers() -> None:
    assert NotificationService._format_per_share(1234.5) == "1234.5000 元"


def test_net_shares_still_formats_real_numbers() -> None:
    assert NotificationService._format_net_shares(1234.5) == "+1234 股"


def test_percent_still_formats_real_numbers() -> None:
    assert NotificationService._format_percent(1234.5) == "1234.50%"
    assert NotificationService._format_percent(-3.25) == "-3.25%"
