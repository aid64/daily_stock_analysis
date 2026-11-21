'''Regression tests for the inline reference check in scripts/check_docs.py.'''

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'check_docs.py'
PROJECT_ROOT = SCRIPT.parents[1]
SUMMARY = re.compile(
    r'\[docs-refs\] docs=(\d+) refs=(\d+) runtime=(\d+) '
    r'skipped=(\d+) unresolved=(\d+)'
)
KEYS = ('docs', 'refs', 'runtime', 'skipped', 'unresolved')


def _run(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env['PYTHONIOENCODING'] = 'utf-8'
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding='utf-8',
        env=env,
        check=False,
    )


def _stats(result: subprocess.CompletedProcess) -> dict:
    match = SUMMARY.search(result.stdout or '')
    assert match, 'missing summary: ' + (result.stdout or '') + (result.stderr or '')
    return dict(zip(KEYS, [int(x) for x in match.groups()]))


def _reported(result: subprocess.CompletedProcess) -> list:
    return [
        line for line in (result.stdout or '').splitlines()
        if line.startswith('  - ')
    ]


def test_report_mode_never_blocks() -> None:
    result = _run('--refs')
    assert result.returncode == 0
    assert _stats(result)['docs'] > 0


def test_strict_mode_follows_unresolved_count() -> None:
    result = _run('--strict-refs')
    assert result.returncode == (1 if _stats(result)['unresolved'] else 0)


def test_reference_counts_are_consistent() -> None:
    stats = _stats(_run('--refs'))
    assert stats['refs'] >= stats['runtime']
    assert stats['refs'] >= stats['unresolved']


def test_alternative_and_artifact_tokens_are_skipped() -> None:
    reported = _reported(_run('--refs'))
    offenders = [
        line for line in reported
        if '600519/SH600519' in line or 'build/lib' in line
    ]
    assert not offenders, offenders


def test_gate_still_passes() -> None:
    result = _run('--check')
    assert result.returncode == 0, (result.stdout or '') + (result.stderr or '')


def test_runtime_and_external_artifact_tokens_are_skipped() -> None:
    reported = _reported(_run('--refs'))
    offenders = [
        line for line in reported
        if 'paper_tracking/current_plan.json' in line
        or 'file_fold/calendar.json' in line
    ]
    assert not offenders, offenders


def test_history_marked_lines_are_skipped() -> None:
    reported = _reported(_run('--refs'))
    offenders = [
        line for line in reported
        if 'bot/platforms/discord.py' in line
    ]
    assert not offenders, offenders


def test_documentation_standard_has_no_unresolved_refs() -> None:
    reported = _reported(_run('--refs'))
    offenders = [
        line for line in reported
        if 'DOCUMENTATION-STANDARD.md' in line
    ]
    assert not offenders, offenders
