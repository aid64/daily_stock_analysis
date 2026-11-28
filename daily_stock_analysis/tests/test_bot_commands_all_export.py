"""__all__ must cover every command in ALL_COMMANDS.

bot/commands/__init__.py lists 27 command classes in ALL_COMMANDS but __all__
only named 22 - CancelOrder, CashDeposit, CashWithdraw, HaltTrading and
ResumeTrading were missing. `from bot.commands import *` therefore silently
dropped five commands, including the two that can halt and resume trading.

Nothing imports them with * today, which is exactly why it went unnoticed:
the failure mode is silent and only appears once someone does.
"""

from __future__ import annotations

import bot.commands as commands_pkg
from bot.commands import ALL_COMMANDS


def test_every_all_commands_entry_is_exported():
    exported = set(commands_pkg.__all__)
    missing = [cls.__name__ for cls in ALL_COMMANDS if cls.__name__ not in exported]
    assert missing == [], f"ALL_COMMANDS entries missing from __all__: {missing}"


def test_star_import_exposes_every_command():
    namespace: dict = {}
    exec("from bot.commands import *", namespace)
    missing = [cls.__name__ for cls in ALL_COMMANDS if cls.__name__ not in namespace]
    assert missing == [], f"star import dropped: {missing}"


def test_trading_halt_commands_are_reachable():
    for name in ("HaltTradingCommand", "ResumeTradingCommand"):
        assert hasattr(commands_pkg, name), f"{name} must be importable by name"
        assert name in commands_pkg.__all__
