"""
A parameter default repeated inside "x or DEFAULT" must stay in sync.

The pattern `top: int = 12` followed by `int(top or 12)` states the same default
twice. Changing one and not the other is silent: the signature advertises one
number, the body falls back to another whenever the caller passes None or 0.

These are not bugs today - all six sites clamp with max(1, ...) so 0 was never a
meaningful input. The test exists so a future default change has to touch both
places or fail here.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"


def _or_defaults(path: Path):
    """Yield (func_name, param, signature_default, or_default, lineno)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        args = node.args
        defaults = list(args.defaults) + [d for d in args.kw_defaults if d is not None]
        named = args.args + args.kwonlyargs
        sig = {}
        for arg, dflt in zip(named[len(named) - len(defaults):], defaults):
            if isinstance(dflt, ast.Constant) and isinstance(dflt.value, int):
                sig[arg.arg] = dflt.value
        if not sig:
            continue
        for sub in ast.walk(node):
            if not isinstance(sub, ast.BoolOp) or not isinstance(sub.op, ast.Or):
                continue
            if len(sub.values) != 2:
                continue
            left, right = sub.values
            if not isinstance(left, ast.Name) or left.id not in sig:
                continue
            if isinstance(right, ast.Constant) and isinstance(right.value, int):
                yield node.name, left.id, sig[left.id], right.value, sub.lineno


def _collect():
    found = []
    for path in SRC.rglob("*.py"):
        try:
            for item in _or_defaults(path):
                found.append((path, item))
        except SyntaxError:
            continue
    return found


SITES = _collect()


def test_sites_were_found() -> None:
    assert SITES, "expected at least one x-or-default site; did the scan break?"


@pytest.mark.parametrize("path,item", SITES, ids=lambda v: getattr(v, "name", None))
def test_or_default_equals_signature_default(path, item) -> None:
    func, param, sig_default, or_default, lineno = item
    assert or_default == sig_default, (
        f"{path.name}:{lineno} {func}(): {param} defaults to {sig_default} in the "
        f"signature but falls back to {or_default} in `{param} or {or_default}`"
    )
