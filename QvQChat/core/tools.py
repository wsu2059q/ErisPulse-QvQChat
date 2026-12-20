"""工具目录与工具名归属。"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Final

from .contributions import ToolSpec
from .permissions import Permission

__all__ = [
    "WITHHELD_CONFLICT",
    "WITHHELD_DUPLICATE",
    "WITHHELD_PERMISSION",
    "PublishResult",
    "ToolCatalog",
    "ToolRecord",
]

WITHHELD_DUPLICATE: Final[str] = "duplicate"
WITHHELD_PERMISSION: Final[str] = "permission"
WITHHELD_CONFLICT: Final[str] = "name_conflict"


@dataclass(frozen=True)
class ToolRecord:
    """工具目录中的一个条目

    :attribute owner: [str] 发布该工具的扩展 id
    :attribute spec: [ToolSpec] 工具贡献
    :attribute withheld: [str] 不可用原因，可用时为空串。取值为 "duplicate"、
        "permission:<权限名,...>" 或 "name_conflict:<占用者扩展 id>"
    """

    owner: str
    spec: ToolSpec
    withheld: str = ""

    @property
    def available(self) -> bool:
        """工具是否可用

        :return: bool 未被扣留时为 True
        """
        return not self.withheld


@dataclass(frozen=True)
class PublishResult:
    """一次工具发布的处理结果

    :attribute owner: [str] 发布者扩展 id
    :attribute published: [tuple[str, ...]] 已占用的工具名，按发布顺序排列
    :attribute withheld: [Mapping[str, str]] 被扣留的工具名到原因的映射
    """

    owner: str
    published: tuple[str, ...] = ()
    withheld: Mapping[str, str] = field(default_factory=dict)


class ToolCatalog:
    """工具目录"""

    def __init__(self) -> None:
        self._submitted: dict[str, tuple[ToolSpec, ...]] = {}
        self._withheld: dict[str, dict[str, str]] = {}
        self._holder: dict[str, str] = {}

    def publish(self, owner: str, specs: Iterable[ToolSpec], *, granted: Iterable[Permission] = ()) -> PublishResult:
        """发布某扩展的全部工具，替换该扩展此前发布的工具

        :param owner: [str] 扩展 id
        :param specs: [Iterable[ToolSpec]] 该扩展的当前全部工具
        :param granted: [Iterable[Permission]] 该扩展实际获得的权限 (默认: ())
        :return: PublishResult 发布处理结果
        """
        submitted = tuple(specs)
        self.unpublish(owner)
        granted_set = frozenset(granted)
        accepted: list[ToolSpec] = []
        withheld: dict[str, str] = {}
        taken: set[str] = set()
        for spec in submitted:
            missing = sorted(item.value for item in spec.permissions if item not in granted_set)
            if missing:
                withheld[spec.name] = f"{WITHHELD_PERMISSION}:{','.join(missing)}"
            elif spec.name in taken:
                withheld[spec.name] = WITHHELD_DUPLICATE
            elif spec.name in self._holder:
                withheld[spec.name] = f"{WITHHELD_CONFLICT}:{self._holder[spec.name]}"
            else:
                accepted.append(spec)
                taken.add(spec.name)
        for spec in accepted:
            self._holder[spec.name] = owner
        self._submitted[owner] = submitted
        if withheld:
            self._withheld[owner] = withheld
        return PublishResult(owner=owner, published=tuple(item.name for item in accepted), withheld=dict(withheld))

    def unpublish(self, owner: str) -> int:
        """撤回某扩展发布的全部工具

        :param owner: [str] 扩展 id
        :return: int 被撤回的可用工具数量；该扩展未发布过时为 0
        """
        released = 0
        for spec in self._submitted.pop(owner, ()):
            if self._holder.get(spec.name) == owner:
                del self._holder[spec.name]
                released += 1
        self._withheld.pop(owner, None)
        return released

    def clear(self) -> None:
        """清空目录"""
        self._submitted.clear()
        self._withheld.clear()
        self._holder.clear()

    def records(self, *, available_only: bool = False) -> list[ToolRecord]:
        """列出目录中的工具条目

        :param available_only: [bool] 为 True 时只返回可用工具 (默认: False)
        :return: list[ToolRecord] 按扩展发布先后、各扩展内按提交顺序排列
        """
        result: list[ToolRecord] = []
        for owner, specs in self._submitted.items():
            withheld = self._withheld.get(owner, {})
            for spec in specs:
                reason = withheld.get(spec.name, "")
                if reason and available_only:
                    continue
                result.append(ToolRecord(owner=owner, spec=spec, withheld=reason))
        return result

    def record(self, name: str) -> ToolRecord | None:
        """按工具名查询可用工具的条目

        :param name: [str] 工具名
        :return: ToolRecord | None 该工具名当前占用者的条目；工具名未被占用时为 None
        """
        owner = self._holder.get(name)
        if owner is None:
            return None
        spec = next(item for item in self._submitted[owner] if item.name == name)
        return ToolRecord(owner=owner, spec=spec)

    def holder(self, name: str) -> str:
        """查询工具名的占用者

        :param name: [str] 工具名
        :return: str 占用该工具名的扩展 id；未被占用时为空串
        """
        return self._holder.get(name, "")

    def owners(self) -> tuple[str, ...]:
        """列出已发布工具的扩展

        :return: tuple[str, ...] 扩展 id，按首次发布顺序排列
        """
        return tuple(self._submitted)

    def withheld(self) -> dict[str, dict[str, str]]:
        """列出被扣留的工具

        :return: dict[str, dict[str, str]] 形如 {扩展 id: {工具名: 原因}}
        """
        return {owner: dict(items) for owner, items in self._withheld.items()}
