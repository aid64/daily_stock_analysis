"""The US snapshot timeout path must actually be reachable.

snapshot_us caught FuturesTimeoutError, a name concurrent.futures has never
defined - as_completed raises the builtin TimeoutError. So on timeout the except
clause itself raised NameError, the "skipped tickers" warning never ran, and the
whole round failed instead of degrading.

The guard here is a source assertion rather than a live timeout, because
reproducing it needs a 60s deadline (the code floors it) and real yfinance calls.
flake8 F821 catches the same thing, but only if someone runs the gate.
"""

from __future__ import annotations

import re
from pathlib import Path

SOURCE = (
    Path(__file__).resolve().parents[1]
    / "src" / "services" / "screening" / "snapshot_us.py"
)


def test_timeout_handler_uses_the_builtin_exception() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    assert "except TimeoutError:" in text


def test_undefined_futures_timeout_error_is_gone() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    # Only the explanatory comment may mention it.
    code_lines = [
        line for line in text.splitlines()
        if "FuturesTimeoutError" in line and not line.lstrip().startswith("#")
    ]
    assert code_lines == [], f"FuturesTimeoutError still referenced in code: {code_lines}"


def test_concurrent_futures_has_no_such_name() -> None:
    import concurrent.futures as cf
    assert not hasattr(cf, "FuturesTimeoutError")
    assert hasattr(cf, "TimeoutError")


def test_timeout_still_degrades_rather_than_raising() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    # The handler must still log the skipped tickers and let the loop finish.
    assert "ticker(s) skipped" in text
    assert "pool.shutdown(wait=False, cancel_futures=True)" in text
