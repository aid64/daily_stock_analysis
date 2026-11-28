"""
MARKDOWN_TO_IMAGE_* must actually reach Config.

Both keys were documented in .env.example, full-guide.md and share-images.md, and
the .env.example comment even named a consumer. Neither existed as a Config field.

Consequence: NotificationService read them through
getattr(config, "markdown_to_image_channels", []) - which silently returns the
default forever when the attribute is absent. Setting the env var did nothing, and
nothing anywhere logged a warning. Measured before the fix: hasattr() was False and
the value was always [].

The max-chars key was the same shape: history.py read it via getattr with a 15000
default, so the documented knob was inert too.

These tests pin the wiring: the fields exist and the env values land in them.
"""

from __future__ import annotations

import pytest

from src.config import Config


def _fresh_config(monkeypatch, **env):
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    Config.reset_instance()
    return Config.get_instance()


def test_channels_field_exists() -> None:
    # The regression this fix exists for: getattr() hid a missing field.
    assert hasattr(Config(), "markdown_to_image_channels")
    assert hasattr(Config(), "markdown_to_image_max_chars")


def test_channels_env_value_reaches_config(monkeypatch) -> None:
    config = _fresh_config(monkeypatch, MARKDOWN_TO_IMAGE_CHANNELS="telegram,wechat")
    assert config.markdown_to_image_channels == ["telegram", "wechat"]


def test_channels_are_lowercased_and_stripped(monkeypatch) -> None:
    config = _fresh_config(monkeypatch, MARKDOWN_TO_IMAGE_CHANNELS=" Telegram , WECHAT ")
    assert config.markdown_to_image_channels == ["telegram", "wechat"]


def test_channels_default_is_empty(monkeypatch) -> None:
    monkeypatch.delenv("MARKDOWN_TO_IMAGE_CHANNELS", raising=False)
    Config.reset_instance()
    assert Config.get_instance().markdown_to_image_channels == []


def test_max_chars_env_value_reaches_config(monkeypatch) -> None:
    config = _fresh_config(monkeypatch, MARKDOWN_TO_IMAGE_MAX_CHARS="8000")
    assert config.markdown_to_image_max_chars == 8000


def test_max_chars_default_is_15000(monkeypatch) -> None:
    monkeypatch.delenv("MARKDOWN_TO_IMAGE_MAX_CHARS", raising=False)
    Config.reset_instance()
    assert Config.get_instance().markdown_to_image_max_chars == 15000


def test_max_chars_rejects_non_positive(monkeypatch) -> None:
    # parse_env_int is given minimum=1; a 0 or negative would silently disable
    # every conversion instead of erroring.
    config = _fresh_config(monkeypatch, MARKDOWN_TO_IMAGE_MAX_CHARS="0")
    assert config.markdown_to_image_max_chars >= 1


def test_md2img_engine_field_exists() -> None:
    # _parse_md2img_engine was written, documented and unit-tested, but no Config
    # field ever called it. md2img.py fell back to wkhtmltoimage via getattr, so
    # MD2IMG_ENGINE was silently ignored.
    assert hasattr(Config(), "md2img_engine")


def test_md2img_engine_env_value_reaches_config(monkeypatch) -> None:
    config = _fresh_config(monkeypatch, MD2IMG_ENGINE="playwright")
    assert config.md2img_engine == "playwright"


def test_md2img_engine_default_is_wkhtmltoimage(monkeypatch) -> None:
    monkeypatch.delenv("MD2IMG_ENGINE", raising=False)
    Config.reset_instance()
    assert Config.get_instance().md2img_engine == "wkhtmltoimage"


def test_md2img_engine_rejects_unknown_value(monkeypatch) -> None:
    # The parser falls back rather than passing an unknown engine downstream.
    config = _fresh_config(monkeypatch, MD2IMG_ENGINE="not-a-real-engine")
    assert config.md2img_engine == "wkhtmltoimage"


def test_md2img_engine_accepts_all_documented_values(monkeypatch) -> None:
    for value in ("wkhtmltoimage", "markdown-to-file", "playwright"):
        config = _fresh_config(monkeypatch, MD2IMG_ENGINE=value)
        assert config.md2img_engine == value
