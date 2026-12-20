"""内置工具的第一方扩展装载。"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Final, NamedTuple

from ..agent.tools import Tool, ToolRegistry
from ..core import (
    KIND_BUILTIN,
    Extension,
    ExtensionAPI,
    ExtensionManifest,
    ExtensionSource,
    Permission,
)
from ..shared.version import __version__
from ..tools_builtin import (
    a2ui,
    agent,
    code,
    computer,
    dev,
    docs,
    erispulse,
    files,
    flow,
    knowledge,
    memory,
    schedule,
    selfconfig,
    skilltools,
    takumi,
    todo,
    toolsearch,
    usermute,
    web,
)
from ..tools_builtin import (
    handover as handover_tools,
)

__all__ = [
    "BUILTIN_TOOL_MODULES",
    "BuiltinToolModule",
    "BuiltinTools",
    "BuiltinToolsExtension",
]

Registrar = Callable[[ToolRegistry, Any], None]


class BuiltinToolModule(NamedTuple):
    """一个内置工具模块的扩展声明

    :attribute module_name: [str] tools_builtin 下的模块名
    :attribute title: [str] 展示名
    :attribute registrar: [Registrar] 模块的 register 函数
    :attribute permissions: [Mapping[str, frozenset[Permission]]] 工具名到所需权限；未列出的工具不需要权限
    :attribute requires_modules: [tuple[str, ...]] 依赖的框架模块名
    """

    module_name: str
    title: str
    registrar: Registrar
    permissions: Mapping[str, frozenset[Permission]] = {}
    requires_modules: tuple[str, ...] = ()


class _Permissions:
    @staticmethod
    def of(*permissions: Permission) -> frozenset[Permission]:
        return frozenset(permissions)


_READ = _Permissions.of(Permission.STORAGE_READ)
_WRITE = _Permissions.of(Permission.STORAGE_WRITE)
_READ_WRITE = _Permissions.of(Permission.STORAGE_READ, Permission.STORAGE_WRITE)

BUILTIN_TOOL_MODULES: Final[tuple[BuiltinToolModule, ...]] = (
    BuiltinToolModule(
        "files",
        "文件沙箱",
        files.register,
        {
            "list_files": _Permissions.of(Permission.FS_READ),
            "read_file": _Permissions.of(Permission.FS_READ),
            "write_file": _Permissions.of(Permission.FS_WRITE),
            "delete_file": _Permissions.of(Permission.FS_WRITE),
            "zip_files": _Permissions.of(Permission.FS_WRITE),
            "unzip_file": _Permissions.of(Permission.FS_WRITE),
            "download_file": _Permissions.of(Permission.NETWORK, Permission.FS_WRITE),
        },
    ),
    BuiltinToolModule(
        "erispulse",
        "平台与消息",
        erispulse.register,
        {
            "send_message": _Permissions.of(Permission.MESSAGE_SEND),
            "send_dsl": _Permissions.of(Permission.MESSAGE_SEND),
            "recall_message": _Permissions.of(Permission.MESSAGE_SEND),
            "handle_request": _Permissions.of(Permission.MESSAGE_SEND),
            "call_adapter_api": _Permissions.of(Permission.ADAPTER_API),
            "call_module": _Permissions.of(Permission.MODULE_CALL),
            "list_services": _Permissions.of(Permission.MODULE_CALL),
            "list_events": _READ,
        },
    ),
    BuiltinToolModule(
        "computer",
        "主机操作",
        computer.register,
        {
            "run_command": _Permissions.of(Permission.SHELL_EXEC),
            "read_file": _Permissions.of(Permission.FS_READ),
            "list_dir": _Permissions.of(Permission.FS_READ),
            "view_image": _Permissions.of(Permission.FS_READ),
            "write_file": _Permissions.of(Permission.FS_WRITE),
        },
    ),
    BuiltinToolModule(
        "code",
        "代码执行",
        code.register,
        {
            "run_python": _Permissions.of(Permission.SHELL_EXEC),
            "run_python_sdk": _Permissions.of(Permission.SHELL_EXEC),
        },
    ),
    BuiltinToolModule(
        "memory",
        "长期记忆",
        memory.register,
        {
            "remember": _WRITE,
            "forget": _WRITE,
            "recall": _READ,
            "list_memory": _READ,
        },
    ),
    BuiltinToolModule(
        "knowledge",
        "知识库",
        knowledge.register,
        {
            "knowledge_search": _READ,
            "knowledge_add": _WRITE,
            "knowledge_update": _WRITE,
            "knowledge_delete": _WRITE,
        },
    ),
    BuiltinToolModule(
        "schedule",
        "定时任务",
        schedule.register,
        {
            name: _Permissions.of(Permission.SCHEDULE)
            for name in (
                "create_scheduled_task",
                "update_scheduled_task",
                "cancel_scheduled_task",
                "run_scheduled_task",
                "list_scheduled_tasks",
            )
        },
    ),
    BuiltinToolModule(
        "todo",
        "待办清单",
        todo.register,
        {
            "todo_write": _WRITE,
            "todo_update": _WRITE,
            "todo_list": _READ,
        },
    ),
    BuiltinToolModule(
        "usermute", "用户屏蔽", usermute.register, {"user_mute": _Permissions.of(Permission.CONFIG_WRITE)}
    ),
    BuiltinToolModule(
        "skilltools",
        "技能",
        skilltools.register,
        {
            "load_skill": _READ,
            "list_skills": _READ,
            "save_skill": _WRITE,
        },
    ),
    BuiltinToolModule("agent", "子智能体", agent.register, {"spawn_agent": _Permissions.of(Permission.AGENT_SPAWN)}),
    BuiltinToolModule(
        "flow",
        "工作流",
        flow.register,
        {
            "flow_list": _READ,
            "flow_get": _READ,
            "flow_save": _WRITE,
            "flow_delete": _WRITE,
            "role_save": _WRITE,
            "role_delete": _WRITE,
            "flow_run": _Permissions.of(Permission.AGENT_SPAWN),
        },
    ),
    BuiltinToolModule(
        "handover",
        "会话让渡",
        handover_tools.register,
        {"handover_session": _Permissions.of(Permission.AGENT_SPAWN)},
    ),
    BuiltinToolModule(
        "selfconfig",
        "自配置",
        selfconfig.register,
        {
            name: _Permissions.of(Permission.CONFIG_WRITE)
            for name in (
                "manage_models",
                "manage_mcp",
                "manage_personas",
                "manage_config",
                "manage_plugin_config",
                "manage_identity",
                "session_settings",
            )
        },
    ),
    BuiltinToolModule(
        "takumi",
        "图片渲染",
        takumi.register,
        {"render_image": _Permissions.of(Permission.MODULE_CALL)},
        ("Takumi",),
    ),
    BuiltinToolModule(
        "docs",
        "框架文档",
        docs.register,
        {
            "search_erispulse_docs": _READ,
            "read_erispulse_doc": _READ,
            "refresh_docs": _Permissions.of(Permission.NETWORK),
        },
    ),
    BuiltinToolModule(
        "web",
        "联网",
        web.register,
        {
            "web_search": _Permissions.of(Permission.NETWORK),
            "web_fetch": _Permissions.of(Permission.NETWORK),
        },
    ),
    BuiltinToolModule("dev", "开发工具", dev.register, {"reload_module": _Permissions.of(Permission.MODULE_ADMIN)}),
    BuiltinToolModule(
        "a2ui",
        "界面组件",
        a2ui.register,
        {"a2ui": frozenset()},
    ),
    BuiltinToolModule(
        "toolsearch",
        "工具查找",
        toolsearch.register,
        {"tool_search": frozenset()},
    ),
)


class _ToolSink(ToolRegistry):
    tools: list[Tool]

    def __init__(self) -> None:
        super().__init__()
        self.tools = []

    def register(self, tool: Tool, *, owner: str = "") -> None:
        self.tools.append(tool)


class BuiltinToolsExtension(Extension):
    """一个内置工具模块对应的内核扩展"""

    def __init__(
        self,
        api: ExtensionAPI,
        manifest: ExtensionManifest,
        *,
        registrar: Registrar,
        permissions: Mapping[str, frozenset[Permission]],
        main: Any,
    ) -> None:
        """初始化扩展

        :param api: [ExtensionAPI] 内核注入的 API 门面
        :param manifest: [ExtensionManifest] 扩展清单
        :param registrar: [Registrar] 内置模块的 register 函数
        :param permissions: [Mapping[str, frozenset[Permission]]] 工具名到所需权限
        :param main: [Any] 宿主模块实例
        """
        super().__init__(api)
        self._manifest = manifest
        self._registrar = registrar
        self._permissions = permissions
        self._main = main

    @property
    def manifest(self) -> ExtensionManifest:
        """扩展清单

        :return: ExtensionManifest 构造时给出的清单
        """
        return self._manifest

    async def on_activate(self) -> None:
        """激活回调：执行内置模块的 register 函数并发布其工具"""
        tools = BuiltinTools.collect(self._registrar, self._main)
        specs = [tool.to_spec(self._permissions.get(tool.name)) for tool in tools]
        self.api.publish_tools(specs)


class BuiltinTools:
    """内置工具扩展的来源构造"""

    @classmethod
    def collect(cls, registrar: Registrar, main: Any) -> list[Tool]:
        """执行一个内置模块的 register 函数并收集它注册的工具

        :param registrar: [Registrar] 内置模块的 register 函数
        :param main: [Any] 宿主模块实例
        :return: list[Tool] 该模块注册的工具，按注册顺序排列
        """
        sink = _ToolSink()
        registrar(sink, main)
        return sink.tools

    @classmethod
    def sources(cls, main: Any) -> tuple[ExtensionSource, ...]:
        """构造全部内置工具模块的扩展来源

        :param main: [Any] 宿主模块实例
        :return: tuple[ExtensionSource, ...] 按 BUILTIN_TOOL_MODULES 的顺序排列
        """
        return tuple(cls._source(main, module) for module in BUILTIN_TOOL_MODULES)

    @classmethod
    def manifest_of(cls, module: BuiltinToolModule) -> ExtensionManifest:
        """构造一个内置工具模块的扩展清单

        :param module: [BuiltinToolModule] 内置工具模块的扩展声明
        :return: ExtensionManifest 清单；权限为该模块全部工具所需权限的并集
        """
        permissions: set[Permission] = {Permission.TOOLS_REGISTER}
        for needed in module.permissions.values():
            permissions.update(needed)
        return ExtensionManifest.from_dict(
            {
                "id": f"qvq.tools.{module.module_name}",
                "name": module.title,
                "version": __version__,
                "description": f"内置工具模块 {module.module_name}",
                "permissions": sorted(item.value for item in permissions),
                "requires_modules": list(module.requires_modules),
            },
            first_party=True,
        )

    @classmethod
    def _source(cls, main: Any, module: BuiltinToolModule) -> ExtensionSource:
        manifest = cls.manifest_of(module)

        async def factory(api: ExtensionAPI) -> BuiltinToolsExtension:
            return BuiltinToolsExtension(
                api, manifest, registrar=module.registrar, permissions=module.permissions, main=main
            )

        return ExtensionSource(factory=factory, kind=KIND_BUILTIN, key=manifest.id, manifest=manifest)
