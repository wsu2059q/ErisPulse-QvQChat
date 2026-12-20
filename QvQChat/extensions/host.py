"""内核宿主：注册表、运行、事件、交互与模块存储接入。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from ..agent.tools import Tool
from ..core import (
    ExtensionRegistry,
    ExtensionState,
    InteractionBroker,
    PermissionPolicy,
    PermissionPolicyError,
    RunEventLog,
    RunManager,
    StorageBackend,
)
from .builtin import BuiltinTools
from .ecosystem import EcoTools
from .mcp import McpTools

__all__ = [
    "POLICY_CONFIG_APPROVAL",
    "POLICY_CONFIG_APPROVED",
    "POLICY_CONFIG_DENIED",
    "POLICY_CONFIG_DISABLED",
    "POLICY_CONFIG_KEYS",
    "ExtensionHost",
    "SdkStorageBackend",
]

DEFAULT_APPROVAL: Final[str] = "installed"
POLICY_CONFIG_APPROVAL: Final[str] = "extension_approval"
POLICY_CONFIG_APPROVED: Final[str] = "extension_approved"
POLICY_CONFIG_DENIED: Final[str] = "extension_denied"
POLICY_CONFIG_DISABLED: Final[str] = "extension_disabled"
POLICY_CONFIG_KEYS: Final[tuple[str, ...]] = (
    POLICY_CONFIG_APPROVAL,
    POLICY_CONFIG_APPROVED,
    POLICY_CONFIG_DENIED,
    POLICY_CONFIG_DISABLED,
)


class SdkStorageBackend(StorageBackend):
    """框架存储与内核 StorageBackend 之间的适配"""

    def __init__(self, storage: Any) -> None:
        """初始化适配

        :param storage: [Any] 框架存储对象
        """
        self._storage = storage

    async def get(self, key: str, default: Any = None) -> Any:
        """读取键值

        :param key: [str] 完整键名
        :param default: [Any] 键不存在时返回的值 (默认: None)
        :return: Any 键对应的值
        """
        return await self._storage.aget(key, default)

    async def set(self, key: str, value: Any) -> None:
        """写入键值

        :param key: [str] 完整键名
        :param value: [Any] 待写入的值
        """
        await self._storage.aset(key, value)

    async def delete(self, key: str) -> None:
        """删除键

        :param key: [str] 完整键名
        """
        await self._storage.adelete(key)

    async def keys(self, prefix: str = "") -> list[str]:
        """列出键名

        :param prefix: [str] 只返回以该前缀开头的键 (默认: "")
        :return: list[str] 键名列表
        """
        stored = await self._storage.aget_all_keys()
        return sorted(str(key) for key in (stored or []) if str(key).startswith(prefix))


class ExtensionHost:
    """QvQChat 进程内的内核宿主

    :attribute main: [Any] 宿主模块实例
    :attribute events: [RunEventLog] 运行事件日志
    :attribute runs: [RunManager] 运行管理器
    :attribute interactions: [InteractionBroker] 交互中转
    :attribute registry: [ExtensionRegistry] 扩展注册表
    """

    main: Any
    events: RunEventLog
    runs: RunManager
    interactions: InteractionBroker
    registry: ExtensionRegistry
    _projected: set[str]

    def __init__(self, main: Any) -> None:
        """初始化宿主

        :param main: [Any] 宿主模块实例，需提供 cfg、logger、sdk.storage、sdk.module 与 registry
        """
        self.main = main
        self.events = RunEventLog(logger=main.logger)
        self.runs = RunManager(events=self.events)
        self.interactions = InteractionBroker(runs=self.runs, events=self.events, logger=main.logger)
        self.registry = ExtensionRegistry(
            policy=self.policy_from_config(main.cfg, main.logger),
            backend=SdkStorageBackend(main.sdk.storage),
            logger=main.logger,
            module_call=main.sdk.module.call,
            available_modules=main.sdk.module.list_registered,
        )
        self._projected = set()
        from ..runtime.execution import ExecutionRuntime

        self.execution = ExecutionRuntime(main, self.runs, self.events, self.registry.hooks, self.interactions)
        main.execution = self.execution

    @staticmethod
    def policy_from_config(
        cfg: Any,
        logger: Any,
        overrides: Mapping[str, Any] | None = None,
    ) -> PermissionPolicy:
        """按模块配置构造权限策略

        :param cfg: [Any] 模块配置
        :param logger: [Any] 日志对象，需提供 warning 方法
        :param overrides: [Mapping[str, Any] | None] 对配置项取值的覆盖，键为配置项名称；
            用于配置写入后尚未重载到模块时 (默认: None，直接读取配置)
        :return: PermissionPolicy 权限策略
        """
        try:
            return PermissionPolicy(
                denied=ExtensionHost._read_config(cfg, POLICY_CONFIG_DENIED, None, overrides) or None,
                approval=str(
                    ExtensionHost._read_config(cfg, POLICY_CONFIG_APPROVAL, DEFAULT_APPROVAL, overrides)
                    or DEFAULT_APPROVAL
                ),
                approved=tuple(ExtensionHost._read_config(cfg, POLICY_CONFIG_APPROVED, (), overrides) or ()),
            )
        except PermissionPolicyError as e:
            logger.warning(f"extension permission policy invalid, using defaults: {e}")
            return PermissionPolicy()

    @staticmethod
    def _read_config(cfg: Any, key: str, default: Any, overrides: Mapping[str, Any] | None) -> Any:
        if overrides and key in overrides:
            return overrides[key]
        return getattr(cfg, key, default)

    async def start(self) -> None:
        """装入内置工具扩展，让停用状态与配置对齐，并把内核工具目录投影到模块的工具注册表"""
        await self.execution.start()
        for source in BuiltinTools.sources(self.main):
            await self.registry.add(source)
        await self.registry.add(McpTools.source(self.main.mcp, project=self.project_tools))
        eco = getattr(self.main, "eco", None)
        if eco is not None:
            await self.registry.add(EcoTools.source(eco, project=self.project_tools))
        await self.reconcile_disabled()
        self.project_tools()

    async def apply_policy(self, overrides: Mapping[str, Any] | None = None) -> dict[str, str]:
        """按配置重建权限策略，让停用状态与配置对齐，然后同步工具投影

        :param overrides: [Mapping[str, Any] | None] 对配置项取值的覆盖，键为配置项名称 (默认: None，直接读取配置)
        :return: dict[str, str] 状态发生变化的扩展 id 到新状态名
        """
        changes = await self.registry.apply_policy(self.policy_from_config(self.main.cfg, self.main.logger, overrides))
        changes.update(await self.reconcile_disabled(overrides))
        self.project_tools()
        return changes

    async def reconcile_disabled(self, overrides: Mapping[str, Any] | None = None) -> dict[str, str]:
        """让注册表的停用状态与配置项 extension_disabled 一致

        :param overrides: [Mapping[str, Any] | None] 对配置项取值的覆盖，键为配置项名称 (默认: None，直接读取配置)
        :return: dict[str, str] 状态发生变化的扩展 id 到新状态名
        """
        listed = self._read_config(self.main.cfg, POLICY_CONFIG_DISABLED, (), overrides) or ()
        disabled = {str(item) for item in listed}
        changes: dict[str, str] = {}
        for entry in self.registry.entries:
            extension_id = entry.manifest.id
            if extension_id in disabled:
                if entry.state is not ExtensionState.DISABLED:
                    await self.registry.disable(extension_id)
                    changes[extension_id] = ExtensionState.DISABLED.value
            elif entry.state is ExtensionState.DISABLED:
                self.registry.enable(extension_id)
                changes[extension_id] = (await self.registry.activate(extension_id)).state.value
        return changes

    def project_tools(self) -> int:
        """把内核工具目录中带进程内处理器的可用工具按归属同步到模块的工具注册表

        :return: int 投影后的工具总数
        """
        tools_by_owner: dict[str, list[Tool]] = {}
        for record in self.registry.tools():
            if record.spec.handler is not None:
                tools_by_owner.setdefault(record.owner, []).append(Tool.from_spec(record.spec))
        for owner in self._projected - set(tools_by_owner):
            self.main.registry.unregister_by_owner(owner)
        self._projected = set(tools_by_owner)
        total = 0
        for owner, tools in tools_by_owner.items():
            total += self.main.registry.adopt(owner, tools)
        return total

    async def shutdown(self) -> None:
        """停用全部扩展、撤下投影的工具并关闭事件日志"""
        for owner in self._projected:
            self.main.registry.unregister_by_owner(owner)
        self._projected.clear()
        await self.execution.shutdown()
        await self.registry.shutdown()
        await self.events.close()
