# -*- coding: utf-8 -*-
"""
===================================
机器人消息模型（共享 schema）
===================================

定义统一的消息和响应模型，屏蔽各平台差异。

本模块是 src/schemas/ 下的共享 schema，供 src/ 与 bot/ 共同使用，
避免 src/ 反向依赖 bot/。bot/models.py 通过 re-export 保持向后兼容。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, Any, Optional, List


class ChatType(str, Enum):
    """会话类型"""
    GROUP = "group"      # 群聊
    PRIVATE = "private"  # 私聊
    UNKNOWN = "unknown"  # 未知


class Platform(str, Enum):
    """平台类型"""
    FEISHU = "feishu"        # 飞书
    DINGTALK = "dingtalk"    # 钉钉
    WECOM = "wecom"          # 企业微信
    TELEGRAM = "telegram"    # Telegram
    UNKNOWN = "unknown"      # 未知


@dataclass
class BotMessage:
    """
    统一的机器人消息模型

    将各平台的消息格式统一为此模型，便于命令处理器处理。

    Attributes:
        platform: 平台标识
        message_id: 消息 ID（平台原始 ID）
        user_id: 发送者 ID
        user_name: 发送者名称
        chat_id: 会话 ID（群聊 ID 或私聊 ID）
        chat_type: 会话类型
        content: 消息文本内容（已去除 @机器人 部分）
        raw_content: 原始消息内容
        mentioned: 是否 @了机器人
        mentions: @的用户列表
        timestamp: 消息时间戳
        raw_data: 原始请求数据（平台特定，用于调试）
    """
    platform: str
    message_id: str
    user_id: str
    user_name: str
    chat_id: str
    chat_type: ChatType
    content: str
    raw_content: str = ""
    mentioned: bool = False
    mentions: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
    raw_data: Dict[str, Any] = field(default_factory=dict)

    def get_command_and_args(self, prefix: str = "/") -> tuple:
        """
        解析命令和参数

        Args:
            prefix: 命令前缀，默认 "/"

        Returns:
            (command, args) 元组，如 ("analyze", ["600519"])
            如果不是命令，返回 (None, [])
        """
        text = self.content.strip()

        # 检查是否以命令前缀开头
        if not text.startswith(prefix):
            # 尝试匹配中文命令（无前缀）
            chinese_commands = {
                '分析': 'analyze',
                '大盘': 'market',
                '批量': 'batch',
                '帮助': 'help',
                '状态': 'status',
            }
            # 2026-11-28 修：原先 `text.startswith(cn_cmd)` 直接匹配，中文没有词边界，
            # 于是「分析一下大盘」被解析成 analyze + ["一下大盘"]、「分析报告在哪」
            # 变成 analyze + ["报告在哪"]——用户想看的「大盘」被当成一只不存在的股票，
            # 下游 _resolve_analysis_input 返回「无法识别标的」。
            # 收紧为：命令词之后必须是结尾、空白或标点，不能紧跟其它汉字。
            # 无参命令（大盘/帮助/状态）在 execute 里根本不读 args，
            # 「大盘怎么样」「状态如何」原本就是正确的用法，不能被边界检查挡掉。
            # 只有需要真实参数的命令（分析/批量）才要求命令词后有分隔。
            _ARG_TAKING = {"analyze", "batch"}
            for cn_cmd, en_cmd in chinese_commands.items():
                if not text.startswith(cn_cmd):
                    continue
                rest = text[len(cn_cmd):]
                if en_cmd in _ARG_TAKING and rest and not (
                    rest[0].isspace() or rest[0] in "，,。.！!？?、；;："
                ):
                    # 「分析报告在哪」「批量导入」这类，命令词只是更长短语的前缀，
                    # 后面跟的不是参数而是一句中文，交给 NL 路由更合适。
                    continue
                args = rest.strip().split()
                return en_cmd, args
            return None, []

        # 去除前缀
        text = text[len(prefix):]

        # 分割命令和参数
        parts = text.split()
        if not parts:
            return None, []

        command = parts[0].lower()
        args = parts[1:] if len(parts) > 1 else []

        return command, args

    def is_command(self, prefix: str = "/") -> bool:
        """检查消息是否是命令"""
        cmd, _ = self.get_command_and_args(prefix)
        return cmd is not None


@dataclass
class BotResponse:
    """
    统一的机器人响应模型

    命令处理器返回此模型，由平台适配器转换为平台特定格式。

    Attributes:
        text: 回复文本
        markdown: 是否为 Markdown 格式
        at_user: 是否 @发送者
        reply_to_message: 是否回复原消息
        extra: 额外数据（平台特定）
    """
    text: str
    markdown: bool = False
    at_user: bool = True
    reply_to_message: bool = True
    extra: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def text_response(cls, text: str, at_user: bool = True) -> 'BotResponse':
        """创建纯文本响应"""
        return cls(text=text, markdown=False, at_user=at_user)

    @classmethod
    def markdown_response(cls, text: str, at_user: bool = True) -> 'BotResponse':
        """创建 Markdown 响应"""
        return cls(text=text, markdown=True, at_user=at_user)

    @classmethod
    def error_response(cls, message: str) -> 'BotResponse':
        """创建错误响应"""
        return cls(text=f"❌ 错误：{message}", markdown=False, at_user=True)


@dataclass
class WebhookResponse:
    """
    Webhook 响应模型

    平台适配器返回此模型，包含 HTTP 响应内容。

    Attributes:
        status_code: HTTP 状态码
        body: 响应体（字典，将被 JSON 序列化）
        headers: 额外的响应头
    """
    status_code: int = 200
    body: Dict[str, Any] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def success(cls, body: Optional[Dict] = None) -> 'WebhookResponse':
        """创建成功响应"""
        return cls(status_code=200, body=body or {})

    @classmethod
    def challenge(cls, challenge: str) -> 'WebhookResponse':
        """创建验证响应（用于平台 URL 验证）"""
        return cls(status_code=200, body={"challenge": challenge})

    @classmethod
    def error(cls, message: str, status_code: int = 400) -> 'WebhookResponse':
        """创建错误响应"""
        return cls(status_code=status_code, body={"error": message})


__all__ = [
    "ChatType",
    "Platform",
    "BotMessage",
    "BotResponse",
    "WebhookResponse",
]
