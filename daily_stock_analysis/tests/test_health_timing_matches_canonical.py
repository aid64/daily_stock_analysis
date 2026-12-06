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


def test_e2_percentile_prefers_current_plan_without_reading_parquet(monkeypatch) -> None:
    """当 current_plan.json 携带同源 e2_percentile 时，e2_timing 不应直读 PIT parquet。"""
    import pandas as pd
    from src.services import cb_signal_bridge
    from src.services.strategies.e2_timing import compute_e2_percentile

    monkeypatch.setattr(
        cb_signal_bridge,
        "load_cb_plan",
        lambda path=None: {
            "schema": "cb_current_plan_v2",
            "pit_end": "2026-12-05",
            "e2_percentile": 0.6125,
            "e2_as_of": "2026-12-05",
            "targets": {"113056.SH": {"weight": 1.0}},
        },
    )

    def _boom(*_args, **_kwargs):
        raise AssertionError("must not read parquet when current_plan provides e2_percentile")

    monkeypatch.setattr(pd, "read_parquet", _boom)
    pct, as_of = compute_e2_percentile()
    assert pct == 0.6125
    assert as_of == "2026-12-05"
