"""
Markdown-to-image is inert since P5; the code should say so, not imply otherwise.

Issue #289 added notification image rendering. On 2026-11-27 the Config fields were
added because notification.py read them through getattr with a default, so setting
MARKDOWN_TO_IMAGE_CHANNELS in .env had no effect.

That fix was half the story. P5 removed every static channel except Feishu, and
Feishu sends text/files rather than images, so:

  _should_use_image_for_channel(...)  ->  returns False unconditionally
  send_with_results(...)              ->  image_bytes = None

and the two attributes notification.py assigned were never read anywhere in the
codebase. The config fields were live but inert, and their comment claimed the
"set but ignored" problem had been fixed - which would lead the next reader to
believe setting them does something.

The dead attributes are gone; the fields stay so existing .env files do not hit an
unknown key, and both the config comment and .env.example now state the truth.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config import Config

ROOT = Path(__file__).resolve().parent.parent


def test_notification_no_longer_stores_dead_image_attributes() -> None:
    source = (ROOT / "src" / "notification.py").read_text(encoding="utf-8")
    live = [
        line for line in source.splitlines()
        if "self._markdown_to_image" in line and not line.lstrip().startswith("#")
    ]
    assert not live, f"dead attributes came back: {live}"


def test_image_path_is_still_disabled_by_design() -> None:
    source = (ROOT / "src" / "notification.py").read_text(encoding="utf-8")
    # If someone re-enables image rendering, this test should be updated together
    # with the config comments - not silently deleted.
    assert "P5" in source
    assert "image_bytes = None" in source


def test_config_fields_still_exist_for_backwards_compatible_env() -> None:
    cfg = Config()
    assert hasattr(cfg, "markdown_to_image_channels")
    assert hasattr(cfg, "markdown_to_image_max_chars")
    assert isinstance(cfg.markdown_to_image_channels, list)
    assert isinstance(cfg.markdown_to_image_max_chars, int)


def test_config_comment_no_longer_promises_the_settings_work() -> None:
    source = (ROOT / "src" / "config.py").read_text(encoding="utf-8")
    start = source.index("markdown_to_image_channels: List[str]")
    # Look back over the comment block that introduces the field.
    block = source[max(0, start - 900):start]
    assert "没有任何消费方" in block or "不产生任何效果" in block


def test_env_example_warns_that_the_keys_are_inert() -> None:
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "MARKDOWN_TO_IMAGE_CHANNELS" in text
    assert "不产生任何效果" in text
