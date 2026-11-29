"""
ToolParameter.required was declared but never enforced.

ToolRegistry.execute called handler(**kwargs) directly, so parameter declarations
were documentation only. Measured:

  missing required  -> TypeError: handler() missing 1 required positional argument:
                       'stock_code'
  unknown parameter -> TypeError: handler() got an unexpected keyword argument
                       'bogus'

Both leak the internal function signature and neither tells the model which declared
parameter it should supply or what the accepted set is. execute_runner_tool_call now
serialises the type, so the model would at least see "TypeError" - but it still would
not know what to fix.

The registry now validates against the declaration first and raises ValueError with
the offending names.
"""

from __future__ import annotations

import pytest

from src.agent.tools.registry import ToolDefinition, ToolParameter, ToolRegistry


def _registry(calls):
    def handler(stock_code, days=60):
        calls.append((stock_code, days))
        return {"ok": True, "stock_code": stock_code, "days": days}

    reg = ToolRegistry()
    reg.register(ToolDefinition(
        name="demo",
        description="d",
        parameters=[
            ToolParameter(
                name="stock_code", type="string", description="code", required=True,
            ),
            ToolParameter(
                name="days", type="integer", description="days",
                required=False, default=60,
            ),
        ],
        handler=handler,
        category="data",
    ))
    return reg


def test_missing_required_parameter_names_it() -> None:
    calls = []
    reg = _registry(calls)
    with pytest.raises(ValueError) as excinfo:
        reg.execute("demo", days=5)
    message = str(excinfo.value)
    assert "stock_code" in message
    assert "required" in message
    assert calls == [], "the handler must not run with missing arguments"


def test_unknown_parameter_lists_the_accepted_set() -> None:
    calls = []
    reg = _registry(calls)
    with pytest.raises(ValueError) as excinfo:
        reg.execute("demo", stock_code="600519", bogus=1)
    message = str(excinfo.value)
    assert "bogus" in message
    assert "stock_code" in message
    assert calls == []


def test_valid_call_still_runs() -> None:
    calls = []
    reg = _registry(calls)
    out = reg.execute("demo", stock_code="600519")
    assert out["ok"] is True
    assert calls == [("600519", 60)]


def test_optional_parameter_may_be_omitted() -> None:
    calls = []
    reg = _registry(calls)
    reg.execute("demo", stock_code="600519", days=30)
    assert calls == [("600519", 30)]


def test_unknown_tool_still_raises_key_error() -> None:
    reg = _registry([])
    with pytest.raises(KeyError):
        reg.execute("nope")


def test_tool_without_declared_parameters_is_unaffected() -> None:
    def handler(**kwargs):
        return kwargs

    reg = ToolRegistry()
    reg.register(ToolDefinition(
        name="freeform", description="d", parameters=[], handler=handler,
        category="data",
    ))
    assert reg.execute("freeform", anything=1) == {"anything": 1}
