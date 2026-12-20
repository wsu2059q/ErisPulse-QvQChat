"""生态桥工具接入：其它 ErisPulse 模块的服务以 qvq.eco 归属发布。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from ..agent.tools import Tool
from ..bridge.ecosystem import ECO_EXTENSION_ID
from ..core import (
    KIND_BUILTIN,
    Extension,
    ExtensionAPI,
    ExtensionManifest,
    ExtensionSource,
    Permission,
    PublishResult,
)
from ..shared.version import __version__

__all__ = ["ECO_OWNER", "EcoTools", "EcoToolsExtension"]

ECO_OWNER: Final[str] = ECO_EXTENSION_ID
ECO_TOOL_PERMISSIONS: Final[frozenset[Permission]] = frozenset({Permission.MODULE_CALL})

ToolPublisher = Callable[[list[Tool]], PublishResult]


class EcoToolsExtension(Extension):
    """生态桥工具的第一方扩展"""

    def __init__(
        self,
        api: ExtensionAPI,
        manifest: ExtensionManifest,
        bridge: Any,
        project: Callable[[], int],
    ) -> None:
        """初始化扩展

        :param api: [ExtensionAPI] 内核注入的 API 门面
        :param manifest: [ExtensionManifest] 扩展清单
        :param bridge: [Any] 生态桥，需提供 bind(publisher) 与 unbind()
        :param project: [Callable[[], int]] 把内核工具目录同步到模块工具注册表的函数
        """
        super().__init__(api)
        self._manifest = manifest
        self._bridge = bridge
        self._project = project

    @property
    def manifest(self) -> ExtensionManifest:
        """扩展清单

        :return: ExtensionManifest 构造时给出的清单
        """
        return self._manifest

    async def on_activate(self) -> None:
        """激活回调：把经内核工具目录的发布入口交给生态桥"""
        publish = self.api.publish_tools
        project = self._project

        def publisher(tools: list[Tool]) -> PublishResult:
            specs = [tool.to_spec(ECO_TOOL_PERMISSIONS) for tool in tools]
            result = publish(specs)
            project()
            return result

        self._bridge.bind(publisher)

    async def on_deactivate(self) -> None:
        """停用回调：阻止生态桥直接注册工具，等待内核回收目录条目"""
        self._bridge.bind(self._hold)

    @staticmethod
    def _hold(_tools: list[Tool]) -> PublishResult:
        return PublishResult(owner=ECO_OWNER, published=())


class EcoTools:
    """生态桥工具扩展的来源构造"""

    @classmethod
    def source(cls, bridge: Any, *, project: Callable[[], int]) -> ExtensionSource:
        """构造生态桥工具扩展的来源

        :param bridge: [Any] 生态桥
        :param project: [Callable[[], int]] 把内核工具目录同步到模块工具注册表的函数
        :return: ExtensionSource 扩展来源
        """
        manifest = ExtensionManifest.from_dict(
            {
                "id": ECO_OWNER,
                "name": "生态工具",
                "version": __version__,
                "description": "其它 ErisPulse 模块通过服务目录提供的能力",
                "permissions": [Permission.TOOLS_REGISTER.value, Permission.MODULE_CALL.value],
            },
            first_party=True,
        )

        async def factory(api: ExtensionAPI) -> EcoToolsExtension:
            return EcoToolsExtension(api, manifest, bridge, project)

        return ExtensionSource(factory=factory, kind=KIND_BUILTIN, key=manifest.id, manifest=manifest)
