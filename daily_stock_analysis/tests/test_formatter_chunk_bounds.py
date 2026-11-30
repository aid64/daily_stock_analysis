"""
A nan chunk budget slipped past the size guard and died in a slice.

All three truncation helpers guarded with a lower bound:

    if max_bytes < MIN_MAX_BYTES:
        raise ValueError(f"max_bytes={max_bytes} < {MIN_MAX_BYTES} ...")

nan < 40 is False, so nan passed the guard and reached the slicing code, where
it raised:

  TypeError: slice indices must be integers or None or have an __index__ method

That message names neither the parameter nor the caller. The guard already
existed and already produced a good message for 0 and negatives - it just could
not see nan.
"""

from __future__ import annotations

import pytest

from src.formatters import (
    _chunk_by_max_bytes,
    _chunk_by_max_words,
    chunk_markdown_preserving_blocks,
)

TEXT = "hello world " * 50


@pytest.mark.parametrize(
    "call,param",
    [
        (lambda v: _chunk_by_max_bytes(TEXT, v), "max_bytes"),
        (lambda v: _chunk_by_max_words(TEXT, v), "max_words"),
        (lambda v: chunk_markdown_preserving_blocks(TEXT, max_units=v), "max_units"),
    ],
)
def test_nan_budget_names_the_parameter(call, param) -> None:
    with pytest.raises(ValueError) as excinfo:
        call(float("nan"))
    assert param in str(excinfo.value)
    # The bare slicing error must be gone.
    assert not isinstance(excinfo.value, TypeError)


@pytest.mark.parametrize(
    "call,param",
    [
        (lambda v: _chunk_by_max_bytes(TEXT, v), "max_bytes"),
        (lambda v: _chunk_by_max_words(TEXT, v), "max_words"),
    ],
)
@pytest.mark.parametrize("value", [0, -5])
def test_non_positive_budget_keeps_its_message(call, param, value) -> None:
    with pytest.raises(ValueError) as excinfo:
        call(value)
    assert param in str(excinfo.value)


def test_valid_budget_still_chunks() -> None:
    assert len(_chunk_by_max_bytes(TEXT, 100)) > 1
    assert len(_chunk_by_max_words(TEXT, 20)) > 1
    assert len(chunk_markdown_preserving_blocks(TEXT, max_units=100)) >= 1
