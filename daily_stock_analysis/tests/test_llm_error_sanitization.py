"""LLM provider errors must not carry key=value secrets into API responses."

_sanitize_llm_error_text covered authorization / api_key / cookie / bearer /
sk- but not the plain assignment forms, which is how provider error bodies
usually write them. Measured before the fix: token=, password=, secret= and
sendkey= all passed through untouched.

These strings reach the client via the LLM channel test and discovery payloads,
so the leak was user-visible, not just a log concern.
"""

from __future__ import annotations

import pytest

from src.services.system_config_service import SystemConfigService

SANITIZE = SystemConfigService._sanitize_llm_error_text


@pytest.mark.parametrize(
    "text,secret",
    [
        ("token=abc123secret", "abc123secret"),
        ("password=hunter2", "hunter2"),
        ("secret=xyz789", "xyz789"),
        ("sendkey=SCT123456", "SCT123456"),
        ("access_token=tok_live_999", "tok_live_999"),
        ("refresh_token=rt_abc", "rt_abc"),
    ],
)
def test_assignment_secrets_are_redacted(text: str, secret: str) -> None:
    out = SANITIZE(text)
    assert secret not in out, f"{secret!r} leaked in {out!r}"
    assert "<redacted>" in out


@pytest.mark.parametrize(
    "text,secret",
    [
        ("Bearer abc123def456", "abc123def456"),
        ("api_key=sk-proj-XYZ789", "sk-proj-XYZ789"),
        ("Authorization: Bearer sk-abcdef123456", "sk-abcdef123456"),
    ],
)
def test_existing_patterns_still_work(text: str, secret: str) -> None:
    assert secret not in SANITIZE(text)


@pytest.mark.parametrize(
    "text",
    [
        "Connection timeout after 30s",
        "Model gpt-4o not found",
        "Rate limit exceeded, retry after 60 seconds",
        "HTTP 401 Unauthorized",
        "max_tokens=4096 exceeded",
    ],
)
def test_ordinary_error_text_is_unchanged(text: str) -> None:
    assert SANITIZE(text) == text, "redaction must not mangle readable diagnostics"
