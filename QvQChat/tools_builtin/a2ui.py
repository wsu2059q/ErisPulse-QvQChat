"""A2UI 工具：让模型在 Dashboard 对话中渲染原生交互卡片。"""

from __future__ import annotations

import inspect
from typing import Any

from ..agent.tools import Tool, ToolContext, ToolRegistry
from ..core.a2ui import A2UI_MAX_SURFACES, A2UI_TOOL_NAME, normalize_surface


def _schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "Optional card title"},
            "components": {
                "type": "array",
                "description": "A2UI node list; usually one card or column at the top level",
                "items": {
                    "type": "object",
                    "description": "Flat node: a required \"type\" plus its sibling fields",
                    "properties": {
                        "type": {
                            "type": "string",
                            "enum": ["card", "row", "column", "text", "badge", "divider", "image", "progress", "table", "button", "form"],
                        }
                    },
                },
            },
        },
        "required": ["components"],
    }


async def a2ui(ctx: ToolContext, title: str = "", components: list | None = None) -> str:
    """校验并渲染一个 A2UI 界面（仅 Dashboard 网页对话可见）。"""
    if str(getattr(ctx, "origin", "") or "") != "dashboard":
        return "a2ui is only available in the Dashboard web chat; reply with plain text in this channel."
    surfaces = getattr(ctx, "ui_surfaces", None)
    if not isinstance(surfaces, list):
        surfaces = []
        try:
            ctx.ui_surfaces = surfaces  # type: ignore[attr-defined]
        except Exception:
            pass
    if len(surfaces) >= A2UI_MAX_SURFACES:
        raise ValueError(f"a2ui: too many surfaces in one turn (max {A2UI_MAX_SURFACES})")
    surface = normalize_surface(
        {"title": title or "", "components": components if isinstance(components, list) else []}
    )
    surfaces.append(surface)
    emit = getattr(ctx, "on_tool_event", None)
    if callable(emit):
        try:
            result = emit({"kind": "ui", "phase": "ui", "name": A2UI_TOOL_NAME, "surface": surface})
            if inspect.isawaitable(result):
                await result
        except Exception:
            pass
    count = len(surface.get("components") or [])
    return (
        f"Rendered an A2UI surface (title: {surface.get('title') or '-'}, top-level components: {count}). "
        "Buttons and form submits come back to you as the next user message."
    )


def register(registry: ToolRegistry, main: Any) -> None:
    registry.register(
        Tool(
            name=A2UI_TOOL_NAME,
            access="safe",
            description=(
                "Render an interactive A2UI card natively in the Dashboard chat (not Markdown). Use it when "
                "choices, forms, confirmations, progress or a compact status card help the user. "
                "components is a list of nodes. EVERY node is one flat object whose required \"type\" names the "
                "node and whose other fields sit next to it, never nested under the type name. Example: "
                "[{\"type\":\"card\",\"title\":\"Title\",\"children\":[{\"type\":\"text\",\"text\":\"Body\"},"
                "{\"type\":\"button\",\"label\":\"Go\",\"prompt\":\"go on\",\"variant\":\"primary\"}]}]. "
                "Node fields: card {title?, subtitle?, children}; row/column {children}; "
                "text {text, variant?=body|title|subtitle|caption|code, tone?=default|muted|ok|warn|error|info}; "
                "badge {text, tone?}; divider {}; image {src, alt?, height?}; progress {value 0-100, label?}; "
                "table {columns:[string], rows:[[string]], caption?}; "
                "button {label, prompt, variant?=primary|secondary|ghost|danger, disabled?}; "
                "form {fields:[input {id, label?, placeholder?, value?, required?, multiline?} | "
                "select {id, label?, options:[{label, value}], value?, required?} | "
                "checkbox {id, label?, checked?}], submit:{label, prompt, variant?}}. "
                "A button sends its prompt as the user's next message; a form submits submit.prompt with "
                "{{field_id}} placeholders filled from field values. Keep the card compact and still give a short text reply."
            ),
            parameters=_schema(),
            handler=a2ui,
        )
    )
