"""
A broker CSV saying "inf" must be rejected, not imported as a position.

_parse_float is the single funnel for every numeric column in a broker export.
It guarded the string "nan" explicitly but then handed anything else to float(),
and float() accepts more than decimals. Measured:

  "inf"      -> inf
  "Infinity" -> inf
  "-inf"     -> -inf
  "infinity" -> inf
  "1e999"    -> inf   (float() overflow, no exception)

All five came back as numbers. quantity = inf then passed the `quantity <= 0`
check downstream (inf <= 0 is False) and entered the ledger, where it poisons
every position, cost and P&L calculation for that account.

CSV is external input - the most untrusted surface in this codebase - so a
non-finite value is now rejected the same way a malformed one is.
"""

from __future__ import annotations

import pytest

from src.services.portfolio_import_service import PortfolioImportService


@pytest.mark.parametrize(
    "raw",
    ["inf", "Infinity", "-inf", "infinity", "1e999", "+inf", "INF"],
)
def test_non_finite_text_is_rejected(raw) -> None:
    assert PortfolioImportService._parse_float(raw) is None


@pytest.mark.parametrize("raw", ["nan", "NaN", "NAN"])
def test_nan_text_is_still_rejected(raw) -> None:
    assert PortfolioImportService._parse_float(raw) is None


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("100", 100.0),
        ("1,000", 1000.0),
        (" 12.5 ", 12.5),
        ("-3.25", -3.25),
        (7, 7.0),
    ],
)
def test_valid_numbers_still_parse(raw, expected) -> None:
    assert PortfolioImportService._parse_float(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", None, "abc", "--"])
def test_malformed_values_still_rejected(raw) -> None:
    assert PortfolioImportService._parse_float(raw) is None


@pytest.mark.parametrize("raw", ["inf", "1e999", "nan"])
def test_parse_date_is_unaffected_by_numeric_noise(raw) -> None:
    # A date column reading "inf" is not a date; pd.to_datetime coerces it to NaT.
    assert PortfolioImportService._parse_date(raw) is None
