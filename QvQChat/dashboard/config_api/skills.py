"""配置 API：技能管理。"""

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


class SkillsApiMixin(DashboardHost):
    async def skills_get(self, request):
        return {"skills": await self.main.skills.list_skills()}

    async def skills_save(self, request):
        body = await request.json()
        try:
            skill = await self.main.skills.save_skill(
                str((body or {}).get("name") or ""),
                str((body or {}).get("description") or ""),
                str((body or {}).get("body") or ""),
            )
            return {"ok": True, "skill": skill}
        except (ValueError, OSError) as e:
            return ({"error": str(e)}, 400)

    async def skills_delete(self, request):
        body = await request.json()
        name = str((body or {}).get("name") or "")
        snapshot = await self.main.skills.get_skill(name) or {}
        ok = await self.main.skills.delete_skill(name)
        undo = await self._trash_put("skill", snapshot) if ok and snapshot else ""
        return {"ok": ok, "undo": undo}

    async def skills_enabled(self, request):
        body = await request.json()
        name = str((body or {}).get("name") or "")
        self.main.skills.set_enabled(name, bool((body or {}).get("enabled")))
        return {"ok": True}

    async def skills_export(self, request):
        skills = await self.main.skills.list_skills()
        return {
            "skills": [
                {"name": s["name"], "description": s.get("description", ""), "body": s.get("body", "")} for s in skills
            ]
        }
