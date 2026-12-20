"""MCP 工具接入：服务器工具以 qvq.mcp 归属发布。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

from ..bridge.mcp import MCP_EXTENSION_ID
from ..core import (
    KIND_BUILTIN,
    Extension,
    ExtensionAPI,
    ExtensionManifest,
    ExtensionSource,
    Permission,
    PublishResult,
    ToolSpec,
)
from ..shared.version import __version__

__all__ = ["MCP_OWNER", "McpTools", "McpToolsExtension"]

MCP_OWNER: Final[str] = MCP_EXTENSION_ID

ToolPublisher = Callable[[list[ToolSpec]], PublishResult]


class McpToolsExtension(Extension):
    """MCP 工具的第一方扩展"""

    def __init__(
        self,
        api: ExtensionAPI,
        manifest: ExtensionManifest,
        manager: Any,
        project: Callable[[], int],
    ) -> None:
        """初始化扩展

        :param api: [ExtensionAPI] 内核注入的 API 门面
        :param manifest: [ExtensionManifest] 扩展清单
        :param manager: [Any] MCP 管理器，需提供 bind(publisher) 与 unbind()
        :param project: [Callable[[], int]] 把内核工具目录同步到模块工具注册表的函数
        """
        super().__init__(api)
        self._manifest = manifest
        self._manager = manager
        self._project = project

    @property
    def manifest(self) -> ExtensionManifest:
        """扩展清单

        :return: ExtensionManifest 构造时给出的清单
        """
        return self._manifest

    async def on_activate(self) -> None:
        """激活回调：把经内核工具目录的发布入口交给 MCP 管理器"""
        publish = self.api.publish_tools
        project = self._project

        def publisher(specs: list[ToolSpec]) -> PublishResult:
            result = publish(specs)
            project()
            return result

        self._manager.bind(publisher)

    async def on_deactivate(self) -> None:
        """停用回调：收回内核的工具发布入口"""
        self._manager.unbind()


class McpTools:
    """MCP 工具扩展的来源构造"""

    @classmethod
    def source(cls, manager: Any, *, project: Callable[[], int]) -> ExtensionSource:
        """构造 MCP 工具扩展的来源

        :param manager: [Any] MCP 管理器
        :param project: [Callable[[], int]] 把内核工具目录同步到模块工具注册表的函数
        :return: ExtensionSource 扩展来源
        """
        manifest = ExtensionManifest.from_dict(
            {
                "id": MCP_OWNER,
                "name": "MCP 工具",
                "version": __version__,
                "description": "已配置的 MCP 服务器提供的工具",
                "permissions": [Permission.TOOLS_REGISTER.value],
            },
            first_party=True,
        )

        async def factory(api: ExtensionAPI) -> McpToolsExtension:
            return McpToolsExtension(api, manifest, manager, project)

        return ExtensionSource(factory=factory, kind=KIND_BUILTIN, key=manifest.id, manifest=manifest)
