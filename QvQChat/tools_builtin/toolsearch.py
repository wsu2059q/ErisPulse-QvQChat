"""工具查找（tool_search）：在未加载的工具目录中检索，匹配项由 runner 在下一轮自动加载。"""

from __future__ import annotations

from typing import Any

from ..agent.toolcatalog import TOOL_SEARCH_NAME, schema_name, search_tool_summaries
from ..agent.tools import Tool, ToolContext, ToolRegistry
from ..shared import texts, utils


def _schema(properties: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": properties, "required": required}


def _effective_limit(value: Any, maximum: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = 5
    cap = max(1, min(int(maximum or 5), 20))
    return max(1, min(number, cap))


async def tool_search(ctx: ToolContext, query: str = "", limit: int = 5) -> str:
    """搜索当前未加载的工具目录，返回名称、摘要与参数；匹配工具下一轮自动可用。"""
    raw = getattr(ctx, "tool_catalog", None)
    catalog = [item for item in (raw if isinstance(raw, list) else []) if isinstance(item, dict)]
    catalog = [item for item in catalog if schema_name(item) != TOOL_SEARCH_NAME]
    cfg = getattr(ctx, "config", None)
    max_results = int(getattr(cfg, "tool_search_max_results", 5) or 5)
    effective = _effective_limit(limit, max_results)
    text = str(query or "").strip()
    if not catalog:
        return utils.to_text(
            {"query": text, "matches": [], "total": 0, "note": texts.t("tool_search_empty")}
        )
    matches = search_tool_summaries(catalog, text, effective)
    note = texts.t("tool_search_note") if matches else texts.t("tool_search_empty")
    return utils.to_text(
        {"query": text, "matches": matches, "total": len(matches), "note": note}
    )


def register(registry: ToolRegistry, main) -> None:
    registry.register(
        Tool(
            name=TOOL_SEARCH_NAME,
            access="safe",
            dedupe_success=True,
            description=(
                "Search the tool catalog for tools that are not currently loaded. Returns names, short summaries, "
                "sources and parameter names. Matched tools are automatically added to your available tools for the "
                "next round. Use this when you need a capability that is not among the currently available tools; "
                "first check the tools already loaded, then search with short keywords (Chinese or English)."
            ),
            parameters=_schema(
                {
                    "query": {
                        "type": "string",
                        "description": "Short keywords describing the capability you need (Chinese or English)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum matches to return and load (1-10, default 5)",
                    },
                },
                ["query"],
            ),
            handler=tool_search,
        )
    )
