"""配置 API：人格管理。"""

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


class PersonasApiMixin(DashboardHost):
    async def personas_get(self, request):
        return {"personas": self.main.personas.list(), "bindings": await self.main.personas.abindings()}

    async def personas_save(self, request):
        body = await request.json()
        try:
            persona = await self.main.personas.save(body or {})
            return {"ok": True, "persona": persona}
        except ValueError as e:
            return ({"error": str(e)}, 400)

    async def personas_delete(self, request):
        body = await request.json()
        persona_id = str((body or {}).get("id") or "")
        snapshot = self.main.personas.get(persona_id) or {}
        try:
            ok = await self.main.personas.delete(persona_id)
            undo = await self._trash_put("persona", snapshot) if ok and snapshot else ""
            return {"ok": ok, "undo": undo}
        except ValueError as e:
            return ({"error": str(e)}, 400)

    async def personas_try(self, request):
        """用指定人格试聊一次：临时会话、不落库、不发送。"""
        body = await request.json() or {}
        persona = str(body.get("persona") or "").strip()
        text = str(body.get("text") or "").strip()
        if not persona or not text:
            return ({"error": "persona and text required"}, 400)
        try:
            reply = await self.main.run_prompt(
                "dashboard:private:persona-try",
                text,
                persona_id=persona,
                origin="dashboard",
                send=False,
                persist=False,
                user_id="dashboard",
            )
        except Exception as e:
            return ({"error": str(e)}, 500)
        return {"ok": True, "reply": reply}

    async def personas_bind(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        persona = (body or {}).get("persona") or None
        undo = ""
        if chat_key:
            previous = str(await self.sdk.storage.aget(f"QvQChat:binding:{chat_key}", "") or "")
            if previous and (not persona or str(persona) != previous):
                undo = await self._trash_put("binding", {"chat_key": chat_key, "persona": previous})
        await self.main.personas.bind(chat_key, persona)
        await self.main.audit("persona_bind", {"chat_key": chat_key, "persona": str(persona or "")})
        return {"ok": True, "undo": undo}
