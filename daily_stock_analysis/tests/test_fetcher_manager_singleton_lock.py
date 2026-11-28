"""
The three DataFetcherManager singletons must reset under their own lock.

agent/tools/data_tools.py and services/history_loader.py each keep
a process-wide manager built with double-checked locking. Constructing one costs
5.6-8.9s, so the window between "checked None" and "assigned" is enormous by
concurrency standards.

events.py reset the global with a bare assignment while the other two held the
lock. A reset landing inside that window leaves the caller holding an instance that
the next caller no longer sees: two managers, two circuit breakers, two caches, in
one process.
"""

from __future__ import annotations

import ast
import inspect
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"

# events.py no longer owns a singleton - it delegates to data_tools (one instance
# per process, one reset path). Its own functions therefore have no lock to check;
# the guard that matters there is the sharing test in
# tests/test_fetcher_manager_singleton_shared.py.
SITES = [
    ("agent/tools/data_tools.py", "_get_fetcher_manager", "reset_fetcher_manager"),
    ("services/history_loader.py", "_get_fetcher_manager", None),
]


@pytest.mark.parametrize("rel,getter,resetter", SITES)
def test_getter_uses_double_checked_locking(rel, getter, resetter) -> None:
    path = SRC / rel
    if not path.exists():
        pytest.skip(f"{rel} not present")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    fn = next((n for n in ast.walk(tree)
               if isinstance(n, ast.FunctionDef) and n.name == getter), None)
    assert fn is not None, f"{getter} missing from {rel}"
    # outer `if ... is None:` containing a `with`, containing another `if`
    outer = [s for s in fn.body if isinstance(s, ast.If)]
    assert outer, f"{getter} has no guard in {rel}"
    assert any(isinstance(s, ast.With) for s in ast.walk(outer[0])), (
        f"{getter} in {rel} does not take a lock before building"
    )


@pytest.mark.parametrize("rel,getter,resetter", SITES)
def test_resetter_holds_the_lock(rel, getter, resetter) -> None:
    if resetter is None:
        pytest.skip(f"{rel} has no reset function")
    path = SRC / rel
    if not path.exists():
        pytest.skip(f"{rel} not present")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    fn = next((n for n in ast.walk(tree)
               if isinstance(n, ast.FunctionDef) and n.name == resetter), None)
    assert fn is not None, f"{resetter} missing from {rel}"
    bare = [s for s in fn.body
            if isinstance(s, ast.Assign)
            and isinstance(s.value, ast.Constant)
            and s.value.value is None]
    msg = (
        f"{resetter} in {rel} clears the singleton outside any lock; "
        "the getter uses double-checked locking, so this races with a 5-9s "
        "construction"
    )
    assert not bare, msg
