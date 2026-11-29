"""
Chinese command matching needs a boundary - but only where args matter.

get_command_and_args matched Chinese command words with plain startswith, so
"分析一下大盘" parsed as analyze + ["一下大盘"] and "分析报告在哪" as analyze +
["报告在哪"]. The downstream resolver then answered "无法识别标的" - the user asked
about the market and got an error about a nonexistent ticker.

The first fix required a separator after every Chinese command word, which broke
working behaviour: "大盘怎么样" and "状态如何" used to route to /market and /status,
and both commands ignore their args entirely. Those are correct usages, so the
boundary now applies only to commands that actually consume arguments (analyze,
batch).
"""

from __future__ import annotations

import pytest

from src.schemas.bot_messages import BotMessage, ChatType


def _msg(text: str) -> BotMessage:
    return BotMessage(
        platform="feishu", message_id="m", user_id="u", user_name="n",
        chat_id="c", chat_type=ChatType.PRIVATE, content=text,
    )


@pytest.mark.parametrize("text,expected_cmd,expected_args", [
    ("分析", "analyze", []),
    ("分析 600519", "analyze", ["600519"]),
    # 中文逗号是分隔符（命令被识别），但它不被 split() 切分，参数整体保留。
    ("分析，600519", "analyze", ["，600519"]),
    ("批量 600519,000001", "batch", ["600519,000001"]),
])
def test_argument_commands_still_parse(text, expected_cmd, expected_args) -> None:
    assert _msg(text).get_command_and_args() == (expected_cmd, expected_args)


@pytest.mark.parametrize("text", ["分析一下大盘", "分析报告在哪", "批量处理一下", "批量导入"])
def test_prose_starting_with_a_command_word_is_not_a_command(text) -> None:
    # These used to become analyze/batch with a Chinese phrase as the ticker.
    assert _msg(text).get_command_and_args() == (None, [])


@pytest.mark.parametrize("text,expected_cmd", [
    ("大盘", "market"),
    ("大盘怎么样", "market"),
    ("状态", "status"),
    ("状态如何", "status"),
    ("帮助", "help"),
])
def test_argless_commands_keep_accepting_trailing_text(text, expected_cmd) -> None:
    # /market and /status ignore args, so the trailing words are harmless and
    # this is how users actually type them.
    cmd, _args = _msg(text).get_command_and_args()
    assert cmd == expected_cmd


@pytest.mark.parametrize("text,expected_cmd,expected_args", [
    ("/analyze 600519", "analyze", ["600519"]),
    ("/ANALYZE", "analyze", []),
    (" /help ", "help", []),
    ("/", None, []),
])
def test_slash_commands_unchanged(text, expected_cmd, expected_args) -> None:
    assert _msg(text).get_command_and_args() == (expected_cmd, expected_args)


@pytest.mark.parametrize("text", ["统计", "大牛市来了", ""])
def test_unrelated_text_is_not_a_command(text) -> None:
    assert _msg(text).get_command_and_args() == (None, [])


def test_is_command_agrees_with_parsing() -> None:
    assert _msg("分析 600519").is_command() is True
    assert _msg("分析一下大盘").is_command() is False
