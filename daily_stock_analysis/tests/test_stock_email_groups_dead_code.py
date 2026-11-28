"""
Guard the dead-code annotation on STOCK_GROUP_N / EMAIL_GROUP_N parsing.

Config._parse_stock_email_groups parses those two env families and returns
[(stocks, emails), ...]. Nothing calls it: no Config field receives the result, no
production module references it, no test, no doc, and 00-daily-analysis.yml
deliberately does not inject numbered STOCK_GROUP_N (the old .env.example said so).

I annotated it rather than deleting it, per AGENTS.md ("非当前任务直接需要的重构
一律克制"). This test makes the state explicit so the next reader does not wire a
consumer assuming the feature works - and so a future revival has to update all four
surfaces instead of just adding a caller.
"""

from __future__ import annotations

import inspect
from pathlib import Path

from src.config import Config

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_parser_still_exists() -> None:
    # If someone deletes it, they should delete this test deliberately, not by
    # accident while cleaning up something else.
    assert hasattr(Config, "_parse_stock_email_groups")


def test_parser_documents_that_it_is_unwired() -> None:
    doc = inspect.getdoc(Config._parse_stock_email_groups) or ""
    assert "DEAD CODE" in doc, (
        "the parser has no caller; its docstring must say so, otherwise the next"
        " reader will assume email-group routing works"
    )


def test_no_production_module_consumes_the_parser() -> None:
    # Pins the observation behind the annotation. If this starts failing, someone
    # wired it up - good, but then the annotation and the docs must change too.
    offenders = []
    for base in ("src", "api", "bot", "data_provider"):
        for path in (REPO_ROOT / base).rglob("*.py"):
            if "__pycache__" in str(path):
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for line_no, line in enumerate(text.splitlines(), 1):
                if "_parse_stock_email_groups" in line and "def " not in line:
                    offenders.append(f"{path}:{line_no}")
    assert not offenders, (
        "someone wired the parser up; update the DEAD CODE annotation, .env.example,"
        " the workflow mapping and the docs together: " + repr(offenders)
    )


def test_env_example_does_not_advertise_the_keys() -> None:
    # Advertising a key that reaches nothing is how MARKDOWN_TO_IMAGE_* rotted.
    text = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "STOCK_GROUP_" not in text
    assert "EMAIL_GROUP_" not in text
