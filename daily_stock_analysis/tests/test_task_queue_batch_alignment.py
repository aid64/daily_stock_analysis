"""
A blank code in a batch must not shift every later target by one.

submit_tasks_batch builds canonical_codes from stock_codes, then indexes
targets_by_index with the position in canonical_codes. The old loop was:

    normalized = resolve_index_stock_code_for_analysis(code)
    if normalized:
        canonical_codes.append(normalized)

A blank or whitespace-only code resolves to "" and was silently dropped, so
canonical_codes became shorter than stock_codes and every later target landed on
the wrong code. Measured with ["", "600519", "000001"] and targets_by_index={1:
csi930955}: canonical_codes came out ["csi930955", "000001"], so 000001 inherited
the index target meant for 600519 and would run the whole pipeline as an index.

submit_task already rejected blanks (ValueError at line 416); the batch path did
not. It does now, and canonical_codes keeps one entry per input so indices stay
aligned even if the policy changes later.
"""

from __future__ import annotations

import pytest

from src.services.task_queue import AnalysisTaskQueue


class _IndexTarget:
    """Minimal stand-in for a parsed index target.

    The real object carries more fields the pipeline reads (display_code among
    them); without them the worker raises and the task never appears in
    `accepted`, which would make an alignment assertion look like a product bug.
    """

    canonical_id = "csi930955"
    asset_type = "index"
    display_code = "csi930955"
    name = "测试指数"
    unsupported_reason = None


@pytest.fixture
def queue():
    q = AnalysisTaskQueue(max_workers=1)
    yield q
    q.shutdown()


def test_blank_code_is_rejected_in_batch(queue) -> None:
    with pytest.raises(ValueError) as excinfo:
        queue.submit_tasks_batch(["", "600519"])
    assert "不能为空" in str(excinfo.value)


def test_whitespace_only_code_is_rejected(queue) -> None:
    with pytest.raises(ValueError):
        queue.submit_tasks_batch(["   ", "600519"])


def test_blank_code_does_not_shift_targets(queue) -> None:
    """The regression: a blank at index 0 must not move target 1 onto code 1."""
    with pytest.raises(ValueError):
        queue.submit_tasks_batch(
            ["", "600519", "000001"],
            analysis_targets=[None, _IndexTarget(), None],
        )


def test_no_task_is_created_when_a_blank_is_present(queue) -> None:
    before = len(queue.list_all_tasks(limit=100))
    with pytest.raises(ValueError):
        queue.submit_tasks_batch(["600519", "", "000001"])
    after = len(queue.list_all_tasks(limit=100))
    assert after == before, "a rejected batch must not leave tasks behind"


def test_normal_batch_still_submits(queue) -> None:
    accepted, duplicates = queue.submit_tasks_batch(["600519", "000001"])
    assert len(accepted) == 2
    assert not duplicates


def test_targets_stay_aligned_without_blanks(queue) -> None:
    """The target must land on the code at the same position, nothing else.

    Asserted on the returned TaskInfo list by index, not by re-querying after
    execution: these tasks actually run, and a worker failure would remove the
    entry and turn an alignment check into a flaky pipeline test.
    """
    accepted, _ = queue.submit_tasks_batch(
        ["600519", "000001"],
        analysis_targets=[_IndexTarget(), None],
    )
    assert len(accepted) == 2
    assert accepted[0].analysis_target is not None
    assert accepted[1].analysis_target is None
