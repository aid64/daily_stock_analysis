"""
A tool failure must tell the model what kind of failure it was.

execute_runner_tool_call caught every exception and serialised {"error": str(e)}.
Measured:

  raise ValueError()        -> {"error": ""}
  raise KeyError("missing") -> {"error": "'missing'"}

The first is empty - the model sees a failure with no reason and retries the same
call. The second drops the exception type entirely: str(KeyError("k")) is just the
quoted key, so nothing distinguishes a missing argument from an internal fault.

The payload now carries the type in both the message and a separate field.
"""

from __future__ import annotations

import json

import pytest

from src.agent.tools.execution import execute_runner_tool_call


class _Call:
    name = "demo"
    arguments: dict = {}


class _Registry:
    def __init__(self, exc):
        self._exc = exc

    def execute(self, name, **kwargs):
        raise self._exc


def _run(exc):
    _call, res_str, ok, _dur, _cached, _guard = execute_runner_tool_call(
        tool_call=_Call(), tool_registry=_Registry(exc)
    )
    return json.loads(res_str), ok


def test_exception_without_message_still_names_its_type() -> None:
    payload, ok = _run(ValueError())
    assert ok is False
    assert payload["error"] == "ValueError"
    assert payload["error_type"] == "ValueError"


def test_key_error_keeps_its_type() -> None:
    payload, ok = _run(KeyError("missing_key"))
    assert ok is False
    assert payload["error_type"] == "KeyError"
    assert "KeyError" in payload["error"]
    assert "missing_key" in payload["error"]


def test_message_is_preserved_alongside_the_type() -> None:
    payload, _ = _run(RuntimeError("upstream 502"))
    assert payload["error"] == "RuntimeError: upstream 502"
    assert payload["error_type"] == "RuntimeError"


def test_error_is_never_an_empty_string() -> None:
    # The regression: {"error": ""} left the model with nothing to act on.
    for exc in (ValueError(), KeyError("k"), RuntimeError(), OSError()):
        payload, _ = _run(exc)
        assert payload["error"], f"empty error for {type(exc).__name__}"
        assert payload["error_type"] == type(exc).__name__


def test_successful_call_is_unchanged() -> None:
    class OkRegistry:
        def execute(self, name, **kwargs):
            return {"value": 42}

    _call, res_str, ok, _dur, _cached, _guard = execute_runner_tool_call(
        tool_call=_Call(), tool_registry=OkRegistry()
    )
    assert ok is True
    assert json.loads(res_str) == {"value": 42}
