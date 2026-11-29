"""
A malformed provider response should say what was wrong, not "list index out of range".

_parse_litellm_response indexed response.choices[0] with no guard. Measured:

  choices = []      -> IndexError: list index out of range
  choices = None    -> TypeError: NoneType is not subscriptable
  no choices attr   -> AttributeError
  message without tool_calls -> AttributeError

call_completion wraps each model attempt in `except Exception`, so none of these
crashed the process - they all fell through to "All LLM models failed. Last error:
list index out of range". That message tells an operator nothing about whether the
provider returned an empty choice list, a moderation block, or the adapter had a bug.

Now the shape is checked explicitly and a named error carries the model and the
response type. Missing tool_calls was also a plain AttributeError and is now treated
as "no tool calls", which is what the provider means.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from src.agent.llm_adapter import LLMResponseShapeError, LLMToolAdapter


def _adapter() -> LLMToolAdapter:
    return LLMToolAdapter.__new__(LLMToolAdapter)


def _msg(content="hi", tool_calls=None, reasoning=None):
    ns = SimpleNamespace(content=content)
    if tool_calls is not None:
        ns.tool_calls = tool_calls
    if reasoning is not None:
        ns.reasoning_content = reasoning
    return ns


@pytest.mark.parametrize("response", [
    SimpleNamespace(choices=[]),
    SimpleNamespace(choices=None),
    SimpleNamespace(),
])
def test_missing_choices_raises_a_named_error(response) -> None:
    with pytest.raises(LLMResponseShapeError) as excinfo:
        _adapter()._parse_litellm_response(response, "gpt-4")
    message = str(excinfo.value)
    assert "gpt-4" in message, "the error must name the model"
    assert "no choices" in message


def test_choice_without_message_raises_a_named_error() -> None:
    with pytest.raises(LLMResponseShapeError) as excinfo:
        _adapter()._parse_litellm_response(SimpleNamespace(choices=[SimpleNamespace()]), "m")
    assert "without a message" in str(excinfo.value)


def test_message_without_tool_calls_is_not_an_error() -> None:
    # A provider that returns plain text simply omits the attribute.
    out = _adapter()._parse_litellm_response(
        SimpleNamespace(choices=[SimpleNamespace(message=_msg(content="hello"))]), "m"
    )
    assert out.content == "hello"
    assert out.tool_calls == []


def test_null_content_is_preserved_not_treated_as_missing() -> None:
    out = _adapter()._parse_litellm_response(
        SimpleNamespace(choices=[SimpleNamespace(message=_msg(content=None))]), "m"
    )
    assert out.content is None


def test_tool_calls_are_still_parsed() -> None:
    fn = SimpleNamespace(name="get_quote", arguments='{"code": "600519"}')
    tc = SimpleNamespace(id="call_1", function=fn)
    out = _adapter()._parse_litellm_response(
        SimpleNamespace(choices=[SimpleNamespace(message=_msg(tool_calls=[tc]))]), "m"
    )
    assert len(out.tool_calls) == 1
    assert out.tool_calls[0].name == "get_quote"
    assert out.tool_calls[0].arguments == {"code": "600519"}


def test_invalid_tool_arguments_do_not_raise() -> None:
    fn = SimpleNamespace(name="x", arguments="{not json")
    tc = SimpleNamespace(id="c", function=fn)
    out = _adapter()._parse_litellm_response(
        SimpleNamespace(choices=[SimpleNamespace(message=_msg(tool_calls=[tc]))]), "m"
    )
    assert out.tool_calls[0].arguments == {"raw": "{not json"}
