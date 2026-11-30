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


class _RecordingExecutor:
    """Record submissions without running them.

    2026-11-30 修：这个 fixture 原先用真实 AnalysisTaskQueue + 真实线程池，
    submit_tasks_batch 会把每个任务真正丢进 worker，_execute_task 跑完整分析
    流水线（需要 LLM API Key）。单独跑 6 个用例要 1713 秒（28 分钟），全量
    并发环境下则出现 5 failed / 6 error。

    本文件测的是「批量提交后的对齐关系」——canonical_codes 与 targets_by_index
    是否错位——这完全由 submit_tasks_batch 在建任务时的同步逻辑决定，与任务
    是否真正执行无关。因此这里只记录、不执行。

    两个错误方向都已排除：
      - 立即返回已完成 Future：submit_tasks_batch 依赖 _execute_task 清理
        _analyzing_stocks，立即返回会让 accepted 为空（4 个断言失败）。
      - 同步调用 fn：_execute_task 完成时会 _cleanup_old_tasks()，把刚创建的
        任务删掉，accepted 里的 task_info 随之失效（同样 4 个断言失败）。
    正确做法是提交即返回未完成的 Future，不触发任何执行。
    """

    def __init__(self) -> None:
        self.submitted: list = []

    def submit(self, fn, *args, **kwargs):
        from concurrent.futures import Future

        self.submitted.append((fn, args, kwargs))
        return Future()  # 未完成：不执行，也不触发清理

    def shutdown(self, wait: bool = True) -> None:
        return None


@pytest.fixture
def queue():
    # AnalysisTaskQueue 是单例（__new__ 返回 cls._instance，__init__ 有
    # _initialized 守卫），所以每个用例拿到的是同一个实例，_analyzing_stocks
    # 会在用例之间残留。原测试靠真实 worker 执行完清理去重表，改用记录型
    # executor 后必须自己清，否则第 3 个用例起提交同一代码会被判重复，
    # accepted 为空（实测 4 个断言失败）。
    q = AnalysisTaskQueue(max_workers=1)
    with q._data_lock:
        q._tasks.clear()
        q._analyzing_stocks.clear()
        q._futures.clear()
    q._executor = _RecordingExecutor()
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
