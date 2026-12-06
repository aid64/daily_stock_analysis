# -*- coding: utf-8 -*-
"""飞书 /v6验证 命令：一站查看 v6.0 六赛道前向纸面成绩单、晋级门禁、双引擎+卫星 A 信号与六方向 DSR 对比。"""
from __future__ import annotations

from typing import List

from bot.commands.base import BotCommand
from bot.models import BotMessage, BotResponse
from src.services.v6_lab_service import load_v6_lab_snapshot, render_v6_lab_text


class V6LabCommand(BotCommand):
    """查看 v6.0 策略验证实验室状态（六赛道纸面验证 + 晋级门禁 + 双引擎/卫星 A 信号 + 方向对比）"""

    @property
    def name(self) -> str:
        return "v6_lab"

    @property
    def aliases(self) -> List[str]:
        return ["v6验证", "策略验证", "纸面成绩单"]

    @property
    def description(self) -> str:
        return "查看 v6.0 六赛道前向纸面成绩单、晋级门禁、卫星 A 硬事件雷达与六方向 DSR 对比（零实仓）"

    @property
    def usage(self) -> str:
        return "/v6验证"

    def execute(self, message: BotMessage, args: List[str]) -> BotResponse:
        return BotResponse.text_response(render_v6_lab_text(load_v6_lab_snapshot()))
