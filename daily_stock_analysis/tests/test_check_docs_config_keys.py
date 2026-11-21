'''Regression tests for the config-key drift check in check_docs.py.'''

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'check_docs.py'
PROJECT_ROOT = SCRIPT.parents[1]
SUMMARY = re.compile(
    r'\[docs-config\] env=(\d+) docs=(\d+) doc_keys=(\d+) '
    r'stale=(\d+) gap=(\d+) undocumented=(\d+)'
)
KEYS = ('env', 'docs', 'doc_keys', 'stale', 'gap', 'undocumented')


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


def test_report_mode_never_blocks() -> None:
    result = _run('--config-keys')
    assert result.returncode == 0
    assert _stats(result)['env'] > 0


def test_strict_mode_follows_drift_count() -> None:
    result = _run('--strict-config-keys')
    stats = _stats(result)
    drift = stats['stale'] + stats['gap']
    assert result.returncode == (1 if drift else 0)


def test_prefix_and_plural_tokens_are_not_reported() -> None:
    result = _run('--config-keys')
    reported = [
        line for line in (result.stdout or '').splitlines()
        if line.startswith('  - ')
    ]
    offenders = [
        line for line in reported
        if 'FEISHU_' in line or '_KEYS ::' in line
    ]
    assert not offenders, offenders


def test_undocumented_definition_is_plain_text() -> None:
    result = _run('--config-keys')
    stats = _stats(result)
    assert stats['env'] > 0
    assert stats['undocumented'] <= stats['env']
    assert 'backtick_only=' in (result.stdout or '')
