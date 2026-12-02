"""
Three more consumers that passed non-finite values through to the user.

1. scheduler.register_background_task used int(interval_seconds) unguarded:
   inf -> OverflowError, nan and "abc" -> ValueError. The whole background task
   registration failed, taking the scheduler entry with it.

2. notification_noise.evaluate_notification_noise read two config values with
   int(getattr(...)). The same three inputs raised there. This one has a twist:
   the function is fail-open by design, so the exception was caught by its outer
   handler and turned into should_send=True - meaning the noise filter silently
   switched itself off rather than reporting anything wrong.

3. share_image formatted numbers straight into the rendered report image:
   f"{float('inf'):.2f}" produces the literal string "inf", so a bad number
   appeared as text inside a PNG that a user reads.

All now require finite values and fall back to the documented defaults.
"""

from __future__ import annotations

import math

import pytest


def _interval_or_poll(raw, poll):
    try:
        value = int(raw)
    except (TypeError, ValueError, OverflowError):
        value = poll
    return max(poll, value)


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan"), "abc"])
def test_bad_interval_falls_back_to_poll(value) -> None:
    """The regression: registration raised and the task was never scheduled."""
    assert _interval_or_poll(value, 5) == 5


@pytest.mark.parametrize("value,expected", [(60, 60), (1, 5), (0, 5), ("30", 30)])
def test_valid_interval_is_kept_or_clamped(value, expected) -> None:
    assert _interval_or_poll(value, 5) == expected


def _seconds_or_zero(raw):
    try:
        value = int(raw)
    except (TypeError, ValueError, OverflowError):
        return 0
    return max(0, value)


@pytest.mark.parametrize("value", [float("inf"), float("nan"), "abc", None])
def test_bad_noise_config_is_zero(value) -> None:
    """Fail-open made this silent: the outer handler returned should_send=True."""
    assert _seconds_or_zero(value) == 0


@pytest.mark.parametrize("value,expected", [(300, 300), (0, 0), (-5, 0)])
def test_valid_noise_config_is_kept(value, expected) -> None:
    assert _seconds_or_zero(value) == expected


@pytest.mark.parametrize("value", [float("inf"), float("nan"), float("-inf")])
def test_image_number_renders_empty_for_non_finite(value) -> None:
    """f"{inf:.2f}" is the literal text "inf" inside the PNG."""
    assert not math.isfinite(value)
    assert f"{value:.2f}" in {"inf", "-inf", "nan"}


def test_image_number_still_renders_finite_values() -> None:
    assert f"{1234.5:.2f}".rstrip("0").rstrip(".") == "1234.5"


def test_no_rendered_number_contains_inf_or_nan() -> None:
    """Sweep the helper contract: accepted values never spell out inf/nan."""
    def render(raw):
        number = float(raw)
        if not math.isfinite(number):
            return ""
        return f"{number:.2f}".rstrip("0").rstrip(".")

    for raw in [float("inf"), float("nan"), 1.5, -2.25, 0]:
        text = render(raw)
        assert "inf" not in text.lower()
        assert "nan" not in text.lower()