# -*- coding: utf-8 -*-
"""runner 交易日判定的三条路径单测：本地日历、tushare 回退、双路都不通时的兜底。

既有单测测的是 src/core/trading_calendar.py 那个模块，不是 runner 里的这个函数；
这里的三个路径此前一条都没有被覆盖。全部离线：两个外部依赖都用假模块替掉，
tushare 路径的 .env 指向临时目录。
"""
import importlib.util
import sys
import types
from datetime import date
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUNNER_PATH = PROJECT_ROOT / 'scripts' / 'compare_deck_runner.py'


def _load_runner():
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    spec = importlib.util.spec_from_file_location('cdr_calendar_ut', str(RUNNER_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def runner():
    return _load_runner()


@pytest.fixture(autouse=True)
def _reset_cache(runner):
    runner._CAL_CACHE.clear()
    yield
    runner._CAL_CACHE.clear()


class _Col:
    def __init__(self, value):
        self.iloc = [value]


class _TushareApi:
    def __init__(self, is_open):
        self._is_open = is_open
        self.calls = 0

    def trade_cal(self, **kwargs):
        self.calls += 1
        return {'is_open': _Col(self._is_open)}


class _LocalCalendar:
    def __init__(self, verdict):
        self._verdict = verdict
        self.calls = 0

    def is_session(self, timestamp):
        self.calls += 1
        return self._verdict


def _fake_tushare(is_open):
    api = _TushareApi(is_open)
    module = types.ModuleType('tushare')
    module.pro_api = lambda token: api
    return module, api


def _fake_local(verdict):
    calendar = _LocalCalendar(verdict)
    module = types.ModuleType('exchange_calendars')
    module.get_calendar = lambda name: calendar
    return module, calendar


def _block(monkeypatch, name):
    monkeypatch.setitem(sys.modules, name, None)


def _write_env(tmp_path):
    (tmp_path / '.env').write_text('TUSHARE_TOKEN=fake', encoding='utf-8')


def test_weekend_is_false_when_both_sources_blocked(runner, monkeypatch):
    _block(monkeypatch, 'exchange_calendars')
    _block(monkeypatch, 'tushare')
    assert runner.is_exchange_trading_day(date(2026, 11, 21)) is False


def test_local_calendar_true_is_used(runner, monkeypatch):
    module, calendar = _fake_local(True)
    monkeypatch.setitem(sys.modules, 'exchange_calendars', module)
    assert runner.is_exchange_trading_day(date(2026, 11, 18)) is True
    assert calendar.calls == 1


def test_local_calendar_false_is_used(runner, monkeypatch):
    module, calendar = _fake_local(False)
    monkeypatch.setitem(sys.modules, 'exchange_calendars', module)
    assert runner.is_exchange_trading_day(date(2026, 10, 1)) is False


def test_local_verdict_is_cached(runner, monkeypatch):
    module, calendar = _fake_local(True)
    monkeypatch.setitem(sys.modules, 'exchange_calendars', module)
    runner.is_exchange_trading_day(date(2026, 11, 18))
    runner.is_exchange_trading_day(date(2026, 11, 18))
    assert calendar.calls == 1


def test_fallback_to_tushare_open(runner, monkeypatch, tmp_path):
    _block(monkeypatch, 'exchange_calendars')
    module, api = _fake_tushare('1')
    monkeypatch.setitem(sys.modules, 'tushare', module)
    _write_env(tmp_path)
    monkeypatch.setattr(runner, 'PROJECT_DIR', tmp_path)
    assert runner.is_exchange_trading_day(date(2026, 11, 18)) is True
    assert api.calls == 1


def test_fallback_to_tushare_closed(runner, monkeypatch, tmp_path):
    _block(monkeypatch, 'exchange_calendars')
    module, api = _fake_tushare('0')
    monkeypatch.setitem(sys.modules, 'tushare', module)
    _write_env(tmp_path)
    monkeypatch.setattr(runner, 'PROJECT_DIR', tmp_path)
    assert runner.is_exchange_trading_day(date(2026, 10, 1)) is False
    assert api.calls == 1


def test_both_sources_blocked_falls_back_to_weekday(runner, monkeypatch):
    _block(monkeypatch, 'exchange_calendars')
    _block(monkeypatch, 'tushare')
    assert runner.is_exchange_trading_day(date(2026, 10, 1)) is True


def test_local_calendar_2027_out_of_bounds_uses_sse_cache(runner, monkeypatch, tmp_path):
    import json
    import pandas as pd

    class _BoundedCalendar:
        last_session = pd.Timestamp('2026-12-31')

        def is_session(self, timestamp):
            raise ValueError(f'date out of bounds: {timestamp}')

    module = types.ModuleType('exchange_calendars')
    module.get_calendar = lambda name: _BoundedCalendar()
    monkeypatch.setitem(sys.modules, 'exchange_calendars', module)
    _block(monkeypatch, 'tushare')
    cache_dir = tmp_path / 'output'
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / 'sse_trade_cal_cache.json').write_text(
        json.dumps({'2027': {'20270101': 0, '20270104': 1}}),
        encoding='utf-8',
    )
    monkeypatch.setattr(runner, 'PROJECT_DIR', tmp_path)
    assert runner.is_exchange_trading_day(date(2027, 1, 1)) is False
    assert runner.is_exchange_trading_day(date(2027, 1, 4)) is True
