"""会话 API：设置。"""

from __future__ import annotations

from pathlib import Path

from ..host import DashboardHost
from ...shared import texts, utils
from ...engine.base import ChatRequest
from ...chat.events import EVENT_INBOX_KEY
from ...conversation.service import parse_chat_key, strip_account, strip_isolation
from ...tools_builtin import agent as agent_tools
from ...conversation.policy import set_policy
from ..api_common import ApiError, api_handler, read_json, sget
from .common import SHARES_KEY, TEMPLATES, UI_DEFAULTS_KEY, _sub_decoration


class SettingsApiMixin(DashboardHost):
    async def context_get(self, request):
        """读取会话实际生效的资料共享策略。"""
        from ...conversation.policy import ContextPolicy
        key = str(self._query(request, "chat_key") or "")
        if not key:
            return ({"error": "chat_key required"}, 400)
        context = (await ContextPolicy.resolve(self.sdk, self.main.cfg, key)).to_dict()
        from ...conversation.policy import get_policy
        from ...conversation.repository import make_chat_key
        platform, kind, target = parse_chat_key(strip_isolation(strip_account(key)))
        group_key = make_chat_key(platform, "group", target) + ("@" + key.rsplit("@", 1)[1] if "@" in key else "") if kind == "group" else ""
        group_policy = await get_policy(self.sdk, group_key) if group_key else {}
        return {"context": context, "greeting_key": group_key, "greeting_stored": {name: group_policy.get(name) for name in ("group_greeting_mode", "group_greeting_prompt", "welcome_members")}}

    async def budget_get(self, request):
        """读取会话实际生效的预算策略与预设。"""
        from ...conversation.policy import BudgetPolicy
        from ...shared.constants import BUDGET_BEHAVIORS, BUDGET_PRESETS
        key = str(self._query(request, "chat_key") or "")
        if not key:
            return ({"error": "chat_key required"}, 400)
        budget = await BudgetPolicy.resolve(self.sdk, self.main.cfg, key)
        return {"budget": budget.to_dict(), "presets": BUDGET_PRESETS, "behaviors": BUDGET_BEHAVIORS}

    async def session_settings(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        ui = (body or {}).get("settings")
        if not isinstance(ui, dict):
            return ({"error": "settings object required"}, 400)
        saved = await self.main.sessions.set_ui(
            chat_key, {k: str(ui[k]) for k in ("density", "model", "effort", "trigger_mode") if ui.get(k) is not None}
        )
        members = ui.get("members")
        if isinstance(members, list):
            saved["members"] = await self.main.sessions.set_members(chat_key, members)
        if "listen_off" in ui:
            await self.main.sessions.set_flags(chat_key, {"listen_off": bool(ui["listen_off"])})
            saved["listen_off"] = bool(ui["listen_off"])
        if "manual" in ui:
            await self.main.sessions.set_flags(chat_key, {"manual": bool(ui["manual"])})
            saved["manual"] = bool(ui["manual"])
        await self.main.audit("session_settings", {"chat_key": chat_key, "keys": sorted(ui.keys())})
        return {"ok": True, "ui": saved}

    async def session_policy(self, request):
        """会话治理策略（muted/low_token/priority/session_budget）：只传要改的键，返回更新后的完整策略。"""
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        updates = {
            k: body[k]
            for k in (
                "muted",
                "low_token",
                "priority",
                "session_budget",
                "turn_input_limit",
                "full_access",
                "prompt_parts",
                "budget_profile", "budget_override", "budget_behaviors", "budget_history_turns", "budget_history_tokens", "budget_output_tokens",
                "group_greeting_mode", "group_greeting_prompt", "welcome_members",
                "context_mode", "context_sources", "context_share_accounts", "context_share_private_in_groups", "context_memory_write", "context_history_tokens",
            )
            if k in body
        }
        try:
            policy = await set_policy(self.sdk, chat_key, **updates)
        except ValueError as error:
            return ({"error": str(error)}, 400)
        if "full_access" in updates:
            await self.main.audit(
                "session_full_access", {"chat_key": chat_key, "value": bool(policy.get("full_access"))}
            )
        await self.main.audit("session_policy", {"chat_key": chat_key, **updates})
        return {"ok": True, "policy": policy}

    async def takeover_say(self, request):
        """人工接管发言：以 bot 身份把文本直发平台会话，并写入上下文。"""
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        text = str((body or {}).get("text") or "").strip()
        if not chat_key or not text:
            return ({"error": "chat_key/text required"}, 400)
        platform, detail_type, target_id = parse_chat_key(strip_account(strip_isolation(chat_key)))
        if not platform or platform == "dashboard":
            return ({"error": "not a platform session"}, 400)
        try:
            await self.main.delivery.send_segments(
                platform,
                detail_type,
                target_id,
                [(0.0, text)],
                chat_key=chat_key,
            )
        except Exception as e:
            return ({"error": f"{type(e).__name__}: {e}"}, 502)
        await self.main.sessions.append(chat_key, "assistant", text)
        await self.main.audit("takeover_say", {"chat_key": chat_key, "chars": len(text)})
        return {"ok": True}

    async def _ui_defaults(self) -> dict:
        d = await self.sdk.storage.aget(UI_DEFAULTS_KEY, {})
        if not isinstance(d, dict):
            d = {}
        d = dict(d)
        d.setdefault("trigger_mode", str(getattr(self.main.cfg, "trigger_mode", "all") or "all"))
        return d

    async def settings_defaults_get(self, request):
        return {"ui_defaults": await self._ui_defaults()}

    async def settings_defaults_set(self, request):
        body = await request.json()
        ui = (body or {}).get("settings")
        if not isinstance(ui, dict):
            return ({"error": "settings object required"}, 400)
        cur = await self._ui_defaults()
        allowed = ("density", "model", "effort")
        cur.update({k: str(ui[k]) for k in allowed if ui.get(k) is not None})
        await self.sdk.storage.aset(UI_DEFAULTS_KEY, cur)
        return {"ok": True, "ui_defaults": cur}
