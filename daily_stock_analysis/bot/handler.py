# -*- coding: utf-8 -*-
"""
===================================
Bot Webhook 处理器
===================================

处理各平台的 Webhook 回调，分发到命令处理器。
"""

import asyncio
import json
import logging
import threading
from typing import Dict, Optional, TYPE_CHECKING

from bot.models import WebhookResponse
from bot.dispatcher import get_dispatcher
from bot.platforms import ALL_PLATFORMS

if TYPE_CHECKING:
    from bot.platforms.base import BotPlatform  # noqa: F401

logger = logging.getLogger(__name__)

# 平台实例缓存
_platform_instances: Dict[str, 'BotPlatform'] = {}
# 2026-11-27 修：原先 get_platform 用「先查再建」的无锁写法，而 handle_webhook
# 每个请求都起一个线程（见 _deferred_dispatch），并发回调会在检查与赋值之间
# 各建一个实例、后者覆盖前者。实测 8 线程并发调用，platform_class() 被执行
# 8 次，缓存最终只剩 1 个——7 次构造被丢弃。适配器构造里带签名密钥解析等
# 开销，重复构造纯属浪费。改为双检锁，与 src/agent/events.py 同口径。
_platform_instances_lock = threading.Lock()


def get_platform(platform_name: str) -> Optional['BotPlatform']:
    """
    获取平台适配器实例

    使用缓存避免重复创建。

    Args:
        platform_name: 平台名称

    Returns:
        平台适配器实例，或 None
    """
    cached = _platform_instances.get(platform_name)
    if cached is not None:
        return cached

    platform_class = ALL_PLATFORMS.get(platform_name)
    if not platform_class:
        logger.warning(f"[BotHandler] 未知平台: {platform_name}")
        return None

    with _platform_instances_lock:
        # 双检：等锁期间可能已有别的线程建好了
        cached = _platform_instances.get(platform_name)
        if cached is None:
            cached = platform_class()
            _platform_instances[platform_name] = cached
    return cached


def handle_webhook(
    platform_name: str,
    headers: Dict[str, str],
    body: bytes,
    query_params: Optional[Dict[str, list]] = None
) -> WebhookResponse:
    """
    处理 Webhook 请求

    这是所有平台 Webhook 的统一入口。

    Args:
        platform_name: 平台名称 (feishu, dingtalk, wecom, telegram)
        headers: HTTP 请求头
        body: 请求体原始字节
        query_params: URL 查询参数（用于某些平台的验证）

    Returns:
        WebhookResponse 响应对象
    """
    logger.info(f"[BotHandler] 收到 {platform_name} Webhook 请求")

    # 检查机器人功能是否启用
    from src.config import get_config
    config = get_config()

    if not getattr(config, 'bot_enabled', True):
        logger.info("[BotHandler] 机器人功能未启用")
        return WebhookResponse.success()

    # 获取平台适配器
    platform = get_platform(platform_name)
    if not platform:
        return WebhookResponse.error(f"Unknown platform: {platform_name}", 400)

    # 解析 JSON 数据
    try:
        data = json.loads(body.decode('utf-8')) if body else {}
    except json.JSONDecodeError as e:
        logger.error(f"[BotHandler] JSON 解析失败: {e}")
        return WebhookResponse.error("Invalid JSON", 400)

    logger.debug(f"[BotHandler] 请求数据: {json.dumps(data, ensure_ascii=False)[:500]}")

    # 处理 Webhook
    message, immediate_response = platform.handle_webhook(headers, body, data)

    # 如果是验证/错误响应且没有消息需要处理，直接返回
    if immediate_response and not message:
        logger.info("[BotHandler] 返回验证响应")
        return immediate_response

    # 延迟响应（如 Discord type 5）：立即返回 ACK，后台处理命令
    if immediate_response and message:
        logger.info("[BotHandler] 返回延迟 ACK，后台处理命令")

        def _deferred_dispatch() -> None:
            try:
                dispatcher = get_dispatcher()
                response = dispatcher.dispatch(message)
                if response.text:
                    platform.send_followup(response, message)
            except Exception as exc:
                logger.error("[BotHandler] 延迟命令处理失败: %s", exc)

        threading.Thread(target=_deferred_dispatch, daemon=True).start()
        return immediate_response

    # 如果没有消息需要处理，返回空响应
    if not message:
        logger.debug("[BotHandler] 无需处理的消息")
        return WebhookResponse.success()

    logger.info(f"[BotHandler] 解析到消息: user={message.user_name}, content={message.content[:50]}")

    # 分发到命令处理器
    dispatcher = get_dispatcher()
    response = dispatcher.dispatch(message)

    # 格式化响应
    if response.text:
        webhook_response = platform.format_response(response, message)
        return webhook_response

    return WebhookResponse.success()


async def handle_webhook_async(
    platform_name: str,
    headers: Dict[str, str],
    body: bytes,
    query_params: Optional[Dict[str, list]] = None
) -> WebhookResponse:
    """Async version of :func:`handle_webhook`.

    Preferred when called from an async context (e.g. FastAPI endpoint)
    to avoid blocking the event loop.
    """
    logger.info(f"[BotHandler] 收到 {platform_name} Webhook 请求 (async)")

    from src.config import get_config
    config = get_config()

    if not getattr(config, 'bot_enabled', True):
        logger.info("[BotHandler] 机器人功能未启用")
        return WebhookResponse.success()

    platform = get_platform(platform_name)
    if not platform:
        return WebhookResponse.error(f"Unknown platform: {platform_name}", 400)

    try:
        data = json.loads(body.decode('utf-8')) if body else {}
    except json.JSONDecodeError as e:
        logger.error(f"[BotHandler] JSON 解析失败: {e}")
        return WebhookResponse.error("Invalid JSON", 400)

    logger.debug(f"[BotHandler] 请求数据: {json.dumps(data, ensure_ascii=False)[:500]}")

    message, immediate_response = platform.handle_webhook(headers, body, data)

    if immediate_response and not message:
        logger.info("[BotHandler] 返回验证响应")
        return immediate_response

    if immediate_response and message:
        logger.info("[BotHandler] 返回延迟 ACK，后台处理命令 (async)")

        async def _deferred_dispatch() -> None:
            try:
                dispatcher = get_dispatcher()
                response = await dispatcher.dispatch_async(message)
                if response.text:
                    await asyncio.to_thread(platform.send_followup, response, message)
            except Exception as exc:
                logger.error("[BotHandler] 延迟命令处理失败: %s", exc)

        asyncio.ensure_future(_deferred_dispatch())
        return immediate_response

    if not message:
        logger.debug("[BotHandler] 无需处理的消息")
        return WebhookResponse.success()

    logger.info(f"[BotHandler] 解析到消息: user={message.user_name}, content={message.content[:50]}")

    dispatcher = get_dispatcher()
    response = await dispatcher.dispatch_async(message)

    if response.text:
        webhook_response = platform.format_response(response, message)
        return webhook_response

    return WebhookResponse.success()


def handle_feishu_webhook(headers: Dict[str, str], body: bytes) -> WebhookResponse:
    """处理飞书 Webhook"""
    return handle_webhook('feishu', headers, body)
