"""
A non-finite score must be dropped, not raise out of the pipeline.

_score_from_result coerces whatever the model produced into an int in 0..100. It
caught TypeError and ValueError, but float("inf") passes float() and then raises
OverflowError from int():

    _score_from_result(float("inf"))  ->  OverflowError

That value is not hypothetical: sentiment_score comes from LLM output and from
dashboard calibration, neither of which is range-checked upstream.

The call sites make the blast radius larger than one field. It is called at the top
of resolve_decision_signal_action_fields, which pipeline.
_refresh_decision_action_for_final_result calls with no try block - so one inf score
aborted the whole analysis instead of just losing the score.
"""

from __future__ import annotations

import pytest

from src.services.decision_signal_extractor import (
    _calibrated_or_raw_score,
    _effective_signal_score,
    _score_from_result,
)


def test_infinity_is_dropped() -> None:
    assert _score_from_result(float("inf")) is None


def test_negative_infinity_is_dropped() -> None:
    assert _score_from_result(float("-inf")) is None


def test_nan_is_dropped() -> None:
    assert _score_from_result(float("nan")) is None


@pytest.mark.parametrize("value,expected", [
    (0, 0),
    (100, 100),
    (50.7, 50),
    ("85", 85),
    (101, None),
    (-1, None),
    (None, None),
    ("", None),
    ("abc", None),
    ([1], None),
    ({"a": 1}, None),
])
def test_existing_behaviour_is_unchanged(value, expected) -> None:
    assert _score_from_result(value) == expected


def test_infinity_falls_back_instead_of_raising() -> None:
    # _effective_signal_score prefers the calibrated value; a poisoned calibration
    # must fall back to the raw score rather than abort.
    assert _effective_signal_score(42, {"adjusted_score": float("inf")}) == 42


def test_infinity_in_calibration_raw_score() -> None:
    out = _calibrated_or_raw_score(
        {"raw_score": float("inf")}, prefer="raw", fallback=7
    )
    assert out == 7
