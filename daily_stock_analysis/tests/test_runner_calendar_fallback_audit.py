"""
The runner-calendar-fallback audit must see both degradation layers.

is_exchange_trading_day in compare_deck_runner degrades twice:

    local exchange_calendars fails  -> log "本地交易日历不可用(...), 回退 tushare"
    tushare also fails              -> log "交易日历获取失败(...), 保守视为交易日"

The audit only grepped for the second message. So when the local calendar was
unavailable but tushare covered it, the check reported PASS - the degradation had
happened and the report said nothing. Measured: the second string appears in 0 of
7499 lines of compare_deck_task.log, so in practice the check could only ever see
the rarer of the two.

Both messages are now matched. These tests pin that, and pin the runner as the
source of both strings so a rename cannot silently break the audit again.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
AUDIT = REPO_ROOT / "scripts" / "compare_deck_audit.py"
RUNNER = REPO_ROOT / "scripts" / "compare_deck_runner.py"

LOCAL_FAIL = "本地交易日历不可用"
TUSHARE_FAIL = "交易日历获取失败"


def test_runner_emits_both_degradation_messages() -> None:
    # If either message is renamed, the audit grep must be updated with it.
    text = RUNNER.read_text(encoding="utf-8")
    assert LOCAL_FAIL in text
    assert TUSHARE_FAIL in text


def test_audit_matches_the_local_calendar_message() -> None:
    text = AUDIT.read_text(encoding="utf-8")
    assert LOCAL_FAIL in text, (
        "audit no longer looks for the local-calendar fallback; a local outage "
        "covered by tushare would report PASS again"
    )


def test_audit_matches_the_tushare_message() -> None:
    text = AUDIT.read_text(encoding="utf-8")
    assert TUSHARE_FAIL in text


def test_audit_still_anchors_on_the_date_tag() -> None:
    # Matching the message without the date filter would report a previous
    # day fallback as today.
    text = AUDIT.read_text(encoding="utf-8")
    assert "_rfb_tag in _ln" in text


def test_audit_reports_warn_when_log_is_missing() -> None:
    # Pins the 2.82 fix: a missing log is "cannot confirm", not "all clear".
    text = AUDIT.read_text(encoding="utf-8")
    assert "今日兜底状态无法确认" in text
