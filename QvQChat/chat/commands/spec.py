"""聊天命令声明模型。"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

__all__ = ["Access", "CommandGroup", "CommandSpec"]


class Access(str, Enum):
    """命令访问级别。"""

    MEMBER = "member"
    ADMIN = "admin"
    MASTER = "master"


@dataclass(frozen=True)
class CommandGroup:
    """命令分组。"""

    key: str
    title_key: str
    desc_key: str


@dataclass(frozen=True)
class CommandSpec:
    """一条聊天命令。"""

    path: tuple[str, ...]
    handler: str
    access: Access
    desc_key: str
    usage: str = ""
    group: str = ""
    hidden: bool = False

    @property
    def name(self) -> str:
        return "/qvq " + " ".join(self.path)
