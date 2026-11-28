"""
Guard against advertising WECHAT_* switches that reach nothing.

.env carried three live-looking lines:

    WECHAT_BATCH_MODE=true
    WECHAT_BATCH_DELAY_SEC=1.0
    WECHAT_SUMMARY_IMAGE_ENABLED=false

with comments naming the fork features they replaced ("= Fork 版
send_batch_notifications", "= Fork 版 generate_summary_image"). None of it exists
here. Verified: send_batch_notifications, generate_summary_image, batch_mode and
summary_image appear nowhere under src/, api/ or bot/, and Config has no
wechat_batch_mode / wechat_summary_image_enabled field. The keys are inert.

archive/DEPRECATED.md says upstream supports them; this checkout does not. That
mismatch is why the lines looked legitimate.

These tests pin the reality so the next reader does not re-enable the block.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

from src.config import Config

REPO_ROOT = Path(__file__).resolve().parent.parent

KEYS = (
    "WECHAT_BATCH_MODE",
    "WECHAT_BATCH_DELAY_SEC",
    "WECHAT_SUMMARY_IMAGE_ENABLED",
)


def test_config_has_no_wechat_batch_fields() -> None:
    names = {f.name for f in dataclasses.fields(Config)}
    for key in KEYS:
        assert key.lower() not in names, (
            f"{key} now has a Config field - update the .env annotation, the docs,"
            " and this test together"
        )


def test_no_production_code_reads_the_keys() -> None:
    offenders = []
    for base in ("src", "api", "bot", "data_provider"):
        root = REPO_ROOT / base
        if not root.exists():
            continue
        for path in root.rglob("*.py"):
            if "__pycache__" in str(path):
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for key in KEYS:
                if key in text:
                    offenders.append(f"{path}:{key}")
    assert not offenders, (
        "someone wired a WECHAT_* key up; the .env annotation must change too: "
        + repr(offenders)
    )


def test_env_example_does_not_list_them() -> None:
    text = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    for key in KEYS:
        assert key not in text


def test_local_env_does_not_enable_them() -> None:
    # The local .env may exist or not; when it does, the keys must stay commented
    # out so nobody reads them as active settings.
    env_path = REPO_ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for key in KEYS:
            assert not stripped.startswith(key + "="), (
                f"{key} is active in .env but reaches no code"
            )
