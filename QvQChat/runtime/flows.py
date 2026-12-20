"""流程运行服务：流程与角色定义的持久化、节点执行与进度事件。"""

from __future__ import annotations

import asyncio
import inspect
import json
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from ..agent.runner import AgentRunner
from ..agent.tools import ToolContext
from ..core.constants import (
    FLOW_DEFS_MAX,
    FLOW_STEP_OUTPUT_MAX_CHARS,
    ROLE_DEFS_MAX,
    ROLE_DEFAULT_MAX_ROUNDS,
)
from ..core.errors import FlowError
from ..core.flow import FlowEdge, FlowNode, FlowSpec, RoleSpec, render_text, render_value, resolve_path
from ..core.interaction import InteractionKind, InteractionRequest
from ..shared import utils
from ..shared.constants import EXECUTION_PREVIEW_CHARS

__all__ = ["FLOW_EVENT_TYPE", "FLOWS_KEY", "ROLES_KEY", "FlowResult", "FlowRuntime"]

FLOWS_KEY = "QvQChat:flows"
ROLES_KEY = "QvQChat:roles"
FLOW_EVENT_TYPE = "run.note"


@dataclass
class FlowResult:
    """一次流程运行的产出

    :attribute flow_id: [str] 流程 id
    :attribute run_id: [str] 流程根运行 id
    :attribute text: [str] 最后一个执行节点的文本输出
    :attribute steps: [dict[str, dict[str, Any]]] 节点 id 到节点结果（kind、text、ok、skipped 或 error）的映射
    """

    flow_id: str = ""
    run_id: str = ""
    text: str = ""
    steps: dict[str, dict[str, Any]] = field(default_factory=dict)


class FlowRuntime:
    """流程（flow）与角色（role）定义的存储与执行器

    :attribute main: [Any] 宿主模块实例，需提供 sdk.storage、registry、pool；有 execution 时节点运行接入统一运行树
    """

    def __init__(self, main: Any) -> None:
        """初始化流程运行服务

        :param main: [Any] 宿主模块实例
        """
        self.main = main
        self.sdk = main.sdk
        self.logger = getattr(main, "logger", None)
        self._lock = asyncio.Lock()
        self._external_flows: tuple[FlowSpec, ...] = ()
        self._external_roles: tuple[RoleSpec, ...] = ()

    async def _load(self, key: str) -> list[dict[str, Any]]:
        """读取一个定义列表

        :param key: [str] 存储键
        :return: list[dict[str, Any]] 记录列表
        """
        data = await self.sdk.storage.aget(key, [])
        return [dict(item) for item in data if isinstance(item, dict)] if isinstance(data, list) else []

    async def _save(self, key: str, records: list[dict[str, Any]]) -> None:
        """写入一个定义列表

        :param key: [str] 存储键
        :param records: [list[dict[str, Any]]] 记录列表
        """
        await self.sdk.storage.aset(key, records)

    async def _upsert(self, key: str, ident: str, spec: dict[str, Any], owner: str, limit: int, what: str) -> None:
        """新增或覆盖一条定义

        :param key: [str] 存储键
        :param ident: [str] 定义 id
        :param spec: [dict[str, Any]] 定义正文
        :param owner: [str] 来源标记
        :param limit: [int] 定义数量上限
        :param what: [str] 定义类别名，用于错误信息
        :raises FlowError: 新增时数量已达上限
        """
        async with self._lock:
            records = await self._load(key)
            record = {"id": ident, "owner": owner, "updated": time.time(), "spec": spec}
            for index, item in enumerate(records):
                if item.get("id") == ident:
                    records[index] = record
                    break
            else:
                if len(records) >= limit:
                    raise FlowError(f"{what} limit reached ({limit})")
                records.append(record)
            await self._save(key, records)

    async def _delete(self, key: str, ident: str) -> bool:
        """删除一条定义

        :param key: [str] 存储键
        :param ident: [str] 定义 id
        :return: bool 存在并已删除时为 True
        """
        if not ident:
            return False
        async with self._lock:
            records = await self._load(key)
            kept = [item for item in records if item.get("id") != ident]
            if len(kept) == len(records):
                return False
            await self._save(key, kept)
            return True

    async def roles(self) -> list[RoleSpec]:
        """列出全部角色定义（用户保存优先，其次是生态模块贡献的外部角色）

        :return: list[RoleSpec] 按保存顺序排列；存储中不合法的记录被跳过
        """
        result: list[RoleSpec] = []
        for item in await self._load(ROLES_KEY):
            raw = item.get("spec")
            if not isinstance(raw, Mapping):
                continue
            try:
                result.append(RoleSpec.from_dict(raw))
            except FlowError as e:
                if self.logger is not None:
                    self.logger.debug(f"skip invalid role {item.get('id')}: {e}")
        known = {role.id for role in result}
        result.extend(role for role in self._external_roles if role.id not in known)
        return result

    async def get_role(self, role_id: str) -> RoleSpec | None:
        """按 id 查询角色定义

        :param role_id: [str] 角色 id
        :return: RoleSpec | None 角色定义；不存在时为 None
        """
        return next((role for role in await self.roles() if role.id == role_id), None)

    async def flows(self) -> list[FlowSpec]:
        """列出全部流程定义（用户保存优先，其次是生态模块贡献的外部流程）

        :return: list[FlowSpec] 按保存顺序排列；存储中不合法的记录被跳过
        """
        result: list[FlowSpec] = []
        for item in await self._load(FLOWS_KEY):
            raw = item.get("spec")
            if not isinstance(raw, Mapping):
                continue
            try:
                result.append(FlowSpec.from_dict(raw))
            except FlowError as e:
                if self.logger is not None:
                    self.logger.debug(f"skip invalid flow {item.get('id')}: {e}")
        known = {flow.id for flow in result}
        result.extend(flow for flow in self._external_flows if flow.id not in known)
        return result

    async def replace_external(
        self,
        flows: Mapping[str, list[Any]] | None = None,
        roles: Mapping[str, list[Any]] | None = None,
    ) -> None:
        """用生态模块的 qvq_flows / qvq_roles 声明整体替换外部流程与角色

        外部定义只保存在内存中，不写入存储；每次刷新整体替换，模块卸载即回收。
        用户保存的同 id 定义优先生效；多个模块声明同 id 时按模块名排序先到先得。

        :param flows: [Mapping[str, list[Any]] | None] 模块名到流程定义列表的映射
        :param roles: [Mapping[str, list[Any]] | None] 模块名到角色定义列表的映射
        """
        parsed_roles: list[RoleSpec] = []
        seen_roles: set[str] = set()
        role_map = roles or {}
        for module in sorted(role_map):
            for index, raw in enumerate(role_map.get(module) or []):
                try:
                    spec = raw if isinstance(raw, RoleSpec) else RoleSpec.from_dict(raw)
                except (FlowError, TypeError) as e:
                    if self.logger is not None:
                        self.logger.debug(f"skip external role {module}[{index}]: {e}")
                    continue
                if spec.id in seen_roles:
                    if self.logger is not None:
                        self.logger.debug(f"skip duplicate external role {spec.id} from {module}")
                    continue
                seen_roles.add(spec.id)
                parsed_roles.append(spec)
        parsed_flows: list[FlowSpec] = []
        seen_flows: set[str] = set()
        flow_map = flows or {}
        for module in sorted(flow_map):
            for index, raw in enumerate(flow_map.get(module) or []):
                try:
                    spec = raw if isinstance(raw, FlowSpec) else FlowSpec.from_dict(raw)
                except (FlowError, TypeError) as e:
                    if self.logger is not None:
                        self.logger.debug(f"skip external flow {module}[{index}]: {e}")
                    continue
                if spec.id in seen_flows:
                    if self.logger is not None:
                        self.logger.debug(f"skip duplicate external flow {spec.id} from {module}")
                    continue
                seen_flows.add(spec.id)
                parsed_flows.append(spec)
        async with self._lock:
            self._external_roles = tuple(parsed_roles)
            self._external_flows = tuple(parsed_flows)

    async def get_flow(self, flow_id: str) -> FlowSpec | None:
        """按 id 查询流程定义

        :param flow_id: [str] 流程 id
        :return: FlowSpec | None 流程定义；不存在时为 None
        """
        return next((flow for flow in await self.flows() if flow.id == flow_id), None)

    async def save_role(self, data: Mapping[str, Any] | RoleSpec, *, owner: str = "user") -> RoleSpec:
        """保存角色定义，同 id 覆盖

        :param data: [Mapping[str, Any] | RoleSpec] 角色字段或定义
        :param owner: [str] 来源标记 (默认: "user")
        :return: RoleSpec 校验通过的已保存定义
        :raises FlowError: 校验不合法或数量达到上限时抛出
        """
        spec = data if isinstance(data, RoleSpec) else RoleSpec.from_dict(data)
        await self._upsert(ROLES_KEY, spec.id, spec.to_dict(), owner, ROLE_DEFS_MAX, "role")
        return spec

    async def delete_role(self, role_id: str) -> bool:
        """删除角色定义

        :param role_id: [str] 角色 id
        :return: bool 存在并已删除时为 True
        """
        return await self._delete(ROLES_KEY, role_id)

    async def save_flow(self, data: Mapping[str, Any] | FlowSpec, *, owner: str = "user") -> FlowSpec:
        """保存流程定义，同 id 覆盖

        :param data: [Mapping[str, Any] | FlowSpec] 流程字段或定义
        :param owner: [str] 来源标记 (默认: "user")
        :return: FlowSpec 校验通过的已保存定义
        :raises FlowError: 校验不合法或数量达到上限时抛出
        """
        spec = data if isinstance(data, FlowSpec) else FlowSpec.from_dict(data)
        await self._upsert(FLOWS_KEY, spec.id, spec.to_dict(), owner, FLOW_DEFS_MAX, "flow")
        return spec

    async def delete_flow(self, flow_id: str) -> bool:
        """删除流程定义

        :param flow_id: [str] 流程 id
        :return: bool 存在并已删除时为 True
        """
        return await self._delete(FLOWS_KEY, flow_id)

    def _entry_ctx(self, *, chat_key: str, user_id: str) -> ToolContext:
        """构造接口触发的流程上下文

        :param chat_key: [str] 会话键
        :param user_id: [str] 触发用户 id
        :return: ToolContext 运行形态为 flow、来源为 dashboard 的上下文
        """
        platform, detail_type, target_id = "", "", ""
        if chat_key:
            parts = chat_key.split(":")
            if len(parts) >= 3:
                platform, detail_type, target_id = parts[0], parts[1], ":".join(parts[2:])
        return ToolContext(
            main=self.main,
            sdk=self.main.sdk,
            config=self.main.cfg,
            chat_key=chat_key,
            session_key=chat_key,
            platform=platform,
            detail_type=detail_type,
            target_id=target_id,
            user_id=user_id,
            origin="dashboard",
            run_kind="flow",
        )

    def _tool_entry_ctx(self, ctx: Any) -> ToolContext:
        """构造工具触发的流程上下文，根运行挂在调用方运行之下

        :param ctx: [Any] 调用方工具上下文
        :return: ToolContext 运行形态为 flow、父运行为调用方运行的上下文
        """
        parent_id = str(getattr(ctx, "run_id", "") or "")
        return ToolContext(
            main=self.main,
            sdk=self.main.sdk,
            config=getattr(ctx, "config", None) or self.main.cfg,
            chat_key=str(getattr(ctx, "chat_key", "") or ""),
            session_key=str(getattr(ctx, "session_key", "") or ""),
            platform=str(getattr(ctx, "platform", "") or ""),
            detail_type=str(getattr(ctx, "detail_type", "") or ""),
            target_id=str(getattr(ctx, "target_id", "") or ""),
            user_id=str(getattr(ctx, "user_id", "") or ""),
            event=getattr(ctx, "event", None),
            origin="flow",
            confirmer=getattr(ctx, "confirmer", None),
            scene_note=str(getattr(ctx, "scene_note", "") or ""),
            parent_chat_key="",
            self_id=str(getattr(ctx, "self_id", "") or ""),
            run_kind="flow",
            parent_run_id=parent_id,
            root_run_id=str(getattr(ctx, "root_run_id", "") or ""),
            cause_run_id=parent_id,
        )

    def _child_ctx(
        self,
        base: Any,
        *,
        flow_run_id: str,
        root_id: str,
        tools: tuple[str, ...] | None,
        rounds: int,
    ) -> ToolContext:
        """构造流程节点的子上下文，节点运行以流程根运行为父运行

        :param base: [Any] 流程入口工具上下文
        :param flow_run_id: [str] 流程根运行 id
        :param root_id: [str] 运行树根 id
        :param tools: [tuple[str, ...] | None] 工具白名单；空元组表示不开放工具
        :param rounds: [int] 单次节点执行的最大工具轮次
        :return: ToolContext 节点子运行上下文
        """
        cfg = getattr(base, "config", None) or getattr(self.main, "cfg", None)
        data = dict(vars(cfg)) if cfg is not None else {}
        data["max_tool_rounds"] = rounds
        sub_cfg = SimpleNamespace(**data)
        allowed = frozenset(tools) if tools is not None and not tools else None
        return ToolContext(
            main=self.main,
            sdk=self.main.sdk,
            config=sub_cfg,
            chat_key=str(getattr(base, "chat_key", "") or ""),
            session_key=str(getattr(base, "session_key", "") or ""),
            platform=str(getattr(base, "platform", "") or ""),
            detail_type=str(getattr(base, "detail_type", "") or ""),
            target_id=str(getattr(base, "target_id", "") or ""),
            user_id=str(getattr(base, "user_id", "") or ""),
            event=getattr(base, "event", None),
            origin="flow",
            confirmer=getattr(base, "confirmer", None),
            scene_note=getattr(base, "scene_note", "") or "",
            parent_chat_key="",
            self_id=str(getattr(base, "self_id", "") or ""),
            run_kind="flow",
            parent_run_id=flow_run_id,
            root_run_id=root_id,
            allowed_tools=allowed,
        )

    async def _emit(self, run_id: str, data: dict[str, Any]) -> None:
        """写入一条流程进度观测事件

        :param run_id: [str] 流程根运行 id
        :param data: [dict[str, Any]] 事件内容，自动带上 event=flow
        """
        execution = getattr(self.main, "execution", None)
        if execution is None or not run_id:
            return
        await execution.emit(FLOW_EVENT_TYPE, run_id, {"event": "flow", **data})

    async def run(
        self,
        flow: FlowSpec | str,
        *,
        inputs: Mapping[str, Any] | None = None,
        ctx: Any = None,
        chat_key: str = "",
        user_id: str = "",
    ) -> FlowResult:
        """执行一个流程

        :param flow: [FlowSpec | str] 流程定义或其 id
        :param inputs: [Mapping[str, Any] | None] 流程输入，节点模板经 {{input.<name>}} 取值 (默认: None，空输入)
        :param ctx: [Any] 触发方的工具上下文；给出时流程根运行挂在其运行之下 (默认: None，按接口触发构造)
        :param chat_key: [str] 未给出 ctx 时的会话键 (默认: "")
        :param user_id: [str] 未给出 ctx 时的触发用户 id (默认: "")
        :return: FlowResult 流程运行结果
        :raises FlowError: 流程不存在或节点执行失败时抛出
        """
        spec = flow if isinstance(flow, FlowSpec) else await self.get_flow(str(flow))
        if spec is None:
            raise FlowError(f"flow not found: {flow}")
        entry = self._entry_ctx(chat_key=chat_key, user_id=user_id) if ctx is None else self._tool_entry_ctx(ctx)
        payload: dict[str, Any] = {str(key): value for key, value in dict(inputs or {}).items()}
        execution = getattr(self.main, "execution", None)

        async def operate() -> FlowResult:
            return await self._run_nodes(spec, payload, entry)

        if execution is None:
            return await operate()
        result: FlowResult = await execution.execute(entry, operate, text=f"flow:{spec.id}")
        return result

    async def _run_nodes(self, spec: FlowSpec, inputs: dict[str, Any], entry: ToolContext) -> FlowResult:
        """按边依次执行流程节点并记录每步结果

        :param spec: [FlowSpec] 流程定义
        :param inputs: [dict[str, Any]] 流程输入
        :param entry: [ToolContext] 流程入口上下文
        :return: FlowResult 流程运行结果
        :raises FlowError: 节点失败或人工输入未获回答时抛出
        """
        from .execution import ExecutionRuntime

        current = ExecutionRuntime.current()
        flow_run_id = current.run.id if current is not None else ""
        root_id = current.root_id if current is not None else flow_run_id
        edges = spec.resolved_edges()
        nodes = {node.id: node for node in spec.nodes}
        steps: dict[str, dict[str, Any]] = {}
        states: dict[str, str] = {}
        remaining = [node.id for node in spec.nodes]
        last_text = ""
        await self._emit(flow_run_id, {"flow_id": spec.id, "status": "started", "nodes": len(spec.nodes)})
        while remaining:
            node = next((nodes[node_id] for node_id in remaining if self._ready(node_id, edges, states)), None)
            if node is None:
                raise FlowError(f"flow {spec.id}: no executable node among {remaining}")
            remaining.remove(node.id)
            incoming = [edge for edge in edges if edge.target == node.id]
            scope: dict[str, Any] = {"input": inputs, "steps": steps, "vars": {}}
            if incoming and not any(self._edge_passes(edge, states, scope) for edge in incoming):
                states[node.id] = "skipped"
                steps[node.id] = {"kind": node.kind, "text": "", "ok": True, "skipped": True}
                await self._emit(flow_run_id, {"flow_id": spec.id, "node": node.id, "kind": node.kind, "status": "skipped"})
                continue
            started = time.monotonic()
            await self._emit(
                flow_run_id,
                {"flow_id": spec.id, "node": node.id, "kind": node.kind, "label": node.label, "status": "started"},
            )
            try:
                text, value = await self._run_node(node, scope, entry, flow_run_id, root_id, spec.id)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                error = f"{type(e).__name__}: {e}"
                states[node.id] = "failed"
                steps[node.id] = {"kind": node.kind, "text": "", "ok": False, "error": error}
                await self._emit(
                    flow_run_id,
                    {"flow_id": spec.id, "node": node.id, "kind": node.kind, "status": "failed", "error": error},
                )
                raise
            text = utils.truncate(str(text or ""), FLOW_STEP_OUTPUT_MAX_CHARS)
            states[node.id] = "done"
            steps[node.id] = {"kind": node.kind, "text": text, "ok": True, "value": value}
            last_text = text
            await self._emit(
                flow_run_id,
                {
                    "flow_id": spec.id,
                    "node": node.id,
                    "kind": node.kind,
                    "status": "done",
                    "ms": int((time.monotonic() - started) * 1000),
                    "text_head": text[:EXECUTION_PREVIEW_CHARS],
                },
            )
        result = FlowResult(flow_id=spec.id, run_id=flow_run_id, text=last_text, steps=steps)
        await self._emit(flow_run_id, {"flow_id": spec.id, "status": "done"})
        return result

    @staticmethod
    def _ready(node_id: str, edges: tuple[FlowEdge, ...], states: Mapping[str, str]) -> bool:
        """判断节点的全部前驱是否已了结

        :param node_id: [str] 节点 id
        :param edges: [tuple[FlowEdge, ...]] 生效的边
        :param states: [Mapping[str, str]] 已处理节点的状态
        :return: bool 所有入边起点均为 done 或 skipped 时为 True
        """
        return all(states.get(edge.source) in {"done", "skipped"} for edge in edges if edge.target == node_id)

    @staticmethod
    def _edge_passes(edge: FlowEdge, states: Mapping[str, str], scope: Mapping[str, Any]) -> bool:
        """判断一条入边是否放行节点

        :param edge: [FlowEdge] 入边
        :param states: [Mapping[str, str]] 已处理节点的状态
        :param scope: [Mapping[str, Any]] 模板作用域
        :return: bool 起点为 skipped 时为 False；无条件边为 True；否则按 when 条件判断
        """
        if states.get(edge.source) == "skipped":
            return False
        when = edge.when
        if not when:
            return True
        value = resolve_path(scope, str(when.get("path") or ""))
        op = str(when.get("op") or "truthy")
        target = when.get("value")
        if op == "truthy":
            return bool(value)
        if op == "falsy":
            return not bool(value)
        if op == "equals":
            return bool(value == target)
        if op == "not_equals":
            return bool(value != target)
        text = "" if value is None else str(value)
        needle = "" if target is None else str(target)
        if op == "contains":
            return needle in text
        if op == "not_contains":
            return needle not in text
        return True

    async def _run_node(
        self,
        node: FlowNode,
        scope: Mapping[str, Any],
        ctx: ToolContext,
        flow_run_id: str,
        root_id: str,
        flow_id: str,
    ) -> tuple[str, Any]:
        """执行一个节点

        :param node: [FlowNode] 节点定义
        :param scope: [Mapping[str, Any]] 模板作用域
        :param ctx: [ToolContext] 流程入口上下文
        :param flow_run_id: [str] 流程根运行 id
        :param root_id: [str] 运行树根 id
        :param flow_id: [str] 流程 id，用于错误信息
        :return: tuple[str, Any] 节点文本输出与标量原值
        :raises FlowError: 节点类别不支持、角色缺失或执行失败时抛出
        """
        if node.kind == "tool":
            return await self._run_tool(node, scope, ctx, flow_run_id, root_id)
        if node.kind == "human":
            return await self._run_human(node, scope)
        role: RoleSpec | None = None
        if node.role:
            role = await self.get_role(node.role)
            if role is None:
                raise FlowError(f"flow {flow_id}: role not found for node {node.id}: {node.role}")
        return await self._run_worker(node, scope, ctx, role, flow_run_id, root_id, flow_id)

    async def _run_worker(
        self,
        node: FlowNode,
        scope: Mapping[str, Any],
        ctx: ToolContext,
        role: RoleSpec | None,
        flow_run_id: str,
        root_id: str,
        flow_id: str,
    ) -> tuple[str, Any]:
        """执行 agent 或 assign 节点：以独立子运行调用模型并返回最终文本

        :param node: [FlowNode] 节点定义
        :param scope: [Mapping[str, Any]] 模板作用域
        :param ctx: [ToolContext] 流程入口上下文
        :param role: [RoleSpec | None] 指派角色；None 按节点内联配置执行
        :param flow_run_id: [str] 流程根运行 id
        :param root_id: [str] 运行树根 id
        :param flow_id: [str] 流程 id
        :return: tuple[str, Any] 节点文本输出与 None
        """
        cfg = getattr(ctx, "config", None) or getattr(self.main, "cfg", None)
        tools = node.tools if node.tools is not None else (role.tools if role is not None else None)
        if node.max_rounds:
            rounds = node.max_rounds
        elif role is not None:
            rounds = role.max_rounds
        else:
            rounds = int(getattr(cfg, "max_tool_rounds", 0) or 0) or ROLE_DEFAULT_MAX_ROUNDS
        child = self._child_ctx(ctx, flow_run_id=flow_run_id, root_id=root_id, tools=tools, rounds=rounds)
        parts: list[str] = []
        if role is not None and role.system:
            rendered = render_text(role.system, scope)
            if rendered:
                parts.append(rendered)
        if node.system:
            rendered = render_text(node.system, scope)
            if rendered:
                parts.append(rendered)
        if not parts:
            parts.append(
                f"You are executing step '{node.label or node.id}' of workflow '{flow_id}'. "
                "Do the step and return only its result."
            )
        prompt = render_text(node.prompt, scope)
        model = node.model or (role.model if role is not None else "")
        runner = AgentRunner(self.main.pool, self.main.registry, child.config)
        persona_tools = list(tools) if tools else None
        result = await runner.run(
            system="\n\n".join(parts),
            messages=[{"role": "user", "content": prompt}],
            ctx=child,
            persona_tools=persona_tools,
            model=model or None,
        )
        text = str(getattr(result, "text", "") or "").strip()
        usage = getattr(result, "usage", None)
        recorder = getattr(self.main, "record_usage", None)
        if isinstance(usage, dict) and usage and callable(recorder):
            try:
                recorded = recorder(
                    child.chat_key or f"flow:{flow_id}", usage, str(getattr(result, "model", "") or ""), origin="flow"
                )
                if inspect.isawaitable(recorded):
                    await recorded
            except Exception as e:
                if self.logger is not None:
                    self.logger.debug(f"flow node usage record failed: {e}")
        return text, None

    async def _run_tool(
        self, node: FlowNode, scope: Mapping[str, Any], ctx: ToolContext, flow_run_id: str, root_id: str
    ) -> tuple[str, Any]:
        """执行 tool 节点：调用已登记工具，参数按模板渲染

        :param node: [FlowNode] 节点定义
        :param scope: [Mapping[str, Any]] 模板作用域
        :param ctx: [ToolContext] 流程入口上下文
        :param flow_run_id: [str] 流程根运行 id
        :param root_id: [str] 运行树根 id
        :return: tuple[str, Any] 工具输出文本与标量原值
        :raises FlowError: 工具未登记或参数渲染结果不是对象时抛出
        """
        tool = self.main.registry.get(node.name)
        if tool is None:
            raise FlowError(f"tool node {node.id}: tool not found: {node.name}")
        rendered = render_value(dict(node.args or {}), scope)
        if not isinstance(rendered, dict):
            raise FlowError(f"tool node {node.id}: args must evaluate to an object")
        rounds = int(getattr(getattr(ctx, "config", None), "max_tool_rounds", 0) or 0) or ROLE_DEFAULT_MAX_ROUNDS
        child = self._child_ctx(ctx, flow_run_id=flow_run_id, root_id=root_id, tools=None, rounds=rounds)
        raw: Any = tool.handler(child, **rendered)
        if inspect.isawaitable(raw):
            raw = await raw
        output: Any = raw
        if isinstance(output, str):
            return output, output
        try:
            text = json.dumps(output, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            return str(output), str(output)
        return text, output

    async def _run_human(self, node: FlowNode, scope: Mapping[str, Any]) -> tuple[str, Any]:
        """执行 human 节点：经交互中转向人请求输入

        :param node: [FlowNode] 节点定义
        :param scope: [Mapping[str, Any]] 模板作用域
        :return: tuple[str, Any] 回答文本与原值
        :raises FlowError: 无执行运行时或未获回答时抛出
        """
        from .execution import ExecutionRuntime

        execution = getattr(self.main, "execution", None)
        current = ExecutionRuntime.current()
        if execution is None or current is None:
            raise FlowError(f"human node {node.id}: execution runtime unavailable")
        prompt = render_text(node.prompt, scope)
        timeout = float(node.timeout) if node.timeout > 0 else None
        if node.choices:
            request = InteractionRequest(
                kind=InteractionKind.CHOICE, prompt=prompt, choices=node.choices, timeout=timeout
            )
        else:
            request = InteractionRequest(kind=InteractionKind.INPUT, prompt=prompt, timeout=timeout)
        reply = await execution.interactions.ask(current.run, request)
        if reply is None:
            raise FlowError(f"human node {node.id}: no answer")
        if reply.choice is not None and 0 <= reply.choice < len(node.choices):
            choice = node.choices[reply.choice]
            return choice, choice
        return str(reply.text or ""), str(reply.text or "")
