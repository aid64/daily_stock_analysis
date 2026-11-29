"""
int(float(x)) has three exception sources, not two.

The pattern `int(float(value))` wrapped in `except (TypeError, ValueError)` is
common in this codebase. float() raises TypeError for non-numeric input and
ValueError for malformed strings, but int() raises OverflowError for non-finite
floats - and float("inf") passes float() happily.

Measured before the fix:

  normalize_score(float("inf"))              -> OverflowError
  DecisionSignalService._history_int(inf)    -> OverflowError
  DecisionSignalService._metadata_minutes    -> OverflowError

Each of those is a normaliser whose whole job is to survive junk input, so raising
defeats the point. nan already returned None; only the infinities leaked through.

Fixed in every site the scanner found, not just the one that surfaced first:
daily_market_context_guardrail, report_language, schemas/decision_scale,
decision_signal_service (2), decision_signal_reassess_service,
api/v1/endpoints/history, akshare_fetcher (2). The extractor was fixed separately.
"""

from __future__ import annotations

import pytest

from src.schemas.decision_scale import normalize_score
from src.services.decision_signal_service import DecisionSignalService

NON_FINITE = [float("inf"), float("-inf")]


@pytest.mark.parametrize("value", NON_FINITE)
def test_normalize_score_drops_non_finite(value) -> None:
    assert normalize_score(value) is None


@pytest.mark.parametrize("value", NON_FINITE)
def test_history_int_falls_back_to_default(value) -> None:
    assert DecisionSignalService._history_int(value, default=-1) == -1


@pytest.mark.parametrize("value", NON_FINITE)
def test_metadata_minutes_returns_none(value) -> None:
    assert DecisionSignalService._metadata_minutes(
        {"market_phase_summary": {"minutes": value}}, "minutes"
    ) is None


@pytest.mark.parametrize("value,expected", [
    (0, 0),
    (100, 100),
    (50, 50),
    ("85", 85),
    (101, None),
    (-1, None),
    (None, None),
    ("abc", None),
    (float("nan"), None),
])
def test_normalize_score_keeps_its_contract(value, expected) -> None:
    assert normalize_score(value) == expected


def test_history_int_still_reads_valid_numbers() -> None:
    assert DecisionSignalService._history_int("7", default=-1) == 7
    assert DecisionSignalService._history_int(None, 5, default=-1) == 5
    assert DecisionSignalService._history_int("bad", default=-1) == -1


def test_metadata_minutes_still_reads_valid_numbers() -> None:
    assert DecisionSignalService._metadata_minutes(
        {"market_phase_summary": {"minutes": 30}}, "minutes"
    ) == 30
    assert DecisionSignalService._metadata_minutes(
        {"market_phase_summary": {"minutes": -5}}, "minutes"
    ) is None
