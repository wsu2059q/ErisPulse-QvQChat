"""聊天命令的通用参数部件。"""

from __future__ import annotations

__all__ = ["command_args_text"]


def command_args_text(args) -> str:
    """命令参数归一化：适配器可能返回 str 或 list（拆好的参数表）。

    :param args: [str | list | tuple] 命令参数
    :return: str 归一化后的参数文本
    """
    if isinstance(args, (list, tuple)):
        return " ".join(str(a).strip() for a in args).strip()
    return str(args or "").strip()
