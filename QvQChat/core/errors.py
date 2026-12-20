"""QvQChat 异常层级，根类继承框架 ErisPulseError。"""

from __future__ import annotations

from ErisPulse.Core.Bases.errors import ErisPulseError

__all__ = [
    "ApiVersionError",
    "ContributionError",
    "ExtensionError",
    "ExtensionNotFoundError",
    "ExtensionStateError",
    "FlowError",
    "InteractionError",
    "ManifestError",
    "PermissionDeniedError",
    "PermissionPolicyError",
    "QvQChatError",
    "RunDepthError",
    "RunError",
    "RunStateError",
]


class QvQChatError(ErisPulseError):
    """QvQChat 异常基类"""


class ExtensionError(QvQChatError):
    """扩展相关异常的基类

    :attribute extension_id: [str] 出错扩展的 id，未指明时为空串
    """

    def __init__(self, message: str = "", *, extension_id: str = "") -> None:
        """初始化异常

        :param message: [str] 异常文本
        :param extension_id: [str] 出错扩展的 id (默认: "")
        """
        self.extension_id = extension_id
        super().__init__(message)


class ManifestError(ExtensionError):
    """扩展清单不合法"""


class ContributionError(ExtensionError):
    """扩展贡献项不合法"""


class ApiVersionError(ExtensionError):
    """扩展声明的 API 主版本不受内核支持"""


class ExtensionNotFoundError(ExtensionError):
    """指定 id 的扩展未注册"""


class ExtensionStateError(ExtensionError):
    """扩展当前状态不允许该操作"""


class PermissionDeniedError(ExtensionError):
    """扩展未被授予所需权限

    :attribute permission: [str] 被拒绝的权限名
    """

    def __init__(self, message: str = "", *, extension_id: str = "", permission: str = "") -> None:
        """初始化异常

        :param message: [str] 异常文本
        :param extension_id: [str] 扩展 id (默认: "")
        :param permission: [str] 被拒绝的权限名 (默认: "")
        """
        self.permission = permission
        super().__init__(message, extension_id=extension_id)


class PermissionPolicyError(QvQChatError):
    """权限策略配置不合法"""


class RunError(QvQChatError):
    """运行（Run）相关异常的基类"""


class RunStateError(RunError):
    """运行状态不允许该操作或该状态迁移"""


class RunDepthError(RunError):
    """运行嵌套深度超过内核允许的上限"""


class InteractionError(RunError):
    """向人请求输入的操作不合法"""


class FlowError(QvQChatError):
    """流程或角色定义不合法，或流程执行失败"""
