"""工具访问策略：按主体、工具声明与运行时规则给出可见性与放行结论。"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from .contributions import ACCESS_SAFE, FS_SCOPE_NONE, RISK_DANGER, SandboxRequirement, ToolSpec

__all__ = [
    "REASON_ADMIN_ONLY",
    "REASON_DISABLED",
    "REASON_NOT_SAFE",
    "REASON_SANDBOX_DISABLED",
    "REASON_SANDBOX_UNAVAILABLE",
    "REASON_UNTRUSTED",
    "SECURITY_LEVEL_STRICT",
    "AccessPolicy",
    "AccessRules",
    "AccessVerdict",
    "Decision",
    "Principal",
    "Role",
]

# 判定原因（运行时行为）：AccessVerdict.reason 的取值。
# 使用位置: core/access.py -> AccessPolicy.decide()
# 修改影响: 取值被调用方按字符串比较并展示给运营方，变更需同步控制台文案。
REASON_DISABLED: Final[str] = "disabled"
REASON_ADMIN_ONLY: Final[str] = "admin_only"
REASON_NOT_SAFE: Final[str] = "not_safe"
REASON_UNTRUSTED: Final[str] = "untrusted"
REASON_SANDBOX_DISABLED: Final[str] = "sandbox_disabled"
REASON_SANDBOX_UNAVAILABLE: Final[str] = "sandbox_unavailable"

# 严格安全级别（运行时行为）：AccessRules.security_level 取该值时，需要执行进程的工具对非特权主体一律拒绝。
# 使用位置: core/access.py -> AccessPolicy.decide()
# 修改影响: 取值与配置项 security_level 的选项词汇一致，变更需同步控制台选项。
SECURITY_LEVEL_STRICT: Final[str] = "strict"


class Role(StrEnum):
    """主体角色

    :attribute LOCAL: 本地会话
    :attribute OWNER: 运营方所有者
    :attribute ADMIN: 管理员
    :attribute MEMBER: 普通成员，唯一不具有特权的角色
    """

    LOCAL = "local"
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


@dataclass(frozen=True)
class Principal:
    """发起工具调用的主体

    :attribute user_id: [str] 用户 id
    :attribute role: [Role] 角色
    :attribute origin: [str] 运行来源
    :attribute platform: [str] 平台名
    :attribute chat_key: [str] 会话键
    :attribute full_access: [bool] 会话是否开启完全访问；开启时与特权角色同等放行
    """

    user_id: str = ""
    role: Role = Role.MEMBER
    origin: str = "chat"
    platform: str = ""
    chat_key: str = ""
    full_access: bool = False

    @property
    def is_privileged(self) -> bool:
        """是否为特权角色

        :return: bool 角色不是 MEMBER 时为 True
        """
        return self.role is not Role.MEMBER


class Decision(StrEnum):
    """判定结论

    :attribute ALLOW: 放行
    :attribute DENY: 拒绝
    :attribute CONFIRM: 需要人确认后才能执行
    """

    ALLOW = "allow"
    DENY = "deny"
    CONFIRM = "confirm"


@dataclass(frozen=True)
class AccessVerdict:
    """一次访问判定的结果

    :attribute decision: [Decision] 判定结论
    :attribute reason: [str] 判定原因，取值为 REASON_*；放行时为空串
    """

    decision: Decision
    reason: str = ""


@dataclass(frozen=True)
class AccessRules:
    """运行时访问规则

    :attribute admin_tools: [tuple[str, ...]] 仅特权主体可用的工具名规则
    :attribute safe_tools: [tuple[str, ...]] 对普通成员放行的工具名规则
    :attribute disabled_tools: [tuple[str, ...]] 对所有主体停用的工具名规则
    :attribute security_level: [str] 安全级别，取值为 strict、standard 或 permissive
    :attribute sandbox_available: [bool] 当前环境是否提供沙箱
    """

    admin_tools: tuple[str, ...] = ()
    safe_tools: tuple[str, ...] = ()
    disabled_tools: tuple[str, ...] = ()
    security_level: str = "standard"
    sandbox_available: bool = False


class AccessPolicy:
    """工具访问策略

    :ivar rules: [AccessRules] 运行时规则
    """

    def __init__(
        self,
        rules: AccessRules | None = None,
        *,
        matches: Callable[[str, Sequence[str]], bool] | None = None,
    ) -> None:
        """初始化策略

        :param rules: [AccessRules | None] 运行时规则 (默认: None，空规则)
        :param matches: [Callable[[str, Sequence[str]], bool] | None] 工具名匹配函数，形态为
            matches(工具名, 规则序列)；None 表示内置匹配，规则与工具名完全相等，或规则以 "*"
            结尾且工具名以去掉 "*" 的部分开头 (默认: None)
        """
        self.rules = rules if rules is not None else AccessRules()
        self._matches: Callable[[str, Sequence[str]], bool] = matches if matches is not None else self._prefix_matches

    def visible(self, spec: ToolSpec, principal: Principal) -> bool:
        """判断工具对某主体是否可见

        :param spec: [ToolSpec] 工具贡献
        :param principal: [Principal] 主体
        :return: bool 策略不拒绝该工具时为 True；需要确认后才可执行的工具同样为 True
        """
        return self.decide(spec, principal).decision is not Decision.DENY

    def decide(self, spec: ToolSpec, principal: Principal, *, tainted: bool = False) -> AccessVerdict:
        """判定某主体对某工具的一次调用

        :param spec: [ToolSpec] 工具贡献
        :param principal: [Principal] 主体
        :param tainted: [bool] 本轮运行的上下文中是否进入了不可信内容 (默认: False)
        :return: AccessVerdict 判定结果；特权角色与完全访问的会话放行除停用工具以外的全部工具
        """
        rules = self.rules
        name = spec.name
        if self._matches(name, rules.disabled_tools):
            return AccessVerdict(decision=Decision.DENY, reason=REASON_DISABLED)
        if principal.is_privileged or principal.full_access:
            return AccessVerdict(decision=Decision.ALLOW)
        if self._matches(name, rules.admin_tools):
            return AccessVerdict(decision=Decision.DENY, reason=REASON_ADMIN_ONLY)
        sandbox = spec.sandbox
        if sandbox is not None:
            if sandbox.exec and rules.security_level == SECURITY_LEVEL_STRICT:
                return AccessVerdict(decision=Decision.DENY, reason=REASON_SANDBOX_DISABLED)
            if not rules.sandbox_available and self._beyond_default(sandbox):
                return AccessVerdict(decision=Decision.DENY, reason=REASON_SANDBOX_UNAVAILABLE)
        if spec.access != ACCESS_SAFE and not self._matches(name, rules.safe_tools):
            return AccessVerdict(decision=Decision.DENY, reason=REASON_NOT_SAFE)
        if tainted and spec.risk == RISK_DANGER:
            return AccessVerdict(decision=Decision.CONFIRM, reason=REASON_UNTRUSTED)
        return AccessVerdict(decision=Decision.ALLOW)

    @staticmethod
    def _prefix_matches(name: str, patterns: Sequence[str]) -> bool:
        """{!--< internal-use >!--}"""
        return any(
            (pattern.endswith("*") and name.startswith(pattern[:-1])) or pattern == name for pattern in patterns
        )

    @staticmethod
    def _beyond_default(sandbox: SandboxRequirement) -> bool:
        """{!--< internal-use >!--}"""
        return sandbox.exec or sandbox.network or sandbox.fs_scope != FS_SCOPE_NONE
