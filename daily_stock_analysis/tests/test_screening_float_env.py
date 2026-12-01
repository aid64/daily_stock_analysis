"""
A bad env value either crashed the fetch loop or hung it forever.

_float_env reads the screening throttle settings:

    def _float_env(name, default):
        value = os.getenv(name, "").strip()
        return float(value) if value else float(default)

Measured:

  "1.5" -> 1.5
  "inf" -> inf    -> caller computes time.sleep(inf) and hangs
  "nan" -> nan    -> max(nan, 0.0) is nan, also reaches sleep
  "abc" -> ValueError, uncaught, the fetch loop dies

The inf case is the one that matters: a process that hangs on a sleep has no
traceback and no log line, so the only symptom is "screening stopped responding"
with nothing to grep for. The nan case is worse to read: max(nan, 0.0) returns nan
because comparisons against nan are False, so the clamp that looks like a guard
passes it straight through.

All three now fall back to the documented default.
"""

from __future__ import annotations

import math

import pytest

from src.services.screening.snapshot import _float_env


@pytest.mark.parametrize("raw", ["inf", "-inf", "nan", "Infinity", "1e999"])
def test_non_finite_env_falls_back_to_default(monkeypatch, raw) -> None:
    """inf reached time.sleep(); nan slipped through max(x, 0.0)."""
    monkeypatch.setenv("DSH_TEST_FLOAT", raw)
    result = _float_env("DSH_TEST_FLOAT", 0.3)
    assert result == 0.3
    assert math.isfinite(result)


@pytest.mark.parametrize("raw", ["abc", "1.2.3", "--"])
def test_unparseable_env_falls_back_instead_of_raising(monkeypatch, raw) -> None:
    """The regression: ValueError escaped and killed the fetch loop."""
    monkeypatch.setenv("DSH_TEST_FLOAT", raw)
    assert _float_env("DSH_TEST_FLOAT", 0.3) == 0.3


@pytest.mark.parametrize("raw,expected", [("1.5", 1.5), ("0", 0.0), (" 2.5 ", 2.5)])
def test_valid_env_values_are_kept(monkeypatch, raw, expected) -> None:
    monkeypatch.setenv("DSH_TEST_FLOAT", raw)
    assert _float_env("DSH_TEST_FLOAT", 0.3) == expected


@pytest.mark.parametrize("raw", ["", "   "])
def test_empty_env_uses_the_default(monkeypatch, raw) -> None:
    monkeypatch.setenv("DSH_TEST_FLOAT", raw)
    assert _float_env("DSH_TEST_FLOAT", 0.3) == 0.3


def test_missing_env_uses_the_default(monkeypatch) -> None:
    monkeypatch.delenv("DSH_TEST_FLOAT", raising=False)
    assert _float_env("DSH_TEST_FLOAT", 0.3) == 0.3
