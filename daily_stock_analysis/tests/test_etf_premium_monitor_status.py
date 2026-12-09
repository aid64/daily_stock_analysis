"""
Status guards for the ETF premium monitor.

The monitor has been running with ETF_PREMIUM_MONITOR_ENABLED=true and
ETF_PREMIUM_SYMBOL=511380 since it was added, and has never produced a single
premium value.

Why: the fetcher used ak.fund_etf_spot_em(), the EastMoney spot snapshot. That
table returns 1691 rows and contains 24 codes starting with 511, but not 511380 -
convertible-bond ETFs are not in it. premium_pct was therefore always None, so
run_once() returned before the threshold check every single time, while paying
about 100 seconds per poll for the full table.

The fetcher now queries by code via ak.fund_etf_hist_em(), which does return
511380 (verified: 2026-11-27 close 12.18). That cuts the cost to about 5-9s. But
the historical endpoint returns price only - no IOPV - and premium cannot be
computed without IOPV. So the monitor still does not fire, and the fetcher now
says so explicitly instead of failing quietly.

These tests pin that state so nobody reads "enabled=true" and assumes it works.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional

from src.services.etf_premium_monitor import (
    DEFAULT_SYMBOL,
    EtfPremiumMonitorService,
    compute_premium_pct,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_premium_needs_both_price_and_iopv() -> None:
    # The guard that makes the whole feature depend on IOPV existing.
    assert compute_premium_pct(None, 1.0) is None
    assert compute_premium_pct(1.0, None) is None
    assert compute_premium_pct(0.0, 1.0) is None
    assert compute_premium_pct(1.0, 0.0) is None
    assert compute_premium_pct(10.1, 10.0) is not None


def test_default_symbol_is_the_bond_etf() -> None:
    assert DEFAULT_SYMBOL == "511380"


def test_fetcher_no_longer_uses_the_spot_snapshot() -> None:
    # fund_etf_spot_em does not contain 511380; using it guaranteed None.
    # Only the executable lines matter - the docstring explains the history and
    # legitimately names the old endpoint.
    source = (REPO_ROOT / "src" / "services" / "etf_premium_monitor.py").read_text(
        encoding="utf-8"
    )
    body = source.split("def _default_premium_fetcher", 1)[1]
    code_lines = [
        line for line in body.splitlines()
        if "fund_etf_spot_em" in line and not line.lstrip().startswith("#")
    ]
    # Strip the docstring: keep only lines that are neither comment nor prose.
    offending = [
        line for line in code_lines
        if "ak.fund_etf_spot_em" in line or "fund_etf_spot_em()" in line
    ]
    assert not offending, (
        "the spot snapshot does not contain 511380; premium will always be None: "
        + repr(offending)
    )


def test_injected_fetcher_still_drives_the_threshold(tmp_path) -> None:
    # The wiring above the fetcher is sound - if a real IOPV source is plugged in
    # through premium_fetcher, the threshold and dedup path work as intended.
    # tmp_path, not a fixed .scratch path: a leftover state file makes the dedup
    # guard suppress the notification and the assertion below fails confusingly.
    sent = []

    class _Notifier:
        def send_with_results(self, message, **kwargs):
            sent.append(message)

            class _R:
                success = True

            return _R()

    svc = EtfPremiumMonitorService(
        notifier=_Notifier(),
        now_provider=lambda: date(2026, 11, 28),
        premium_fetcher=lambda: 2.5,
        state_path=tmp_path / "state.json",
    )
    first = svc.run_once()
    assert first["premium_pct"] == 2.5
    assert first["notified"] == 1
    assert len(sent) == 1


def test_below_threshold_does_not_notify(tmp_path) -> None:
    sent = []

    class _Notifier:
        def send_with_results(self, message, **kwargs):
            sent.append(message)

            class _R:
                success = True

            return _R()

    svc = EtfPremiumMonitorService(
        notifier=_Notifier(),
        now_provider=lambda: date(2026, 11, 28),
        premium_fetcher=lambda: 0.5,
        state_path=tmp_path / "state.json",
    )
    stats = svc.run_once()
    assert stats["notified"] == 0
    assert sent == []


def test_env_example_documents_the_missing_iopv() -> None:
    text = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "ETF_PREMIUM_MONITOR_ENABLED" in text
    assert "IOPV" in text


def test_tencent_etf_code_and_iopv_premium_parser() -> None:
    from src.services.etf_premium_monitor import (
        _to_tencent_etf_code,
        parse_tencent_etf_premium,
    )

    assert _to_tencent_etf_code("511380") == "sh511380"
    assert _to_tencent_etf_code("511380.SH") == "sh511380"
    assert _to_tencent_etf_code("SH511380") == "sh511380"
    assert _to_tencent_etf_code("159915.SZ") == "sz159915"
    assert _to_tencent_etf_code("bad") is None

    parts = [""] * 85
    parts[1] = "可转债ETF博时"
    parts[2] = "511380"
    parts[3] = "12.112"
    parts[77] = "-0.19"
    parts[78] = "12.1347"
    prem = parse_tencent_etf_premium('v_sh511380="' + "~".join(parts) + '";')
    assert prem is not None
    assert abs(prem - ((12.112 / 12.1347 - 1.0) * 100.0)) < 1e-6

    # Missing IOPV falls back to parts[77] reported premium if finite
    parts[78] = ""
    parts[77] = "1.85"
    assert parse_tencent_etf_premium('v_sh511380="' + "~".join(parts) + '";') == 1.85

    # Non-finite or empty payload fails open to None
    parts[77] = "nan"
    assert parse_tencent_etf_premium('v_sh511380="' + "~".join(parts) + '";') is None
    assert parse_tencent_etf_premium("") is None


def test_default_fetcher_fails_open_on_network_error(monkeypatch) -> None:
    import urllib.request

    def _boom(*args, **kwargs):
        raise OSError("network down")

    monkeypatch.setattr(urllib.request, "urlopen", _boom)
    svc = EtfPremiumMonitorService(symbol="511380")
    assert svc._default_premium_fetcher() is None
