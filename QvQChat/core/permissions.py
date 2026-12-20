"""扩展权限词汇表与授予策略。"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Final

from .constants import PERMISSION_WILDCARD
from .errors import ManifestError, PermissionPolicyError

__all__ = [
    "LOW_RISK_PERMISSIONS",
    "SENSITIVE_PERMISSIONS",
    "Permission",
    "PermissionGrant",
    "PermissionPolicy",
]


class Permission(StrEnum):
    """扩展权限"""

    TOOLS_REGISTER = "tools.register"
    HOOKS_REGISTER = "hooks.register"
    PROVIDERS_REGISTER = "providers.register"
    CONTEXT_INJECT = "context.inject"
    RUN_OBSERVE = "run.observe"
    MESSAGE_SEND = "message.send"
    ADAPTER_API = "adapter.api"
    MODULE_CALL = "module.call"
    MODULE_ADMIN = "module.admin"
    MODEL_CALL = "model.call"
    AGENT_SPAWN = "agent.spawn"
    SCHEDULE = "schedule"
    STORAGE_READ = "storage.read"
    STORAGE_WRITE = "storage.write"
    FS_READ = "fs.read"
    FS_WRITE = "fs.write"
    SHELL_EXEC = "shell.exec"
    NETWORK = "network"
    CONFIG_WRITE = "config.write"
    UI = "ui"

    @classmethod
    def parse(cls, value: Any) -> Permission:
        """解析权限名

        :param value: [Any] 权限名，取值为 Permission 或 str
        :return: Permission 对应的权限
        :raises ManifestError: value 不是合法权限名时抛出
        """
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().lower())
        except ValueError:
            raise ManifestError(f"unknown permission: {value!r}") from None

    @classmethod
    def parse_all(cls, values: Iterable[Any] | None) -> frozenset[Permission]:
        """解析权限名集合

        :param values: [Iterable[Any] | None] 权限名序列，None 视为空集
        :return: frozenset[Permission] 去重后的权限集合
        :raises ManifestError: 任一元素不是合法权限名，或 values 不是序列时抛出
        """
        if values is None:
            return frozenset()
        if isinstance(values, (str, bytes)) or not isinstance(values, Iterable):
            raise ManifestError(f"permissions must be a list, got {type(values).__name__}")
        return frozenset(cls.parse(item) for item in values)


LOW_RISK_PERMISSIONS: Final[frozenset[Permission]] = frozenset(
    {
        Permission.TOOLS_REGISTER,
        Permission.UI,
        Permission.RUN_OBSERVE,
    }
)

SENSITIVE_PERMISSIONS: Final[frozenset[Permission]] = frozenset(frozenset(Permission) - LOW_RISK_PERMISSIONS)


@dataclass(frozen=True)
class PermissionGrant:
    """某扩展的实际权限授予结果

    :attribute declared: [frozenset[Permission]] 清单声明的权限
    :attribute denied: [frozenset[Permission]] 被策略拒绝的权限，是 declared 的子集
    """

    declared: frozenset[Permission]
    denied: frozenset[Permission] = frozenset()

    @property
    def granted(self) -> frozenset[Permission]:
        """实际授予的权限

        :return: frozenset[Permission] declared 去掉 denied
        """
        return self.declared - self.denied

    def is_granted(self, permission: Permission) -> bool:
        """判断某权限是否已授予

        :param permission: [Permission] 待判断的权限
        :return: bool 已声明且未被拒绝时为 True
        """
        return permission in self.declared and permission not in self.denied


class PermissionPolicy:
    """权限授予策略

    :ivar approval: [str] 审批模式，"installed" 表示声明即授予，"approved" 表示含敏感权限的扩展需运营方批准
    """

    def __init__(
        self,
        *,
        denied: Mapping[str, Sequence[str]] | None = None,
        approval: str = "installed",
        approved: Iterable[str] = (),
    ) -> None:
        """初始化策略

        :param denied: [Mapping[str, Sequence[str]] | None] 按扩展 id 的拒绝权限名列表，单个权限名可为 "*" (默认: None)
        :param approval: [str] 审批模式，取值 "installed" 或 "approved" (默认: "installed")
        :param approved: [Iterable[str]] 已批准的扩展 id (默认: ())
        :raises PermissionPolicyError: approval 取值非法，或拒绝规则不是合法权限名列表时抛出
        """
        if approval not in ("installed", "approved"):
            raise PermissionPolicyError(f"unknown approval mode: {approval!r}")
        self.approval = approval
        self._approved = frozenset(str(item) for item in approved)
        self._denied: dict[str, frozenset[Any]] = {}
        for extension_id, rule in (denied or {}).items():
            self._denied[extension_id] = self._parse_rule(rule)

    @staticmethod
    def _parse_rule(rule: Any) -> frozenset[Any]:
        if rule is None:
            return frozenset()
        if isinstance(rule, (str, bytes)) or not isinstance(rule, Iterable):
            raise PermissionPolicyError(f"permission rule must be a list, got {type(rule).__name__}")
        parsed: set[Any] = set()
        for item in rule:
            text = str(item).strip()
            if text == PERMISSION_WILDCARD:
                parsed.add(text)
                continue
            try:
                parsed.add(Permission.parse(text))
            except ManifestError as e:
                raise PermissionPolicyError(str(e)) from None
        return frozenset(parsed)

    def decide(self, extension_id: str, declared: Iterable[Any]) -> PermissionGrant:
        """解析某扩展的权限授予结果

        :param extension_id: [str] 扩展 id
        :param declared: [Iterable[Any]] 清单声明的权限
        :return: PermissionGrant 授予结果
        :raises ManifestError: declared 含非法权限名时抛出
        """
        declared_set = Permission.parse_all(declared)
        denied_rule = self._denied.get(extension_id, frozenset())
        if PERMISSION_WILDCARD in denied_rule:
            denied = declared_set
        else:
            denied = frozenset(item for item in denied_rule if item in declared_set)
        return PermissionGrant(declared=declared_set, denied=denied)

    def needs_approval(self, extension_id: str, declared: frozenset[Permission], *, first_party: bool) -> bool:
        """判断扩展是否需要运营方批准后才可激活

        :param extension_id: [str] 扩展 id
        :param declared: [frozenset[Permission]] 清单声明的权限
        :param first_party: [bool] 是否为第一方扩展
        :return: bool 审批模式开启、扩展非第一方、声明了敏感权限且尚未批准时为 True
        """
        if self.approval != "approved" or first_party:
            return False
        return bool(declared & SENSITIVE_PERMISSIONS) and extension_id not in self._approved

    def approve(self, extension_id: str) -> None:
        """批准扩展

        :param extension_id: [str] 扩展 id
        """
        self._approved = self._approved | {extension_id}

    def revoke_approval(self, extension_id: str) -> None:
        """撤销对扩展的批准

        :param extension_id: [str] 扩展 id
        """
        self._approved = self._approved - {extension_id}

    @property
    def approved(self) -> frozenset[str]:
        """已批准的扩展 id

        :return: frozenset[str] 扩展 id 集合
        """
        return self._approved

    def describe_denied(self) -> dict[str, list[str]]:
        """导出拒绝规则

        :return: dict[str, list[str]] 形如 {扩展 id: [权限名或 "*", ...]}，权限名按字典序排列
        """
        result: dict[str, list[str]] = {}
        for extension_id in sorted(self._denied):
            items = self._denied[extension_id]
            result[extension_id] = sorted(item.value if isinstance(item, Permission) else item for item in items)
        return result
