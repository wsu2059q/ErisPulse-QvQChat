"""配置 API：工具列表与配置。"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import re
import zipfile
from dataclasses import fields as dc_fields
from pathlib import Path

from ..host import DashboardHost
from ...shared import texts, utils
from ...runtime.config import QvQConfig
from ...shared.constants import (
    MODEL_PROBE_LEVELS,
    MODEL_PROBE_LEVEL_TIMEOUT_SECS,
    MODEL_PROBE_MAX_TOKENS,
    TRANSLATE_CACHE_MAX,
    TRANSLATE_ITEMS_MAX,
    TRANSLATE_TEXT_MAX_CHARS,
    TRANSLATE_TIMEOUT_SECS,
)
from ...engine.base import ChatRequest, TaskSpec
from ...extensions.host import POLICY_CONFIG_KEYS


class ToolsApiMixin(DashboardHost):
    async def tools_get(self, request):
        tools = []
        for tool in self.main.registry.list():
            tools.append(
                {
                    "name": tool.name,
                    "label": texts.t(f"tool.{tool.name}.name", default=tool.name),
                    "description": texts.t(f"tool.{tool.name}.desc", default=tool.description),
                    "origin": tool.origin,
                    "origin_label": texts.t(f"origin.{tool.origin}", default=tool.origin),
                    "danger": tool.danger,
                    "access": getattr(tool, "access", "admin"),
                    "parameters": getattr(tool, "parameters", None) or {},
                }
            )
        tools.sort(key=lambda t: (t["origin"], t["name"]))
        return {
            "tools": tools,
            "disabled": list(getattr(self.main.cfg, "disabled_tools", []) or []),
            "risk": texts.t("tool.risk", default="risk"),
        }

    async def tools_refresh(self, request):
        info = await self.main.eco.refresh()
        return {"ok": True, "info": info}

    async def mcp_get(self, request):
        return {"servers": await self.main.mcp.list_servers(), "clients": self.main.mcp.status()}

    async def mcp_save(self, request):
        body = await request.json()
        await self.main.audit("mcp_save", {"name": str((body or {}).get("name") or "")})
        try:
            saved = await self.main.mcp.save_server(body or {})
        except ValueError as e:
            return ({"error": str(e)}, 400)
        info = None
        error = None
        try:
            info = await self.main.mcp.connect_one(str(saved["name"]), saved)
        except Exception as e:
            error = str(e)
        return {"ok": True, "server": saved, "info": info, "error": error}

    async def mcp_delete(self, request):
        body = await request.json()
        name = str((body or {}).get("name") or "")
        try:
            await self.main.mcp.disconnect(name)
        except Exception as e:
            self.main.logger.debug(f"mcp disconnect on delete failed: {e}")
        return {"ok": await self.main.mcp.delete_server(name)}

    async def mcp_connect(self, request):
        body = await request.json()
        name = str((body or {}).get("name") or "")
        server_cfg = None
        for item in await self.main.mcp.list_servers():
            if item.get("name") == name:
                server_cfg = item
                break
        if server_cfg is None:
            return ({"error": f"server not found: {name}"}, 404)
        try:
            info = await self.main.mcp.connect_one(name, server_cfg)
            return {"ok": True, "info": info}
        except Exception as e:
            return ({"error": str(e)}, 500)

    async def mcp_disconnect(self, request):
        body = await request.json()
        ok = await self.main.mcp.disconnect(str((body or {}).get("name") or ""))
        return {"ok": ok}

    async def extensions_get(self, request):
        return {
            "info": dict(self.main.eco.info),
            "extensions": self.main.eco.extensions_status(),
        }

    async def eco_panel_get(self, request):
        """生态模块贡献的面板卡与快捷动作（概览卡区 + 快速跳转动作组）。"""
        eco = getattr(self.main, "eco", None)
        items = eco.external_panel() if eco is not None and hasattr(eco, "external_panel") else []
        return {"panels": items}

    async def onboarding_get(self, request):
        """初始化引导数据：哪些生态模块贡献了「使用建议」+ 当前注入开关状态。"""
        eco = getattr(self.main, "eco", None)
        modules = eco.external_prompt_modules() if eco is not None and hasattr(eco, "external_prompt_modules") else []
        excluded = set(getattr(self.main.cfg, "eco_prompt_exclude", None) or [])
        return {
            "modules": [{**m, "injected": m["module"] not in excluded} for m in modules],
            "excluded": sorted(excluded),
        }

    async def onboarding_set(self, request):
        """保存引导选择：{module: bool}——True 注入使用建议，False 仅保留工具。"""
        body = await request.json()
        choices = (body or {}).get("choices")
        if not isinstance(choices, dict):
            return ({"error": "choices object required"}, 400)
        current = set(getattr(self.main.cfg, "eco_prompt_exclude", None) or [])
        for module, want in choices.items():
            name = str(module)
            if bool(want):
                current.discard(name)
            else:
                current.add(name)
        self.sdk.config.setConfig("QvQChat.eco_prompt_exclude", sorted(current))
        try:
            setattr(self.main.cfg, "eco_prompt_exclude", sorted(current))
        except Exception:
            pass
        return {"ok": True, "excluded": sorted(current)}
