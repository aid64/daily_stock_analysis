"""
An environment variable typo must not disable screening.

parse_source_timeout_seconds reads a timeout from the environment. It recognised
the documented off-switches ("0", "false", "off", "none", "disabled") but then
called float() with no protection:

  "abc"  -> ValueError
  "30s"  -> ValueError
  "inf"  -> inf

The first two abort the caller before any screening work starts. The third is
subtler: inf passes the `timeout > 0` check, so the guard is "enabled" with an
infinite budget, and threading.Thread.join(inf) then raises OverflowError - the
timeout guard itself becomes the crash.

Malformed values now fall back to the default; non-finite ones are treated as
"guarding disabled", which is what an operator typing inf almost certainly meant.
"""

from __future__ import annotations

import pytest

from src.services.screening.source_guard import (
    SourceCallTimeout,
    call_with_timeout,
    parse_source_timeout_seconds,
)

ENV = "DSA_TEST_SOURCE_TIMEOUT_SEC"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv(ENV, raising=False)
    monkeypatch.delenv("SCREENING_SOURCE_CALL_TIMEOUT_SEC", raising=False)


@pytest.mark.parametrize("raw", ["", "0", "false", "off", "none", "disabled", "OFF"])
def test_documented_off_switches_return_none(monkeypatch, raw) -> None:
    monkeypatch.setenv(ENV, raw)
    assert parse_source_timeout_seconds(ENV, default=60.0) is None


@pytest.mark.parametrize("raw,expected", [
    ("30", 30.0),
    ("30.5", 30.5),
    ("  45  ", 45.0),
    ("-5", None),
])
def test_numeric_values(monkeypatch, raw, expected) -> None:
    monkeypatch.setenv(ENV, raw)
    assert parse_source_timeout_seconds(ENV, default=60.0) == expected


@pytest.mark.parametrize("raw", ["abc", "30s", "1,5", "--"])
def test_malformed_falls_back_to_default(monkeypatch, raw) -> None:
    monkeypatch.setenv(ENV, raw)
    assert parse_source_timeout_seconds(ENV, default=60.0) == 60.0


@pytest.mark.parametrize("raw", ["inf", "-inf", "Infinity", "nan"])
def test_non_finite_disables_the_guard(monkeypatch, raw) -> None:
    monkeypatch.setenv(ENV, raw)
    assert parse_source_timeout_seconds(ENV, default=60.0) is None


def test_missing_env_uses_default() -> None:
    assert parse_source_timeout_seconds(ENV, default=12.5) == 12.5


def test_fallback_env_is_read(monkeypatch) -> None:
    monkeypatch.setenv("SCREENING_SOURCE_CALL_TIMEOUT_SEC", "7")
    assert parse_source_timeout_seconds(ENV, default=60.0) == 7.0


def test_specific_env_wins_over_fallback(monkeypatch) -> None:
    monkeypatch.setenv(ENV, "3")
    monkeypatch.setenv("SCREENING_SOURCE_CALL_TIMEOUT_SEC", "7")
    assert parse_source_timeout_seconds(ENV, default=60.0) == 3.0


def test_timeout_is_enforced() -> None:
    import time

    def slow():
        time.sleep(5)

    started = time.monotonic()
    with pytest.raises(SourceCallTimeout):
        call_with_timeout(slow, timeout_sec=0.2, label="slow")
    assert time.monotonic() - started < 3.0


def test_disabled_guard_runs_inline() -> None:
    assert call_with_timeout(lambda: 42, timeout_sec=None, label="x") == 42


def test_worker_exception_is_propagated() -> None:
    def boom():
        raise RuntimeError("from worker")

    with pytest.raises(RuntimeError, match="from worker"):
        call_with_timeout(boom, timeout_sec=5, label="boom")
