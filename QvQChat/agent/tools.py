from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from ..shared import texts, utils
from ..core.contributions import RISK_DANGER, RISK_SAFE, ToolHandler, ToolSpec
from ..core.permissions import Permission
from ..core.tools import PublishResult

Handler = Callable[..., Awaitable[Any]]


@dataclass
class ToolContext:
    """工具调用的上下文

    :attribute main: [Any] 宿主模块实例
    :attribute sdk: [Any] 框架 SDK
    :attribute config: [Any] 模块配置
    :attribute chat_key: [str] 会话键
    :attribute session_key: [str] 框架交互会话键
    :attribute platform: [str] 平台名
    :attribute detail_type: [str] 会话类型
    :attribute target_id: [str] 会话目标 id
    :attribute user_id: [str] 触发用户 id
    :attribute event: [Any] 触发事件对象，非聊天来源为 None
    :attribute origin: [str] 运行来源
    :attribute confirmer: [Any] 聊天内确认函数，形态为 confirmer(ctx, text, timeout)，不可交互时为 None
    :attribute sent_log: [list] 本次运行内已投递的记录，每项为 (平台, 会话类型, 目标 id)
    :attribute scene_note: [str] 场景注记，子智能体启动时注入其 system
    :attribute parent_chat_key: [str] 父会话键，子智能体回溯来源用
    :attribute self_id: [str] 接收本会话事件的机器人账户；多账户后端下主动发送绑定该账户，空串表示默认账户
    :attribute on_tool_event: [Any] 本轮工具事件回调，子智能体经它透传内部步骤
    :attribute run_kind: [str] 运行管线形态覆盖（如 handover），空串按来源推导
    :attribute run_chat_key: [str] 运行归属的会话键覆盖；非空时工具上下文 chat_key 不变但运行记录挂到该键
    :attribute ui_surfaces: [list[dict[str, Any]]] 本轮渲染的 A2UI 界面，由 Dashboard 路径持久化到消息 meta
    :attribute tool_catalog: [list[dict[str, Any]]] 本轮隐藏/可搜索的工具 schema（由 runner 填充，供 tool_search 检索）
    """

    main: Any = None
    sdk: Any = None
    config: Any = None
    chat_key: str = ""
    session_key: str = ""
    platform: str = ""
    detail_type: str = ""
    target_id: str = ""
    user_id: str = ""
    event: Any = None
    origin: str = "chat"
    confirmer: Any = None
    sent_log: list = field(default_factory=list)
    scene_note: str = ""
    parent_chat_key: str = ""
    self_id: str = ""
    run_kind: str = ""
    run_chat_key: str = ""
    on_tool_event: Any = None
    run_id: str = ""
    root_run_id: str = ""
    parent_run_id: str = ""
    cause_run_id: str = ""
    allowed_tools: frozenset[str] | None = None
    output_budget: int = 0
    request_scope: dict[str, Any] = field(default_factory=dict)
    ui_surfaces: list[dict[str, Any]] = field(default_factory=list)
    tool_catalog: list[dict[str, Any]] = field(default_factory=list)

    async def confirm(self, text: str, timeout: int = 60) -> bool:
        """在聊天内请求用户确认

        :param text: [str] 确认提示
        :param timeout: [int] 等待超时（秒） (默认: 60)
        :return: bool 用户同意为 True；没有确认函数或超时为 False
        """
        from ..runtime.execution import ExecutionRuntime

        scope = ExecutionRuntime.current()
        if scope is not None:
            return await scope.runtime.confirm(text, timeout)
        if self.confirmer is None:
            return False
        return bool(await self.confirmer(self, text, timeout))


@dataclass
class Tool:
    """一个工具

    :attribute name: [str] 工具名
    :attribute description: [str] 提供给模型的工具说明
    :attribute parameters: [dict] 参数的 JSON Schema 对象
    :attribute handler: [Handler] 处理器，调用形态为 handler(ctx, **arguments)
    :attribute origin: [str] 来源分类，用于统计与展示
    :attribute danger: [bool] 是否为有副作用的危险操作
    :attribute meta: [dict] 附加信息
    :attribute access: [str] 访问级别："safe" 所有用户可触发，"admin" 仅管理员可触发
    :attribute dedupe_success: [bool] 同一回合内以相同参数成功调用后，后续相同调用是否被短路；
        结果随调用变化的工具须为 False
    :attribute owner: [str] 发布该工具的扩展 id，直接注册的工具为空串
    """

    name: str
    description: str
    parameters: dict
    handler: Handler
    origin: str = "builtin"
    danger: bool = False
    meta: dict = field(default_factory=dict)
    access: str = "admin"
    dedupe_success: bool = False
    owner: str = ""

    def to_spec(self, permissions: frozenset[Permission] | None = None) -> ToolSpec:
        """转换为内核的工具贡献

        :param permissions: [frozenset[Permission] | None] 该工具所需的权限 (默认: None，不需要权限)
        :return: ToolSpec 工具贡献；danger 标记映射为 risk 字段
        """
        return ToolSpec(
            name=self.name,
            description=self.description,
            parameters=dict(self.parameters),
            handler=self.handler,
            access=self.access,
            risk=RISK_DANGER if self.danger else RISK_SAFE,
            permissions=permissions or frozenset(),
            dedupe_success=self.dedupe_success,
            origin=self.origin or "builtin",
            meta=dict(self.meta),
        )

    @classmethod
    def from_spec(cls, spec: ToolSpec) -> "Tool":
        """由内核的工具贡献构造

        :param spec: [ToolSpec] 工具贡献
        :return: Tool 工具
        :raises ValueError: 工具贡献没有进程内处理器时抛出
        """
        handler: ToolHandler | None = spec.handler
        if handler is None:
            raise ValueError(f"tool {spec.name} has no in-process handler")
        return cls(
            name=spec.name,
            description=spec.description,
            parameters=dict(spec.parameters),
            handler=handler,
            origin=spec.origin,
            danger=spec.risk == RISK_DANGER,
            meta=dict(spec.meta),
            access=spec.access,
            dedupe_success=spec.dedupe_success,
        )


def _allowed(name: str, whitelist: list[str] | None) -> bool:
    return whitelist is None or utils.match_pattern(name, whitelist)


class ToolRegistry:
    """工具注册表"""

    def __init__(self):
        self._tools: dict[str, Tool] = {}
        self._owners: dict[str, str] = {}

    def register(self, tool: Tool, *, owner: str = "") -> None:
        """登记一个工具；同名工具被覆盖

        :param tool: [Tool] 工具
        :param owner: [str] 发布该工具的扩展 id (默认: "")
        """
        tool.owner = owner
        self._tools[tool.name] = tool
        self._owners[tool.name] = owner

    def unregister(self, name: str) -> None:
        """移除一个工具

        :param name: [str] 工具名
        """
        self._tools.pop(name, None)
        self._owners.pop(name, None)

    def unregister_prefix(self, prefix: str) -> int:
        """移除名字以某前缀开头的全部工具

        :param prefix: [str] 工具名前缀
        :return: int 被移除的工具数量
        """
        names = [n for n in self._tools if n.startswith(prefix)]
        for name in names:
            del self._tools[name]
            self._owners.pop(name, None)
        return len(names)

    def unregister_by_owner(self, owner: str) -> int:
        """移除某扩展发布的全部工具

        :param owner: [str] 扩展 id
        :return: int 被移除的工具数量
        """
        names = [n for n, holder in self._owners.items() if holder == owner]
        for name in names:
            self.unregister(name)
        return len(names)

    def adopt(self, owner: str, tools: list[Tool]) -> int:
        """把某扩展名下的工具整体替换为给定列表

        :param owner: [str] 扩展 id
        :param tools: [list[Tool]] 该扩展的当前全部工具
        :return: int 替换后该扩展名下的工具数量
        """
        self.unregister_by_owner(owner)
        for tool in tools:
            self.register(tool, owner=owner)
        return len(tools)

    def adopt_specs(self, owner: str, specs: list[ToolSpec]) -> PublishResult:
        """把某扩展名下的工具整体替换为给定的工具贡献

        :param owner: [str] 扩展 id
        :param specs: [list[ToolSpec]] 该扩展的当前全部工具贡献
        :return: PublishResult 发布结果，published 为登记的工具名
        :raises ValueError: 某个工具贡献没有进程内处理器时抛出
        """
        tools = [Tool.from_spec(spec) for spec in specs]
        self.adopt(owner, tools)
        return PublishResult(owner=owner, published=tuple(spec.name for spec in specs))

    def owner_of(self, name: str) -> str:
        """查询发布某工具的扩展

        :param name: [str] 工具名
        :return: str 扩展 id；工具未登记或为直接注册时为空串
        """
        return self._owners.get(name, "")

    def get(self, name: str) -> Tool | None:
        """按工具名查询

        :param name: [str] 工具名
        :return: Tool | None 工具；未登记时为 None
        """
        return self._tools.get(name)

    def list(self, origin: str | None = None) -> list[Tool]:
        """列出工具

        :param origin: [str | None] 只返回该来源分类的工具，None 表示全部 (默认: None)
        :return: list[Tool] 工具列表
        """
        tools = list(self._tools.values())
        if origin:
            tools = [t for t in tools if t.origin == origin]
        return tools

    def count_by_origin(self) -> dict[str, int]:
        """按来源分类统计工具数量

        :return: dict[str, int] 来源分类到数量的映射
        """
        counts: dict[str, int] = {}
        for tool in self._tools.values():
            counts[tool.origin] = counts.get(tool.origin, 0) + 1
        return counts

    @staticmethod
    def _disabled_match(name: str, disabled: list[str]) -> bool:
        return utils.match_pattern(name, disabled)

    def llm_schemas(self, whitelist: list[str] | None = None, disabled: list[str] | None = None) -> list[dict]:
        """生成提供给模型的工具 schema 列表

        :param whitelist: [list[str] | None] 只保留匹配的工具名模式，None 表示不过滤 (默认: None)
        :param disabled: [list[str] | None] 排除匹配的工具名模式 (默认: None)
        :return: list[dict] 工具 schema 列表
        """
        schemas: list[dict] = []
        for tool in self._tools.values():
            if disabled and self._disabled_match(tool.name, disabled):
                continue
            if not _allowed(tool.name, whitelist):
                continue
            schemas.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.parameters,
                    },
                }
            )
        return schemas

    async def invoke(
        self, name: str, arguments: dict, ctx: ToolContext, timeout: float = 120.0, meta: dict | None = None
    ) -> str:
        """执行工具。失败不抛异常，返回错误文案

        :param name: [str] 工具名
        :param arguments: [dict] 工具参数
        :param ctx: [ToolContext] 调用上下文
        :param timeout: [float] 调用超时（秒） (默认: 120.0)
        :param meta: [dict | None] 输出参数：调用失败时置 meta["error"]=True，权限拒绝不计为失败 (默认: None)
        :return: str 工具输出的文本；失败时为错误文案
        """
        if ctx.allowed_tools is not None and name not in ctx.allowed_tools:
            if meta is not None:
                meta["error"] = True
            return texts.t("tool_scope_denied", name=name)
        tool = self._tools.get(name)
        if tool is None:
            if meta is not None:
                meta["error"] = True
            return texts.t("tool_not_found", name=name)
        if ctx.main is not None:
            checker = getattr(ctx.main, "check_tool_permission", None)
            if checker is not None:
                allowed, reason = checker(tool, ctx)
                if not allowed:
                    return reason
        try:
            result = await asyncio.wait_for(tool.handler(ctx, **(arguments or {})), timeout=timeout)
        except asyncio.TimeoutError:
            if meta is not None:
                meta["error"] = True
            return texts.t("tool_timeout", name=name, seconds=int(timeout))
        except TypeError as e:
            if meta is not None:
                meta["error"] = True
            return texts.t("tool_param_error", name=name, error=e)
        except Exception as e:
            if meta is not None:
                meta["error"] = True
            return texts.t("tool_error", name=name, error=f"{type(e).__name__}: {e}")
        return utils.to_text(result)
