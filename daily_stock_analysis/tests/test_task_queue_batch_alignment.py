"""
A blank code in a batch must not shift later targets - and must not fail the batch.

submit_tasks_batch builds canonical_codes from stock_codes, then looks up
targets_by_index by position in canonical_codes. The old loop dropped blank codes,
so canonical_codes came out shorter and every later target moved up one position:

  stock_codes = ["", "600519", "000001"], targets_by_index = {1: csi930955}
  canonical_codes = ["csi930955", "000001"]
  -> 000001 inherited the index target meant for 600519

My first fix kept the alignment but rejected the whole batch with ValueError. That
broke an existing contract: test_analysis_api_contract.py asserts blanks are
IGNORED, and rejecting means one stray blank line in a pasted list kills every code
in it. The full suite caught it - the targeted run did not, because the contract test
lives in a file I never ran.

Now: canonical_codes keeps one entry per input so positions stay aligned, and the
loop skips blank codes instead of rejecting the batch.
"""

from __future__ import annotations

import pytest

from src.services.task_queue import AnalysisTaskQueue


class _IndexTarget:
    """Minimal stand-in for a parsed index target.

    The real object carries fields the pipeline reads (display_code among them);
    without them the worker raises and the task never reaches `accepted`, which
    would make an alignment assertion look like a product bug.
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


def test_blank_code_is_skipped_not_rejected(queue) -> None:
    """The existing contract: blanks are ignored, the rest still submit."""
    accepted, duplicates = queue.submit_tasks_batch(["600519", "   "])
    assert [t.stock_code for t in accepted] == ["600519"]
    assert duplicates == []


def test_leading_blank_does_not_reject_the_batch(queue) -> None:
    accepted, _ = queue.submit_tasks_batch(["", "600519"])
    assert [t.stock_code for t in accepted] == ["600519"]


def test_blank_code_does_not_shift_targets(queue) -> None:
    """The regression: a blank at index 0 must not move target 1 onto code 1.

    A code carrying an index target is stored under the target canonical id
    (csi930955), not the raw input - that is existing behaviour. What matters here
    is that the blank did not shift the mapping: index 1 keeps its index target and
    index 2 (000001) stays a plain stock with no target.
    """
    accepted, _ = queue.submit_tasks_batch(
        ["", "600519", "000001"],
        analysis_targets=[None, _IndexTarget(), None],
    )
    codes = [t.stock_code for t in accepted]
    assert "csi930955" in codes, f"index target lost: {codes}"
    assert "000001" in codes, f"stock after the blank was lost: {codes}"
    by_code = {t.stock_code: t for t in accepted}
    assert by_code["csi930955"].analysis_target is not None
    # 000001 must NOT have inherited the index target meant for 600519.
    assert by_code["000001"].analysis_target is None
    assert by_code["000001"].dedupe_key == "000001"


def test_no_task_is_created_for_a_blank_code(queue) -> None:
    accepted, _ = queue.submit_tasks_batch(["600519", "", "000001"])
    codes = sorted(t.stock_code for t in accepted)
    assert codes == ["000001", "600519"]
    assert all(c for c in codes)


def test_normal_batch_still_submits(queue) -> None:
    accepted, duplicates = queue.submit_tasks_batch(["600519", "000001"])
    assert len(accepted) == 2
    assert not duplicates


def test_targets_stay_aligned_without_blanks(queue) -> None:
    accepted, _ = queue.submit_tasks_batch(
        ["600519", "000001"],
        analysis_targets=[_IndexTarget(), None],
    )
    assert len(accepted) == 2
    assert accepted[0].analysis_target is not None
    assert accepted[1].analysis_target is None
