"""
The fetcher manager must be one instance across the whole process.

Two modules each kept their own module-level singleton:
src/agent/events.py and src/agent/tools/data_tools.py. The code looked identical
- same variable name, same double-checked locking - but they were separate globals,
so each returned a different object. Measured: id() differed, and building the
second one cost another 21.57s (it initialises 8 data sources).

Three consequences, the last one being the real bug:

  1. the constructor ran twice per process instead of once;
  2. circuit breakers and quote caches were per-instance, so a source tripped in
     one manager kept being hammered by the other;
  3. system_config_service._reload_runtime_singletons() only reset the data_tools
     copy. After a WebUI config save the tool path picked up the new Config while
     the alert monitor kept using a manager built against the old one - silently,
     with no error anywhere.

events.py now delegates to data_tools, and its reset does too.
"""

from __future__ import annotations

import inspect

from src.agent import events
from src.agent.tools import data_tools, market_tools
from src.services import history_loader


def test_both_getters_return_the_same_object() -> None:
    # The whole point. Skip the build cost by fetching once and comparing.
    a = events._get_fetcher_manager()
    b = data_tools._get_fetcher_manager()
    assert a is b


def test_second_getter_does_not_rebuild() -> None:
    events._get_fetcher_manager()
    first = events._get_fetcher_manager()
    second = data_tools._get_fetcher_manager()
    assert first is second


def test_reset_from_data_tools_clears_the_events_view() -> None:
    # This is the WebUI config-reload path: it calls the data_tools reset. Before
    # the fix the events module kept serving the stale manager forever.
    before = events._get_fetcher_manager()
    data_tools.reset_fetcher_manager()
    after = events._get_fetcher_manager()
    assert after is not before


def test_reset_from_events_clears_the_data_tools_view() -> None:
    before = data_tools._get_fetcher_manager()
    events.reset_fetcher_manager()
    after = data_tools._get_fetcher_manager()
    assert after is not before


def test_market_tools_shares_the_same_object() -> None:
    # Fourth site, and the worst shape: market_tools had no singleton at all, so
    # every call to get_market_indices or get_sector_rankings constructed a new
    # manager (22.72s measured). Two tool calls in one agent turn cost 45s of pure
    # construction.
    a = data_tools._get_fetcher_manager()
    b = market_tools._get_fetcher_manager()
    assert a is b


def test_market_tools_repeated_calls_do_not_rebuild() -> None:
    first = market_tools._get_fetcher_manager()
    second = market_tools._get_fetcher_manager()
    assert first is second


def test_history_loader_shares_the_same_object() -> None:
    # Third site with the same defect: history_loader kept its own _fetcher_singleton.
    # It only pays memory and a second circuit-breaker set rather than a second
    # construction, but it is the same object and the same job - a network daily-bar
    # fallback - so it belongs on the shared instance.
    a = data_tools._get_fetcher_manager()
    b = history_loader._get_fetcher_manager()
    assert a is b


def test_all_four_getters_agree() -> None:
    a = events._get_fetcher_manager()
    b = data_tools._get_fetcher_manager()
    c = history_loader._get_fetcher_manager()
    d = market_tools._get_fetcher_manager()
    assert a is b is c is d


def test_history_loader_does_not_keep_its_own_singleton() -> None:
    source = inspect.getsource(history_loader)
    assignments = [
        line for line in source.splitlines()
        if "_fetcher_singleton" in line
        and not line.lstrip().startswith("#")
        and "=" in line
    ]
    assert not assignments, (
        "history_loader.py must not hold its own manager singleton: " + repr(assignments)
    )


def test_events_does_not_keep_its_own_singleton() -> None:
    # A regression guard on the shape of the fix: if someone reintroduces a
    # module-level global here, the two views diverge again.
    # Check assignment targets only - the module comment names the old variable
    # on purpose, and a plain substring test would flag that explanation.
    source = inspect.getsource(events)
    assignments = [
        line for line in source.splitlines()
        if "_fetcher_manager_singleton" in line
        and not line.lstrip().startswith("#")
        and "=" in line
    ]
    assert not assignments, (
        "events.py must not hold its own manager singleton; delegate to data_tools: "
        + repr(assignments)
    )
