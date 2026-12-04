# -*- coding: utf-8 -*-
"""
===================================
命令处理器模块
===================================

包含所有机器人命令的实现。
"""

from bot.commands.base import BotCommand
from bot.commands.help import HelpCommand
from bot.commands.status import StatusCommand
from bot.commands.analyze import AnalyzeCommand
from bot.commands.market import MarketCommand
from bot.commands.batch import BatchCommand
from bot.commands.ask import AskCommand
from bot.commands.chat import ChatCommand
from bot.commands.research import ResearchCommand
from bot.commands.strategies import StrategiesCommand
from bot.commands.health import HealthCommand
from bot.commands.compare import CompareCommand
from bot.commands.fill import FillCommand
from bot.commands.rule_confirm import RuleConfirmCommand
from bot.commands.rotation_signal import RotationSignalCommand
from bot.commands.v6_lab import V6LabCommand
from bot.commands.buy import BuyCommand
from bot.commands.cancel_order import CancelOrderCommand
from bot.commands.cash import CashDepositCommand, CashWithdrawCommand
from bot.commands.history import HistoryCommand
from bot.commands.order_sheet import OrderSheetCommand
from bot.commands.trading_halt import HaltTradingCommand, ResumeTradingCommand
from bot.commands.portfolio import (
    PortfolioClearCommand,
    PortfolioCommand,
    PortfolioRecordCommand,
)

# All available commands (for auto-registration)
ALL_COMMANDS = [
    HelpCommand,
    StatusCommand,
    AnalyzeCommand,
    MarketCommand,
    BatchCommand,
    AskCommand,
    ChatCommand,
    ResearchCommand,
    StrategiesCommand,
    HealthCommand,
    CompareCommand,
    FillCommand,
    RuleConfirmCommand,
    RotationSignalCommand,
    V6LabCommand,
    BuyCommand,
    CancelOrderCommand,
    CashDepositCommand,
    CashWithdrawCommand,
    HistoryCommand,
    OrderSheetCommand,
    HaltTradingCommand,
    ResumeTradingCommand,
    PortfolioCommand,
    PortfolioRecordCommand,
    PortfolioClearCommand,
]

__all__ = [
    'BotCommand',
    'HelpCommand',
    'StatusCommand',
    'AnalyzeCommand',
    'MarketCommand',
    'BatchCommand',
    'AskCommand',
    'ChatCommand',
    'ResearchCommand',
    'StrategiesCommand',
    'HealthCommand',
    'CompareCommand',
    'FillCommand',
    'RuleConfirmCommand',
    'RotationSignalCommand',
    'V6LabCommand',
    'BuyCommand',
    'CancelOrderCommand',
    'CashDepositCommand',
    'CashWithdrawCommand',
    'HaltTradingCommand',
    'ResumeTradingCommand',
    'HistoryCommand',
    'OrderSheetCommand',
    'PortfolioCommand',
    'PortfolioRecordCommand',
    'PortfolioClearCommand',
    'ALL_COMMANDS',
]
