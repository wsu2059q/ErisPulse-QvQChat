"""会话 API：记忆。"""

from __future__ import annotations

from pathlib import Path

from ..host import DashboardHost
from ...shared import texts, utils
from ...engine.base import ChatRequest
from ...chat.events import EVENT_INBOX_KEY
from ...conversation.service import parse_chat_key, strip_account, strip_isolation
from ...tools_builtin import agent as agent_tools
from ..api_common import ApiError, api_handler, read_json, sget
from .common import SHARES_KEY, TEMPLATES, UI_DEFAULTS_KEY, _sub_decoration


class MemoryApiMixin(DashboardHost):
    async def _session_profile(self, chat_key: str) -> tuple[str, dict]:
        try:
            contexts = await self.main.sessions.get_contexts(chat_key)
        except Exception:
            return ("", {"traits": [], "preferences": [], "facts": [], "updated": 0.0})
        sender = ""
        for message in reversed(contexts):
            if isinstance(message, dict) and message.get("role") == "user" and str(message.get("sender") or "").strip():
                sender = str(message["sender"]).strip()
                break
        if not sender:
            return ("", {"traits": [], "preferences": [], "facts": [], "updated": 0.0})
        platform = str(chat_key.split(":", 1)[0] or "")
        user_key = f"{platform}:{sender}" if platform else sender
        profile = getattr(self.main.conversations, "profile", None)
        if profile is None:
            return ("", {"traits": [], "preferences": [], "facts": [], "updated": 0.0})
        return (user_key, await profile.get(user_key))

    async def profile_edit(self, request):
        """画像纠错：整段替换 traits/preferences/facts 之一（前端逐条编辑后保存）。"""
        body = await request.json()
        user_key = str((body or {}).get("user_key") or "")
        section = str((body or {}).get("section") or "")
        items = (body or {}).get("items")
        if not user_key or section not in ("traits", "preferences", "facts") or not isinstance(items, list):
            return ({"error": "user_key/section/items required"}, 400)
        profile = getattr(self.main.conversations, "profile", None)
        if profile is None:
            return ({"error": "profile store unavailable"}, 500)
        data = await profile.get(user_key)
        cleaned = [profile._clean_item(x) for x in items]
        cleaned = [x for x in cleaned if x]
        data[section] = [{"text": x, "ts": utils.now_ts()} for x in cleaned]
        await profile._save(user_key, data, verified=True)
        await self.main.audit("profile_edit", {"user_key": user_key, "section": section, "count": len(cleaned)})
        return {"ok": True, "profile": data}

    async def memory_get(self, request):
        chat_key = self._query(request, "chat_key")
        if not chat_key:
            profile_user, profile = "", {"traits": [], "preferences": [], "facts": [], "updated": 0.0}
            sessions = await self.main.sessions.list_sessions()
            if sessions:
                profile_user, profile = await self._session_profile(str(sessions[0].get("chat_key") or ""))
            return {
                "scopes": await self.main.memory.list_scopes(),
                "entries": [],
                "profile_user": profile_user,
                "profile": profile,
            }
        profile_user, profile = await self._session_profile(chat_key)
        try:
            limit = max(1, min(int(self._query(request, "limit") or 100), 500))
        except ValueError:
            limit = 100
        try:
            offset = max(0, int(self._query(request, "offset") or 0))
        except ValueError:
            offset = 0
        entries = list(reversed(await self.main.memory.entries(chat_key)))
        return {
            "scopes": [],
            "entries": entries[offset : offset + limit],
            "total": len(entries),
            "profile_user": profile_user,
            "profile": profile,
        }

    async def profile_clear(self, request):
        body = await request.json()
        user_key = str((body or {}).get("user_key") or "").strip()
        if not user_key:
            return ({"error": "user_key required"}, 400)
        profile = getattr(self.main.conversations, "profile", None)
        if profile is None:
            return ({"error": "profile store unavailable"}, 500)
        return {"ok": True, "user_key": user_key, "removed": await profile.clear(user_key)}

    async def memory_delete(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        query = str((body or {}).get("query") or "")
        content = (body or {}).get("content")
        if content is not None:
            removed = 1 if await self.main.memory.remove(chat_key, str(content)) else 0
        elif query:
            removed = await self.main.memory.forget(chat_key, query)
        else:
            removed = await self.main.memory.clear(chat_key)
        await self.main.audit("memory_delete", {"chat_key": chat_key})
        return {"ok": True, "removed": removed}
