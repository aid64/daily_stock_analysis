"""
History snapshots must not carry inf, and must never print it to the user.

Two helpers, two different failures:

  _safe_float used `parsed == parsed` - the classic NaN self-comparison. That
  catches nan and lets inf straight through, because inf == inf is True. Measured:
  "inf", "Infinity", "-inf", "1e999" and float("inf") all came back as numbers
  and were written into the realtime fields of a snapshot.

  _safe_format_number formatted the value directly, so f"{inf:.2f}" rendered the
  literal string "inf" and f"{nan:.2f}" rendered "nan". A user reading a stock
  history table would see those words in a price column.

The self-comparison is the recurring shape in this codebase: it looks like a
complete non-finite check and is exactly half of one.
"""

from __future__ import annotations

import pytest

from src.services.history_service import HistoryService


@pytest.mark.parametrize(
    "raw",
    [
        "inf", "Infinity", "-inf", "infinity", "1e999",
        float("inf"), float("-inf"),
    ],
)
def test_safe_float_rejects_infinity(raw) -> None:
    assert HistoryService._safe_float(raw) is None


@pytest.mark.parametrize("raw", ["nan", float("nan"), "NaN"])
def test_safe_float_still_rejects_nan(raw) -> None:
    assert HistoryService._safe_float(raw) is None


@pytest.mark.parametrize(
    "raw,expected",
    [("1.5", 1.5), ("2.5%", 2.5), (3, 3.0), ("  4.25  ", 4.25)],
)
def test_safe_float_keeps_valid_values(raw, expected) -> None:
    assert HistoryService._safe_float(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", None, "abc"])
def test_safe_float_rejects_malformed(raw) -> None:
    assert HistoryService._safe_float(raw) is None


@pytest.mark.parametrize(
    "value",
    [float("inf"), float("-inf"), float("nan"), "inf", "nan"],
)
def test_format_number_never_prints_inf_or_nan(value) -> None:
    rendered = HistoryService._safe_format_number(value, ".2f")
    assert "inf" not in rendered.lower()
    assert "nan" not in rendered.lower()
    assert rendered == "N/A"


@pytest.mark.parametrize(
    "value,expected",
    [(1.5, "1.50"), (1234.5678, "1234.57"), ("2.5", "2.50")],
)
def test_format_number_keeps_valid_values(value, expected) -> None:
    assert HistoryService._safe_format_number(value, ".2f") == expected


@pytest.mark.parametrize("value", [None, "N/A", "-", "—"])
def test_format_number_keeps_its_missing_markers(value) -> None:
    assert HistoryService._safe_format_number(value, ".2f") == "N/A"
