"""聊天侧命令入口：命令树、卡片通道与业务处理器。"""

from __future__ import annotations

from .card_ui import CardMixin
from .cli_parts.common import command_args_text
from .cli_parts.ops import OpsCommandsMixin
from .cli_parts.policy import PolicyMixin
from .commands import CommandHandlersMixin, CommandRouterMixin


class CliMixin(CommandRouterMixin, CommandHandlersMixin, CardMixin, PolicyMixin, OpsCommandsMixin):
    """组合聊天命令能力；Main 继承本类。"""


__all__ = ["CliMixin", "command_args_text"]
