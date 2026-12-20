"""流程与角色的声明式定义：数据模型、校验与模板取值。"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final

from .constants import (
    FLOW_CHOICES_MAX,
    FLOW_DESCRIPTION_MAX_CHARS,
    FLOW_EDGES_MAX,
    FLOW_MODEL_MAX_CHARS,
    FLOW_NAME_MAX_CHARS,
    FLOW_NODES_MAX,
    FLOW_PROMPT_MAX_CHARS,
    FLOW_SYSTEM_MAX_CHARS,
    ROLE_DEFAULT_MAX_ROUNDS,
    ROLE_MAX_ROUNDS,
)
from .errors import FlowError

__all__ = [
    "CONDITION_OPS",
    "FLOW_ID_PATTERN",
    "FLOW_NODE_KINDS",
    "FlowEdge",
    "FlowNode",
    "FlowSpec",
    "RoleSpec",
    "render_text",
    "render_value",
    "resolve_path",
]

FLOW_ID_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
FLOW_NODE_KINDS: Final[frozenset[str]] = frozenset({"agent", "assign", "tool", "human"})
CONDITION_OPS: Final[frozenset[str]] = frozenset(
    {"equals", "not_equals", "contains", "not_contains", "truthy", "falsy"}
)
ROLE_ACCESS: Final[frozenset[str]] = frozenset({"admin", "safe"})
_TEMPLATE: Final[re.Pattern[str]] = re.compile(r"\{\{\s*([A-Za-z0-9_.-]+)\s*\}\}")
_WHOLE_TEMPLATE: Final[re.Pattern[str]] = re.compile(r"^\s*\{\{\s*([A-Za-z0-9_.-]+)\s*\}\}\s*$")


def _require_id(value: Any, what: str) -> str:
    """校验标识符合法性

    :param value: [Any] 待校验的标识
    :param what: [str] 标识所属对象的类别名，用于错误信息
    :return: str 去除首尾空白后的标识
    :raises FlowError: 标识为空或不匹配 FLOW_ID_PATTERN 时抛出
    """
    ident = str(value or "").strip()
    if not FLOW_ID_PATTERN.match(ident):
        raise FlowError(f"{what} id must match {FLOW_ID_PATTERN.pattern}: {ident!r}")
    return ident


def _text(data: Mapping[str, Any], key: str, limit: int, what: str) -> str:
    """读取有长度上限的文本字段

    :param data: [Mapping[str, Any]] 待解析的映射
    :param key: [str] 字段名
    :param limit: [int] 字符上限
    :param what: [str] 字段所属对象的描述，用于错误信息
    :return: str 去除首尾空白后的文本
    :raises FlowError: 字段不是字符串或超长时抛出
    """
    value = data.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise FlowError(f"{what} {key} must be a string")
    text = value.strip()
    if len(text) > limit:
        raise FlowError(f"{what} {key} exceeds {limit} characters")
    return text


def _tools(value: Any, what: str) -> tuple[str, ...] | None:
    """解析工具白名单字段

    :param value: [Any] 原始取值；None 表示未限定
    :param what: [str] 字段所属对象描述
    :return: tuple[str, ...] | None 工具名元组；未限定为 None
    :raises FlowError: 取值不是字符串列表时抛出
    """
    if value is None:
        return None
    if isinstance(value, (str, bytes)) or not isinstance(value, (list, tuple)):
        raise FlowError(f"{what} tools must be a list of tool names")
    return tuple(str(item).strip() for item in value if str(item).strip())


def _rounds(value: Any, what: str, default: int) -> int:
    """解析最大工具轮次

    :param value: [Any] 原始取值；None 或空串取默认值
    :param what: [str] 字段所属对象描述
    :param default: [int] 未提供时的取值
    :return: int 校验通过的轮次
    :raises FlowError: 取值不是整数或超出 1..ROLE_MAX_ROUNDS 时抛出
    """
    raw = default if value is None or value == "" else value
    try:
        rounds = int(raw)
    except (TypeError, ValueError):
        raise FlowError(f"{what} max_rounds must be an integer") from None
    if not 1 <= rounds <= ROLE_MAX_ROUNDS:
        raise FlowError(f"{what} max_rounds must be within 1..{ROLE_MAX_ROUNDS}")
    return rounds


def resolve_path(scope: Mapping[str, Any], path: str) -> Any:
    """从模板作用域按点分路径取值

    :param scope: [Mapping[str, Any]] 模板作用域，含 input、steps、vars
    :param path: [str] 点分路径，如 input.topic 或 steps.plan.text
    :return: Any 命中值；路径不存在时为 None
    """
    value: Any = scope
    for part in str(path or "").split("."):
        if not part:
            return None
        if isinstance(value, Mapping) and part in value:
            value = value[part]
        else:
            return None
    return value


def render_text(template: str, scope: Mapping[str, Any]) -> str:
    """把文本中的 {{路径}} 占位符替换为作用域取值

    :param template: [str] 含占位符的文本
    :param scope: [Mapping[str, Any]] 模板作用域
    :return: str 替换后的文本；缺失路径替换为空串，非字符串值按 JSON 序列化
    """

    def replace(match: re.Match[str]) -> str:
        value = resolve_path(scope, match.group(1))
        if value is None:
            return ""
        if isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False, default=str)

    return _TEMPLATE.sub(replace, str(template or ""))


def render_value(value: Any, scope: Mapping[str, Any]) -> Any:
    """递归渲染配置值中的模板

    :param value: [Any] 字符串、映射、列表或原样取值
    :param scope: [Mapping[str, Any]] 模板作用域
    :return: Any 渲染结果；整串仅为单个占位符时返回作用域原值，否则替换为文本
    """
    if isinstance(value, str):
        whole = _WHOLE_TEMPLATE.match(value)
        if whole:
            return resolve_path(scope, whole.group(1))
        return render_text(value, scope)
    if isinstance(value, Mapping):
        return {str(key): render_value(item, scope) for key, item in value.items()}
    if isinstance(value, list):
        return [render_value(item, scope) for item in value]
    return value


@dataclass(frozen=True)
class RoleSpec:
    """角色定义：分工身份、系统提示与能力边界

    :attribute id: [str] 角色标识
    :attribute name: [str] 展示名
    :attribute description: [str] 用途说明
    :attribute system: [str] 系统提示，可含模板占位符
    :attribute tools: [tuple[str, ...] | None] 工具白名单；None 继承调用方全部工具，空元组不带工具
    :attribute model: [str] 模型 id；空串表示默认模型
    :attribute max_rounds: [int] 单次指派的最大工具轮次
    :attribute access: [str] 访问级别：admin 或 safe
    """

    id: str
    name: str = ""
    description: str = ""
    system: str = ""
    tools: tuple[str, ...] | None = None
    model: str = ""
    max_rounds: int = ROLE_DEFAULT_MAX_ROUNDS
    access: str = "admin"

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RoleSpec:
        """从映射解析角色定义

        :param data: [Mapping[str, Any]] 角色字段：id、name、description、system、tools、model、max_rounds、access
        :return: RoleSpec 校验通过的角色定义
        :raises FlowError: 字段未知、类型不合法或取值越界时抛出
        """
        if not isinstance(data, Mapping):
            raise FlowError("role must be an object")
        unknown = set(data) - {"id", "name", "description", "system", "tools", "model", "max_rounds", "access"}
        if unknown:
            raise FlowError(f"role has unknown fields: {', '.join(sorted(unknown))}")
        access = str(data.get("access") or "admin").strip()
        if access not in ROLE_ACCESS:
            raise FlowError(f"role access must be admin or safe: {access!r}")
        return cls(
            id=_require_id(data.get("id"), "role"),
            name=_text(data, "name", FLOW_NAME_MAX_CHARS, "role"),
            description=_text(data, "description", FLOW_DESCRIPTION_MAX_CHARS, "role"),
            system=_text(data, "system", FLOW_SYSTEM_MAX_CHARS, "role"),
            tools=_tools(data.get("tools"), "role"),
            model=_text(data, "model", FLOW_MODEL_MAX_CHARS, "role"),
            max_rounds=_rounds(data.get("max_rounds"), "role", ROLE_DEFAULT_MAX_ROUNDS),
            access=access,
        )

    def to_dict(self) -> dict[str, Any]:
        """导出为字典

        :return: dict[str, Any] 可 JSON 序列化的角色定义
        """
        result: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "system": self.system,
            "model": self.model,
            "max_rounds": self.max_rounds,
            "access": self.access,
        }
        if self.tools is not None:
            result["tools"] = list(self.tools)
        return result


@dataclass(frozen=True)
class FlowNode:
    """流程节点：步骤标识、类别与按类别取用的配置

    :attribute id: [str] 节点标识，流程内唯一
    :attribute kind: [str] 节点类别：agent、assign、tool 或 human
    :attribute label: [str] 展示名
    :attribute prompt: [str] 提示模板（agent、assign、human）
    :attribute system: [str] 节点级系统提示（agent）
    :attribute role: [str] 角色标识（agent 可选参照，assign 必填）
    :attribute tools: [tuple[str, ...] | None] 工具白名单覆盖；None 不覆盖
    :attribute model: [str] 模型覆盖；空串不覆盖
    :attribute max_rounds: [int] 工具轮次覆盖；0 不覆盖
    :attribute name: [str] 工具名（tool）
    :attribute args: [Mapping[str, Any]] 工具参数模板（tool）
    :attribute choices: [tuple[str, ...]] 选项（human，空为自由输入）
    :attribute timeout: [float] 等待超时秒数（human，0 取内核默认）
    """

    id: str
    kind: str
    label: str = ""
    prompt: str = ""
    system: str = ""
    role: str = ""
    tools: tuple[str, ...] | None = None
    model: str = ""
    max_rounds: int = 0
    name: str = ""
    args: Mapping[str, Any] = field(default_factory=dict)
    choices: tuple[str, ...] = ()
    timeout: float = 0.0

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> FlowNode:
        """按节点类别解析并校验节点定义

        :param data: [Mapping[str, Any]] 节点字段
        :return: FlowNode 校验通过的节点
        :raises FlowError: 字段未知、必需字段缺失或取值不合法时抛出
        """
        if not isinstance(data, Mapping):
            raise FlowError("flow node must be an object")
        node_id = _require_id(data.get("id"), "flow node")
        kind = str(data.get("kind") or "").strip()
        if kind not in FLOW_NODE_KINDS:
            raise FlowError(f"flow node {node_id}: unknown kind {kind!r}; expected one of {sorted(FLOW_NODE_KINDS)}")
        common = {"id", "kind", "label"}
        allowed = {
            "agent": common | {"prompt", "system", "role", "tools", "model", "max_rounds"},
            "assign": common | {"prompt", "role", "tools", "model", "max_rounds"},
            "tool": common | {"name", "args"},
            "human": common | {"prompt", "choices", "timeout"},
        }[kind]
        unknown = set(data) - allowed
        if unknown:
            raise FlowError(f"flow node {node_id} ({kind}) has unknown fields: {', '.join(sorted(unknown))}")
        what = f"flow node {node_id}"
        label = _text(data, "label", FLOW_NAME_MAX_CHARS, what)
        if kind in {"agent", "assign", "human"}:
            prompt = _text(data, "prompt", FLOW_PROMPT_MAX_CHARS, what)
            if not prompt:
                raise FlowError(f"{what}: prompt is required")
        else:
            prompt = ""
        system = ""
        role = ""
        tools: tuple[str, ...] | None = None
        model = ""
        max_rounds = 0
        name = ""
        args: Mapping[str, Any] = {}
        choices: tuple[str, ...] = ()
        timeout = 0.0
        if kind == "agent":
            system = _text(data, "system", FLOW_SYSTEM_MAX_CHARS, what)
            role = _text(data, "role", FLOW_MODEL_MAX_CHARS, what)
            tools = _tools(data.get("tools"), what)
            model = _text(data, "model", FLOW_MODEL_MAX_CHARS, what)
            if data.get("max_rounds") not in (None, "", 0):
                max_rounds = _rounds(data.get("max_rounds"), what, ROLE_DEFAULT_MAX_ROUNDS)
        elif kind == "assign":
            role = _text(data, "role", FLOW_MODEL_MAX_CHARS, what)
            if not role:
                raise FlowError(f"{what}: assign requires role")
            tools = _tools(data.get("tools"), what)
            model = _text(data, "model", FLOW_MODEL_MAX_CHARS, what)
            if data.get("max_rounds") not in (None, "", 0):
                max_rounds = _rounds(data.get("max_rounds"), what, ROLE_DEFAULT_MAX_ROUNDS)
        elif kind == "tool":
            name = _text(data, "name", FLOW_MODEL_MAX_CHARS, what)
            if not name:
                raise FlowError(f"{what}: tool requires name")
            raw_args = data.get("args")
            if raw_args is not None:
                if not isinstance(raw_args, Mapping):
                    raise FlowError(f"{what}: args must be an object")
                args = dict(raw_args)
        elif kind == "human":
            raw_choices = data.get("choices")
            if raw_choices is not None:
                if isinstance(raw_choices, (str, bytes)) or not isinstance(raw_choices, (list, tuple)):
                    raise FlowError(f"{what}: choices must be a list of strings")
                choices = tuple(str(item).strip() for item in raw_choices if str(item).strip())
                if len(choices) > FLOW_CHOICES_MAX:
                    raise FlowError(f"{what}: choices exceeds {FLOW_CHOICES_MAX} items")
            raw_timeout = data.get("timeout")
            if raw_timeout not in (None, ""):
                try:
                    timeout = float(raw_timeout)
                except (TypeError, ValueError):
                    raise FlowError(f"{what}: timeout must be a number") from None
                if timeout < 0:
                    raise FlowError(f"{what}: timeout must be non-negative")
        return cls(
            id=node_id,
            kind=kind,
            label=label,
            prompt=prompt,
            system=system,
            role=role,
            tools=tools,
            model=model,
            max_rounds=max_rounds,
            name=name,
            args=args,
            choices=choices,
            timeout=timeout,
        )

    def to_dict(self) -> dict[str, Any]:
        """导出为字典

        :return: dict[str, Any] 可 JSON 序列化的节点定义，只含已设置的字段
        """
        result: dict[str, Any] = {"id": self.id, "kind": self.kind}
        if self.label:
            result["label"] = self.label
        if self.prompt:
            result["prompt"] = self.prompt
        if self.system:
            result["system"] = self.system
        if self.role:
            result["role"] = self.role
        if self.tools is not None:
            result["tools"] = list(self.tools)
        if self.model:
            result["model"] = self.model
        if self.max_rounds:
            result["max_rounds"] = self.max_rounds
        if self.name:
            result["name"] = self.name
        if self.args:
            result["args"] = dict(self.args)
        if self.choices:
            result["choices"] = list(self.choices)
        if self.timeout:
            result["timeout"] = self.timeout
        return result


@dataclass(frozen=True)
class FlowEdge:
    """流程边：节点间的先后与条件跳转

    :attribute source: [str] 起点节点 id
    :attribute target: [str] 终点节点 id
    :attribute when: [Mapping[str, Any] | None] 条件：path、op 与可选 value；None 表示无条件
    """

    source: str
    target: str
    when: Mapping[str, Any] | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> FlowEdge:
        """解析并校验边定义

        :param data: [Mapping[str, Any]] 边字段：from、to 与可选 when
        :return: FlowEdge 校验通过的边
        :raises FlowError: 字段未知、引用缺失或条件不合法时抛出
        """
        if not isinstance(data, Mapping):
            raise FlowError("flow edge must be an object")
        unknown = set(data) - {"from", "to", "when"}
        if unknown:
            raise FlowError(f"flow edge has unknown fields: {', '.join(sorted(unknown))}")
        source = str(data.get("from") or "").strip()
        target = str(data.get("to") or "").strip()
        if not source or not target:
            raise FlowError("flow edge requires from and to")
        raw_when = data.get("when")
        when: dict[str, Any] | None = None
        if raw_when is not None:
            if not isinstance(raw_when, Mapping):
                raise FlowError(f"flow edge {source}->{target}: when must be an object")
            extra = set(raw_when) - {"path", "op", "value"}
            if extra:
                raise FlowError(f"flow edge {source}->{target}: unknown when fields: {', '.join(sorted(extra))}")
            path = str(raw_when.get("path") or "").strip()
            if not path:
                raise FlowError(f"flow edge {source}->{target}: when requires path")
            op = str(raw_when.get("op") or "truthy").strip()
            if op not in CONDITION_OPS:
                raise FlowError(f"flow edge {source}->{target}: unknown condition op {op!r}")
            when = {"path": path, "op": op}
            if "value" in raw_when:
                when["value"] = raw_when["value"]
        return cls(source=source, target=target, when=when)

    def to_dict(self) -> dict[str, Any]:
        """导出为字典

        :return: dict[str, Any] 含 from、to 与可选的 when
        """
        result: dict[str, Any] = {"from": self.source, "to": self.target}
        if self.when:
            result["when"] = dict(self.when)
        return result


@dataclass(frozen=True)
class FlowSpec:
    """流程定义：有序节点与可选的条件边

    :attribute id: [str] 流程标识
    :attribute name: [str] 展示名
    :attribute description: [str] 用途说明
    :attribute nodes: [tuple[FlowNode, ...]] 节点；声明顺序即同层执行顺序
    :attribute edges: [tuple[FlowEdge, ...]] 显式边；为空时按 nodes 顺序串成单链
    """

    id: str
    name: str = ""
    description: str = ""
    nodes: tuple[FlowNode, ...] = ()
    edges: tuple[FlowEdge, ...] = ()

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> FlowSpec:
        """解析并校验流程定义

        :param data: [Mapping[str, Any]] 流程字段：id、name、description、nodes 与可选 edges
        :return: FlowSpec 校验通过的流程定义
        :raises FlowError: 字段未知、节点不合法、连线引用缺失或存在环时抛出
        """
        if not isinstance(data, Mapping):
            raise FlowError("flow must be an object")
        unknown = set(data) - {"id", "name", "description", "nodes", "edges"}
        if unknown:
            raise FlowError(f"flow has unknown fields: {', '.join(sorted(unknown))}")
        flow_id = _require_id(data.get("id"), "flow")
        raw_nodes = data.get("nodes")
        if isinstance(raw_nodes, (str, bytes)) or not isinstance(raw_nodes, (list, tuple)) or not raw_nodes:
            raise FlowError(f"flow {flow_id}: nodes must be a non-empty list")
        if len(raw_nodes) > FLOW_NODES_MAX:
            raise FlowError(f"flow {flow_id}: nodes exceeds {FLOW_NODES_MAX}")
        nodes = tuple(FlowNode.from_dict(item) for item in raw_nodes)
        ids = [node.id for node in nodes]
        duplicated = sorted({node_id for node_id in ids if ids.count(node_id) > 1})
        if duplicated:
            raise FlowError(f"flow {flow_id}: duplicate node ids: {', '.join(duplicated)}")
        raw_edges = data.get("edges")
        edges: tuple[FlowEdge, ...] = ()
        if raw_edges is not None:
            if isinstance(raw_edges, (str, bytes)) or not isinstance(raw_edges, (list, tuple)):
                raise FlowError(f"flow {flow_id}: edges must be a list")
            if len(raw_edges) > FLOW_EDGES_MAX:
                raise FlowError(f"flow {flow_id}: edges exceeds {FLOW_EDGES_MAX}")
            parsed = tuple(FlowEdge.from_dict(item) for item in raw_edges)
            known = set(ids)
            for edge in parsed:
                if edge.source not in known or edge.target not in known:
                    raise FlowError(f"flow {flow_id}: edge {edge.source}->{edge.target} references unknown node")
            edges = parsed
        spec = cls(
            id=flow_id,
            name=_text(data, "name", FLOW_NAME_MAX_CHARS, "flow"),
            description=_text(data, "description", FLOW_DESCRIPTION_MAX_CHARS, "flow"),
            nodes=nodes,
            edges=edges,
        )
        cls._ensure_acyclic(spec)
        return spec

    @staticmethod
    def _ensure_acyclic(spec: FlowSpec) -> None:
        """校验展开后的边不构成环

        :param spec: [FlowSpec] 流程定义
        :raises FlowError: 图中存在环时抛出
        """
        indegree = {node.id: 0 for node in spec.nodes}
        outgoing: dict[str, list[str]] = {node.id: [] for node in spec.nodes}
        for edge in spec.resolved_edges():
            indegree[edge.target] += 1
            outgoing[edge.source].append(edge.target)
        queue = [node_id for node_id, degree in indegree.items() if degree == 0]
        seen = 0
        while queue:
            current = queue.pop()
            seen += 1
            for target in outgoing[current]:
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)
        if seen != len(spec.nodes):
            raise FlowError(f"flow {spec.id}: edges contain a cycle")

    def resolved_edges(self) -> tuple[FlowEdge, ...]:
        """返回生效的边：显式边为空时按节点声明顺序串成单链

        :return: tuple[FlowEdge, ...] 用于执行的边集合
        """
        if self.edges:
            return self.edges
        pairs = zip(self.nodes, self.nodes[1:], strict=False)
        return tuple(FlowEdge(source=left.id, target=right.id) for left, right in pairs)

    def to_dict(self) -> dict[str, Any]:
        """导出为字典

        :return: dict[str, Any] 可 JSON 序列化的流程定义
        """
        result: dict[str, Any] = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "nodes": [node.to_dict() for node in self.nodes],
        }
        if self.edges:
            result["edges"] = [edge.to_dict() for edge in self.edges]
        return result
