"""流程与角色工具：列出、读取、保存、删除工作流定义并运行。"""

from __future__ import annotations

import json
from typing import Any

from ..agent.tools import Tool, ToolRegistry
from ..core.constants import FLOW_TOOL_RESULT_MAX_CHARS
from ..core.errors import FlowError
from ..shared import texts, utils


def _schema(properties: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": properties, "required": required}


def _s(**simple: Any) -> dict:
    return simple


def _runtime(ctx: Any, tool: str) -> Any:
    runtime = getattr(ctx.main, "flows", None)
    if runtime is None:
        raise FlowError(f"{tool}: flow runtime unavailable")
    return runtime


async def _audit(ctx: Any, tool: str, detail: dict[str, Any]) -> None:
    audit = getattr(ctx.main, "audit", None)
    if not callable(audit):
        return
    try:
        result = audit(tool, detail, ctx)
        if hasattr(result, "__await__"):
            await result
    except Exception:
        pass


async def flow_list(ctx) -> str:
    """列出已保存的流程与角色定义。"""
    runtime = _runtime(ctx, "flow_list")
    flows = await runtime.flows()
    roles = await runtime.roles()
    lines: list[str] = []
    if flows:
        lines.append("Flows:")
        for spec in flows:
            chain = ", ".join(f"{node.id}:{node.kind}" for node in spec.nodes)
            lines.append(f"- {spec.id} ({spec.name or spec.id}): {spec.description or '-'} [{chain}]")
    else:
        lines.append("Flows: (none)")
    if roles:
        lines.append("Roles:")
        for role in roles:
            lines.append(f"- {role.id} ({role.name or role.id}): {role.description or '-'}")
    else:
        lines.append("Roles: (none)")
    return "\n".join(lines)


async def flow_get(ctx, id: str) -> str:
    """读取一个流程定义的完整 JSON。"""
    runtime = _runtime(ctx, "flow_get")
    spec = await runtime.get_flow(str(id or "").strip())
    if spec is None:
        return texts.t("tool_error", name="flow_get", error=f"flow not found: {id}")
    return json.dumps(spec.to_dict(), ensure_ascii=False, indent=2)


async def flow_save(ctx, id: str, nodes: Any, name: str = "", description: str = "", edges: Any = None) -> str:
    """新增或覆盖一个流程定义。"""
    runtime = _runtime(ctx, "flow_save")
    if isinstance(nodes, str):
        try:
            nodes = json.loads(nodes)
        except Exception:
            return texts.t("tool_param_error", name="flow_save", error="nodes must be a list of node objects")
    if isinstance(edges, str):
        try:
            edges = json.loads(edges)
        except Exception:
            return texts.t("tool_param_error", name="flow_save", error="edges must be a list of edge objects")
    payload: dict[str, Any] = {"id": id, "name": name or "", "description": description or "", "nodes": nodes}
    if edges is not None:
        payload["edges"] = edges
    try:
        spec = await runtime.save_flow(payload)
    except FlowError as e:
        return texts.t("tool_error", name="flow_save", error=str(e))
    await _audit(ctx, "flow_save", {"id": spec.id, "nodes": len(spec.nodes)})
    return texts.t("flow_saved", id=spec.id, nodes=len(spec.nodes))


async def flow_delete(ctx, id: str) -> str:
    """删除一个流程定义。"""
    runtime = _runtime(ctx, "flow_delete")
    ok = await runtime.delete_flow(str(id or "").strip())
    await _audit(ctx, "flow_delete", {"id": str(id or ""), "ok": ok})
    return texts.t("flow_deleted" if ok else "flow_not_found", id=str(id or ""))


async def role_save(
    ctx,
    id: str,
    name: str = "",
    description: str = "",
    system: str = "",
    tools: Any = None,
    model: str = "",
    max_rounds: Any = None,
    access: str = "",
) -> str:
    """新增或覆盖一个角色定义。"""
    runtime = _runtime(ctx, "role_save")
    if isinstance(tools, str):
        try:
            tools = json.loads(tools)
        except Exception:
            return texts.t("tool_param_error", name="role_save", error="tools must be a list of tool names")
    payload: dict[str, Any] = {"id": id, "name": name or "", "description": description or "", "system": system or ""}
    if tools is not None:
        payload["tools"] = tools
    if model:
        payload["model"] = model
    if max_rounds not in (None, ""):
        payload["max_rounds"] = max_rounds
    if access:
        payload["access"] = access
    try:
        spec = await runtime.save_role(payload)
    except FlowError as e:
        return texts.t("tool_error", name="role_save", error=str(e))
    await _audit(ctx, "role_save", {"id": spec.id})
    return texts.t("role_saved", id=spec.id)


async def role_delete(ctx, id: str) -> str:
    """删除一个角色定义。"""
    runtime = _runtime(ctx, "role_delete")
    ok = await runtime.delete_role(str(id or "").strip())
    await _audit(ctx, "role_delete", {"id": str(id or ""), "ok": ok})
    return texts.t("role_deleted" if ok else "role_not_found", id=str(id or ""))


async def flow_run(ctx, id: str, input: Any = None) -> str:
    """运行一个已保存的流程并返回逐步摘要。"""
    runtime = _runtime(ctx, "flow_run")
    payload: dict[str, Any] = dict(input) if isinstance(input, dict) else {}
    try:
        result = await runtime.run(str(id or "").strip(), inputs=payload, ctx=ctx)
    except FlowError as e:
        return texts.t("tool_error", name="flow_run", error=str(e))
    except Exception as e:
        return texts.t("tool_error", name="flow_run", error=f"{type(e).__name__}: {e}")
    lines = [texts.t("flow_run_finished", id=result.flow_id, run_id=result.run_id)]
    for node_id, step in result.steps.items():
        if step.get("skipped"):
            status = "skipped"
        else:
            status = "ok" if step.get("ok") else "failed"
        single = " ".join(str(step.get("text") or step.get("error") or "").split())
        lines.append(f"- {node_id} [{status}]: {single[:300]}")
    if result.text:
        lines.append("")
        lines.append(result.text)
    return utils.truncate("\n".join(lines), FLOW_TOOL_RESULT_MAX_CHARS)


def register(registry: ToolRegistry, main) -> None:
    registry.register(
        Tool(
            name="flow_list",
            access="safe",
            description=(
                "List saved workflow flows and worker roles. Flows are declarative step graphs "
                "(agent, assign, tool, human nodes) that can be saved with flow_save and run with flow_run; "
                "roles are named workers used by assign nodes."
            ),
            parameters=_schema({}, []),
            handler=flow_list,
        )
    )
    registry.register(
        Tool(
            name="flow_get",
            description="Read the full JSON definition of a saved flow by id.",
            parameters=_schema({"id": _s(type="string", description="Flow id")}, ["id"]),
            handler=flow_get,
        )
    )
    registry.register(
        Tool(
            name="flow_save",
            description=(
                "Create or update a workflow flow (same id overwrites). nodes: [{id, kind, label?, ...}]. "
                "Kinds: agent {prompt, system?, role?, tools?, model?, max_rounds?} runs a model step; "
                "assign {role, prompt, tools?, model?, max_rounds?} delegates the step to a named role "
                "(a worker agent using that role's system prompt and tools); tool {name, args?} calls a "
                "registered tool with templated arguments; human {prompt, choices?, timeout?} asks the user "
                "and waits for the answer. Optional edges [{from, to, when?}] define order and conditional "
                "jumps; without edges nodes run in listed order. Strings support templates "
                "{{input.<name>}}, {{steps.<node_id>.text}} and {{steps.<node_id>.value}}. when conditions: "
                "{path, op, value} with op equals/not_equals/contains/not_contains/truthy/falsy."
            ),
            parameters=_schema(
                {
                    "id": _s(type="string", description="Flow id (lowercase letters, digits, _ or -)"),
                    "name": _s(type="string", description="Display name"),
                    "description": _s(type="string", description="What the flow does"),
                    "nodes": _s(type="array", items=_s(type="object"), description="Ordered list of node objects"),
                    "edges": _s(
                        type="array",
                        items=_s(type="object"),
                        description="Optional edges [{from, to, when?}]; omit for a single chain",
                    ),
                },
                ["id", "nodes"],
            ),
            handler=flow_save,
            danger=True,
        )
    )
    registry.register(
        Tool(
            name="flow_delete",
            description="Delete a saved flow definition by id.",
            parameters=_schema({"id": _s(type="string", description="Flow id")}, ["id"]),
            handler=flow_delete,
            danger=True,
        )
    )
    registry.register(
        Tool(
            name="role_save",
            description=(
                "Create or update a worker role (same id overwrites). Fields: id, name?, description?, "
                "system? (system prompt), tools? (tool-name whitelist; omit for all tools, [] for none), "
                "model?, max_rounds? (1-15), access? ('admin' or 'safe'). Roles are used by flow assign "
                "nodes and agent nodes that set role."
            ),
            parameters=_schema(
                {
                    "id": _s(type="string", description="Role id (lowercase letters, digits, _ or -)"),
                    "name": _s(type="string", description="Display name"),
                    "description": _s(type="string", description="Duty of this role"),
                    "system": _s(type="string", description="System prompt for the worker"),
                    "tools": _s(type="array", items=_s(type="string"), description="Tool whitelist"),
                    "model": _s(type="string", description="Optional model id"),
                    "max_rounds": _s(type="integer", description="Max tool rounds (1-15)"),
                    "access": _s(type="string", description="admin or safe"),
                },
                ["id"],
            ),
            handler=role_save,
            danger=True,
        )
    )
    registry.register(
        Tool(
            name="role_delete",
            description="Delete a saved worker role by id.",
            parameters=_schema({"id": _s(type="string", description="Role id")}, ["id"]),
            handler=role_delete,
            danger=True,
        )
    )
    registry.register(
        Tool(
            name="flow_run",
            description=(
                "Run a saved flow by id with JSON input. Steps execute as child runs; each step reads earlier "
                "outputs through templates. Returns the final step's text plus a per-step summary. Blocks until "
                "the flow finishes or fails."
            ),
            parameters=_schema(
                {
                    "id": _s(type="string", description="Flow id"),
                    "input": _s(type="object", description="Input variables available as {{input.<name>}}"),
                },
                ["id"],
            ),
            handler=flow_run,
        )
    )
