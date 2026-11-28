"""Regression: background task intervals must count from task completion.

last_run used to be written only when the task started, so the interval was
measured from launch. Any task that ran longer than its own interval was then
immediately due again on the next poll, and ran back to back with no gap at all.

Measured before the fix with interval=1s and a 2s task: triggers every 2.10s,
i.e. exactly the task duration and independent of the configured interval.
"""

from __future__ import annotations

import threading
import time

from src.scheduler import Scheduler


def _run_polls(scheduler: Scheduler, seconds: float, poll: float = 0.05) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        scheduler._run_background_tasks()
        time.sleep(poll)


def test_interval_counts_from_completion_not_start():
    """A 0.4s task with a 0.3s interval must wait 0.3s after finishing."""
    runs: list[float] = []
    lock = threading.Lock()

    def _task() -> None:
        with lock:
            runs.append(time.time())
        time.sleep(0.4)

    scheduler = Scheduler(register_signals=False)
    scheduler.add_background_task(_task, interval_seconds=30,
                                  run_immediately=False, name='probe')
    entry = scheduler._background_tasks[0]
    # add_background_task clamps below the 30s poll floor; force the value under test.
    entry['interval_seconds'] = 0.3
    entry['last_run'] = time.time()

    _run_polls(scheduler, seconds=2.0)
    time.sleep(0.6)

    assert len(runs) >= 2, 'task should have run at least twice'
    gaps = [runs[i] - runs[i - 1] for i in range(1, len(runs))]
    # 0.4s task + 0.3s interval = 0.7s. Before the fix this was 0.4s.
    assert all(gap >= 0.6 for gap in gaps), f'gaps must include the interval: {gaps}'


def test_last_run_advances_after_completion():
    """last_run must be stamped when the task finishes, not when it starts."""
    scheduler = Scheduler(register_signals=False)
    scheduler.add_background_task(lambda: time.sleep(0.3), interval_seconds=30,
                                  run_immediately=True, name='probe')
    entry = scheduler._background_tasks[0]
    started_at = entry['last_run']
    time.sleep(0.8)

    assert entry['thread'] is None, 'task should have finished'
    assert entry['last_run'] > started_at, 'last_run must move to the completion time'
