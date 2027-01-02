"""A2UI：模型向对话界面输出的声明式交互卡片（校验与规范化）。"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any, Final
from urllib.parse import urlsplit

__all__ = [
    "A2UI_MAX_BYTES",
    "A2UI_MAX_SURFACES",
    "A2UI_TOOL_NAME",
    "normalize_surface",
]

A2UI_TOOL_NAME = "a2ui"
A2UI_MAX_SURFACES = 8
A2UI_MAX_COMPONENTS = 80
A2UI_MAX_DEPTH = 6
A2UI_MAX_BYTES = 32_000
A2UI_MAX_TEXT = 4000
A2UI_MAX_CHILDREN = 30
A2UI_MAX_TABLE_ROWS = 60
A2UI_MAX_COLUMNS = 10
A2UI_MAX_FIELDS = 12
A2UI_MAX_OPTIONS = 30
A2UI_MAX_ERRORS = 5

_FIELD_ID: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,31}$")
_PLACEHOLDER: Final[re.Pattern[str]] = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_IMAGE_DATA: Final[re.Pattern[str]] = re.compile(
    r"^data:image/(?:png|jpe?g|gif|webp|svg\+xml);base64,", re.IGNORECASE
)
_TEXT_VARIANTS: Final[frozenset[str]] = frozenset({"body", "title", "subtitle", "caption", "code"})
_TONES: Final[frozenset[str]] = frozenset({"default", "muted", "ok", "warn", "error", "info"})
_BUTTON_VARIANTS: Final[frozenset[str]] = frozenset({"primary", "secondary", "ghost", "danger"})
_NODE_TYPES: Final[frozenset[str]] = frozenset(
    {"card", "row", "column", "text", "badge", "divider", "image", "progress", "table", "button", "form"}
)


def _text(value: Any, what: str, limit: int = A2UI_MAX_TEXT, *, allow_empty: bool = False) -> str:
    """读取一个字符串字段并校验长度

    :param value: [Any] 原始值
    :param what: [str] 字段描述，用于错误信息
    :param limit: [int] 字符数上限 (默认: A2UI_MAX_TEXT)
    :param allow_empty: [bool] 是否允许空串 (默认: False)
    :return: str 去除首尾空白后的文本
    :raises ValueError: 类型不合法、为空或超长时抛出
    """
    if value is None:
        value = ""
    if not isinstance(value, (str, int, float, bool)):
        raise ValueError(f"{what} must be a string")
    text = str(value).strip()
    if not text and not allow_empty:
        raise ValueError(f"{what} is required")
    if len(text) > limit:
        raise ValueError(f"{what} exceeds {limit} characters")
    return text


def _choice(value: Any, what: str, allowed: frozenset[str], default: str) -> str:
    """读取枚举字段

    :param value: [Any] 原始值
    :param what: [str] 字段描述
    :param allowed: [frozenset[str]] 允许的取值
    :param default: [str] 缺省值
    :return: str 规范化后的枚举值
    :raises ValueError: 取值不在允许集合内时抛出
    """
    text = str(value or default).strip().lower() or default
    if text not in allowed:
        raise ValueError(f"{what} must be one of: {', '.join(sorted(allowed))}")
    return text


def _url(value: Any, what: str) -> str:
    """校验图片地址：仅允许 http(s)、站内相对路径与 base64 图片

    :param value: [Any] 原始地址
    :param what: [str] 字段描述
    :return: str 校验后的地址
    :raises ValueError: 协议不安全或为空时抛出
    """
    text = _text(value, what, 2048)
    if _IMAGE_DATA.match(text):
        return text
    if text.startswith("//"):
        raise ValueError(f"{what} must use http(s) or a site-relative path")
    scheme = urlsplit(text).scheme.lower()
    if scheme and scheme not in {"http", "https"}:
        raise ValueError(f"{what} must use http(s) or a site-relative path")
    return text


def _prompt(value: Any, what: str, fields: set[str]) -> str:
    """校验操作提示词，并检查 {{field}} 占位符都指向已声明的表单字段

    :param value: [Any] 提示词模板
    :param what: [str] 字段描述
    :param fields: [set[str]] 可用的表单字段 id 集合
    :return: str 校验后的提示词
    :raises ValueError: 为空、超长或引用未知字段时抛出
    """
    text = _text(value, what, 2000)
    for match in _PLACEHOLDER.finditer(text):
        name = match.group(1)
        if name not in fields:
            raise ValueError(f"{what} references unknown field {{{{{name}}}}}")
    return text


def _unwrap_node(raw: Mapping[str, Any]) -> Mapping[str, Any]:
    """识别类型名作键与 component 包装两种等价写法，返回带显式 type 的节点

    :param raw: [Mapping[str, Any]] 原始节点
    :return: [Mapping[str, Any]] 带显式 type 的节点
    """
    if raw.get("type"):
        return raw
    component = raw.get("component")
    if isinstance(component, Mapping):
        return _unwrap_node(component)
    typed = [key for key, value in raw.items() if key in _NODE_TYPES and isinstance(value, Mapping)]
    if len(typed) == 1:
        return {**dict(raw[typed[0]]), "type": typed[0]}
    return raw


def _join_errors(errors: list[str]) -> str:
    """合并同级节点的错误信息

    :param errors: [list[str]] 各节点的错误文本
    :return: str 最多列出 A2UI_MAX_ERRORS 条的错误文本
    """
    shown = errors[:A2UI_MAX_ERRORS]
    text = "; ".join(shown)
    if len(errors) > len(shown):
        text += f"; (+{len(errors) - len(shown)} more)"
    return text


def _children(raw: Any, depth: int, counter: list[int], where: str, field: str = "children") -> list[dict[str, Any]]:
    """规范化同级节点列表并汇总全部错误

    :param raw: [Any] 原始节点列表
    :param depth: [int] 当前嵌套深度，子节点按 depth + 1 计
    :param counter: [list[int]] 全局组件计数（单元素列表）
    :param where: [str] 父节点路径，顶层传空串
    :param field: [str] 列表字段名 (默认: children)
    :return: list[dict[str, Any]] 规范化后的节点
    :raises ValueError: 不是列表、数量超限或任一节点不合法时抛出
    """
    if raw is None:
        return []
    label = f"{where}.{field}" if where else field
    if not isinstance(raw, list):
        raise ValueError(f"{label} must be a list")
    if len(raw) > A2UI_MAX_CHILDREN:
        raise ValueError(f"{label} exceeds {A2UI_MAX_CHILDREN} items")
    nodes: list[dict[str, Any]] = []
    errors: list[str] = []
    for index, item in enumerate(raw):
        path = f"{where}.{field}[{index}]" if where else f"{field}[{index}]"
        try:
            nodes.append(_node(item, depth + 1, counter, path))
        except ValueError as e:
            errors.append(str(e))
    if errors:
        raise ValueError(_join_errors(errors))
    return nodes


def _field(raw: Any, where: str, ids: set[str]) -> dict[str, Any]:
    """规范化表单字段（input / select / checkbox）

    :param raw: [Any] 原始字段
    :param where: [str] 字段路径
    :param ids: [set[str]] 已占用的字段 id，用于查重
    :return: dict[str, Any] 规范化后的字段
    :raises ValueError: 字段不合法时抛出
    """
    if not isinstance(raw, Mapping):
        raise ValueError(f"{where} must be an object")
    kind = str(raw.get("type") or "").strip().lower()
    ident = str(raw.get("id") or "").strip()
    if not _FIELD_ID.match(ident):
        raise ValueError(f"{where}.id must match {_FIELD_ID.pattern}")
    if ident in ids:
        raise ValueError(f"{where}.id duplicates field: {ident}")
    ids.add(ident)
    label = _text(raw.get("label"), f"{where}.label", 120, allow_empty=True)
    if kind == "input":
        out: dict[str, Any] = {"type": "input", "id": ident}
        if label:
            out["label"] = label
        placeholder = _text(raw.get("placeholder"), f"{where}.placeholder", 120, allow_empty=True)
        if placeholder:
            out["placeholder"] = placeholder
        value = _text(raw.get("value"), f"{where}.value", 500, allow_empty=True)
        if value:
            out["value"] = value
        if bool(raw.get("multiline")):
            out["multiline"] = True
        if bool(raw.get("required")):
            out["required"] = True
        return out
    if kind == "select":
        options_raw = raw.get("options")
        if not isinstance(options_raw, list) or not options_raw:
            raise ValueError(f"{where}.options must be a non-empty list")
        if len(options_raw) > A2UI_MAX_OPTIONS:
            raise ValueError(f"{where}.options exceeds {A2UI_MAX_OPTIONS} items")
        options: list[dict[str, str]] = []
        for index, item in enumerate(options_raw):
            opt_where = f"{where}.options[{index}]"
            if isinstance(item, Mapping):
                opt_label = _text(item.get("label"), f"{opt_where}.label", 120)
                opt_value = _text(item.get("value", opt_label), f"{opt_where}.value", 200)
            else:
                opt_value = _text(item, opt_where, 200)
                opt_label = opt_value
            options.append({"label": opt_label, "value": opt_value})
        out = {"type": "select", "id": ident, "options": options}
        if label:
            out["label"] = label
        value = _text(raw.get("value"), f"{where}.value", 200, allow_empty=True)
        if value:
            out["value"] = value
        if bool(raw.get("required")):
            out["required"] = True
        return out
    if kind == "checkbox":
        out = {"type": "checkbox", "id": ident}
        if label:
            out["label"] = label
        if bool(raw.get("checked")):
            out["checked"] = True
        return out
    raise ValueError(f"{where}.type must be one of: input, select, checkbox")


def _node(raw: Any, depth: int, counter: list[int], where: str) -> dict[str, Any]:
    """规范化一个组件节点

    :param raw: [Any] 原始节点
    :param depth: [int] 当前嵌套深度
    :param counter: [list[int]] 全局组件计数（单元素列表）
    :param where: [str] 节点路径
    :return: dict[str, Any] 规范化后的节点
    :raises ValueError: 节点类型未知或字段不合法时抛出
    """
    if not isinstance(raw, Mapping):
        raise ValueError(f"{where} must be an object")
    raw = _unwrap_node(raw)
    if depth >= A2UI_MAX_DEPTH:
        raise ValueError(f"A2UI nesting exceeds {A2UI_MAX_DEPTH} levels")
    counter[0] += 1
    if counter[0] > A2UI_MAX_COMPONENTS:
        raise ValueError(f"surface exceeds {A2UI_MAX_COMPONENTS} components")
    kind = str(raw.get("type") or "").strip().lower()
    if kind not in _NODE_TYPES:
        if kind:
            raise ValueError(f"{where}.type must be one of: {', '.join(sorted(_NODE_TYPES))}")
        raise ValueError(
            f'{where} has no "type": write a flat node such as {{"type":"text","text":"hello"}} '
            f'(types: {", ".join(sorted(_NODE_TYPES))})'
        )
    path = f"{where}[{kind}]"
    payload = raw.get(kind)
    if isinstance(payload, Mapping):
        raw = {**dict(payload), **{key: value for key, value in raw.items() if key != kind}}
    if kind == "card":
        node: dict[str, Any] = {"type": "card"}
        title = _text(raw.get("title"), f"{path}.title", 120, allow_empty=True)
        subtitle = _text(raw.get("subtitle"), f"{path}.subtitle", 200, allow_empty=True)
        if title:
            node["title"] = title
        if subtitle:
            node["subtitle"] = subtitle
        children = _children(raw.get("children"), depth, counter, path)
        if children:
            node["children"] = children
        return node
    if kind in {"row", "column"}:
        children = _children(raw.get("children"), depth, counter, path)
        if not children:
            raise ValueError(f"{path} requires at least one child")
        return {"type": kind, "children": children}
    if kind == "text":
        return {
            "type": "text",
            "text": _text(raw.get("text"), f"{path}.text", A2UI_MAX_TEXT),
            "variant": _choice(raw.get("variant"), f"{path}.variant", _TEXT_VARIANTS, "body"),
            "tone": _choice(raw.get("tone"), f"{path}.tone", _TONES, "default"),
        }
    if kind == "badge":
        return {
            "type": "badge",
            "text": _text(raw.get("text"), f"{path}.text", 160),
            "tone": _choice(raw.get("tone"), f"{path}.tone", _TONES, "default"),
        }
    if kind == "divider":
        return {"type": "divider"}
    if kind == "image":
        node = {"type": "image", "src": _url(raw.get("src"), f"{path}.src")}
        alt = _text(raw.get("alt"), f"{path}.alt", 200, allow_empty=True)
        if alt:
            node["alt"] = alt
        height = raw.get("height")
        if isinstance(height, (int, float)) and not isinstance(height, bool):
            node["height"] = max(24, min(600, int(height)))
        return node
    if kind == "progress":
        value = raw.get("value")
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValueError(f"{path}.value must be a number between 0 and 100")
        node = {"type": "progress", "value": max(0.0, min(100.0, float(value)))}
        text = _text(raw.get("label"), f"{path}.label", 200, allow_empty=True)
        if text:
            node["label"] = text
        return node
    if kind == "table":
        columns_raw = raw.get("columns")
        if not isinstance(columns_raw, list) or not columns_raw:
            raise ValueError(f"{path}.columns must be a non-empty list")
        if len(columns_raw) > A2UI_MAX_COLUMNS:
            raise ValueError(f"{path}.columns exceeds {A2UI_MAX_COLUMNS} items")
        columns = [_text(item, f"{path}.columns[{index}]", 80) for index, item in enumerate(columns_raw)]
        rows_raw = raw.get("rows")
        if rows_raw is None:
            rows_raw = []
        if not isinstance(rows_raw, list):
            raise ValueError(f"{path}.rows must be a list")
        if len(rows_raw) > A2UI_MAX_TABLE_ROWS:
            raise ValueError(f"{path}.rows exceeds {A2UI_MAX_TABLE_ROWS} items")
        rows: list[list[str]] = []
        for rindex, row in enumerate(rows_raw):
            if not isinstance(row, list):
                raise ValueError(f"{path}.rows[{rindex}] must be a list")
            if len(row) != len(columns):
                raise ValueError(f"{path}.rows[{rindex}] must have {len(columns)} cells")
            rows.append([_text(cell, f"{path}.rows[{rindex}]", 500, allow_empty=True) for cell in row])
        node = {"type": "table", "columns": columns, "rows": rows}
        caption = _text(raw.get("caption"), f"{path}.caption", 200, allow_empty=True)
        if caption:
            node["caption"] = caption
        return node
    if kind == "button":
        return {
            "type": "button",
            "label": _text(raw.get("label"), f"{path}.label", 120),
            "prompt": _prompt(raw.get("prompt"), f"{path}.prompt", set()),
            "variant": _choice(raw.get("variant"), f"{path}.variant", _BUTTON_VARIANTS, "secondary"),
            "disabled": bool(raw.get("disabled")),
        }
    # form
    fields_raw = raw.get("fields")
    if not isinstance(fields_raw, list) or not fields_raw:
        raise ValueError(f"{path}.fields must be a non-empty list")
    if len(fields_raw) > A2UI_MAX_FIELDS:
        raise ValueError(f"{path}.fields exceeds {A2UI_MAX_FIELDS} items")
    ids: set[str] = set()
    fields = [_field(item, f"{path}.fields[{index}]", ids) for index, item in enumerate(fields_raw)]
    submit_raw = raw.get("submit")
    if not isinstance(submit_raw, Mapping):
        raise ValueError(f"{path}.submit must be an object with label and prompt")
    submit = {
        "label": _text(submit_raw.get("label") or "Submit", f"{path}.submit.label", 120),
        "prompt": _prompt(submit_raw.get("prompt"), f"{path}.submit.prompt", ids),
        "variant": _choice(
            submit_raw.get("variant"), f"{path}.submit.variant", _BUTTON_VARIANTS, "primary"
        ),
    }
    return {"type": "form", "fields": fields, "submit": submit}


def normalize_surface(raw: Any) -> dict[str, Any]:
    """校验并规范化一个 A2UI surface

    :param raw: [Any] 原始 surface，形如 {title?, components: [节点...]}
    :return: dict[str, Any] 仅含白名单字段的规范化 surface
    :raises ValueError: 结构不合法、字段越界或总大小超限时抛出
    """
    if not isinstance(raw, Mapping):
        raise ValueError("surface must be an object")
    title = _text(raw.get("title"), "title", 120, allow_empty=True)
    components_raw = raw.get("components")
    if not isinstance(components_raw, list) or not components_raw:
        raise ValueError("components must be a non-empty list")
    if len(components_raw) > A2UI_MAX_CHILDREN:
        raise ValueError(f"components exceeds {A2UI_MAX_CHILDREN} items")
    nodes = _children(components_raw, -1, [0], "", "components")
    surface: dict[str, Any] = {"components": nodes}
    if title:
        surface = {"title": title, **surface}
    size = len(json.dumps(surface, ensure_ascii=False))
    if size > A2UI_MAX_BYTES:
        raise ValueError(f"surface exceeds {A2UI_MAX_BYTES} bytes")
    return surface
