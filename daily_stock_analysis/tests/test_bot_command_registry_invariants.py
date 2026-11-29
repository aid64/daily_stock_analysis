"""
Bot command names and aliases must not collide with each other.

FillCommand declared name="fill" and aliases=["成交回填", "回填", "fill"]. The alias
equals the command name, so Dispatcher.register wrote self._aliases["fill"] = "fill" -
a self-referencing entry. Lookup still worked (get() checks _commands first), so
nothing broke; the alias table just carried a meaningless row, and any future change
that relied on "aliases are distinct from names" would have been surprised.

This file pins the invariants rather than the single fix:
  - no alias equals its own command name
  - no two commands claim the same name or alias
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil

import pytest

import bot.commands as commands_pkg
from bot.commands.base import BotCommand


def _instances():
    out = []
    for mod_info in pkgutil.iter_modules(commands_pkg.__path__):
        if mod_info.name in ("base", "__init__"):
            continue
        try:
            mod = importlib.import_module("bot.commands." + mod_info.name)
        except Exception:  # noqa: BLE001 - optional deps must not break the audit
            continue
        for attr in dir(mod):
            obj = getattr(mod, attr)
            if not (inspect.isclass(obj) and issubclass(obj, BotCommand)):
                continue
            if obj is BotCommand or obj.__module__ != mod.__name__:
                continue
            try:
                out.append(obj())
            except Exception:  # noqa: BLE001
                continue
    return out


def test_no_command_alias_equals_its_own_name() -> None:
    offenders = []
    for inst in _instances():
        name = inst.name.lower()
        for alias in inst.aliases:
            if alias.lower() == name:
                offenders.append((type(inst).__name__, name, alias))
    assert not offenders, f"self-referencing aliases: {offenders}"


def test_no_two_commands_share_a_name_or_alias() -> None:
    owners: dict[str, list[str]] = {}
    for inst in _instances():
        for token in [inst.name, *inst.aliases]:
            owners.setdefault(token.lower(), []).append(type(inst).__name__)
    clashes = {k: v for k, v in owners.items() if len(v) > 1}
    assert not clashes, f"duplicate command tokens: {clashes}"


def test_every_command_has_a_name_and_a_description() -> None:
    for inst in _instances():
        assert inst.name, f"{type(inst).__name__} has an empty name"
        assert inst.description, f"{type(inst).__name__} has an empty description"


def test_fill_aliases_are_distinct_from_its_name() -> None:
    from bot.commands.fill import FillCommand

    inst = FillCommand()
    assert inst.name == "fill"
    assert "fill" not in [a.lower() for a in inst.aliases]
    assert "回填" in inst.aliases
