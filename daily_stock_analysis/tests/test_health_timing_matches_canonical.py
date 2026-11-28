"""
The health timing line must use the same percentile as everything else.

health.py recomputed the E2 percentile itself and additionally truncated the PIT
table at plan.pit_end. compute_e2_percentile - used by /buy, the decision snapshot
and the portfolio compositor - does no such truncation.

Measured on 2026-11-27: truncated gave 41.40% as of 11-26, untruncated gave 66.88%
as of 11-27. A 25.47 point gap caused by one extra day of PIT rows, while the
function docstring claimed it was the same algorithm as timing_note.

Now delegates to compute_e2_percentile, so there is one implementation.
"""

from __future__ import annotations

import inspect

from bot.commands import health


def test_health_does_not_recompute_the_percentile_itself() -> None:
    src = inspect.getsource(health._timing_line)
    assert "compute_e2_percentile" in src
    # The local reimplementation used these; their absence proves delegation.
    assert "median()" not in src
    assert ".mean()" not in src


def test_health_does_not_truncate_at_pit_end() -> None:
    src = inspect.getsource(health._timing_line)
    tail = src.split("compute_e2_percentile")[-1]
    assert "pit_end" not in tail


def test_line_reports_the_canonical_value() -> None:
    from src.services.strategies.e2_timing import compute_e2_percentile

    pct, as_of = compute_e2_percentile()
    if pct is None:
        return  # no PIT data in this checkout
    line = health._timing_line()
    assert f"{pct:.1%}" in line, line
    assert as_of in line, line
