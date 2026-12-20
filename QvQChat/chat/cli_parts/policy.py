"""聊天命令的人格与让渡处理器。"""

from __future__ import annotations

import random

from ..host import ChatHost
from ...shared import texts, utils

from ...conversation import handover


class PolicyMixin(ChatHost):
    async def _cmd_start(self, event, chat_key: str, user_id: str) -> None:
        if not self.is_admin(user_id, platform=event.get_platform() or ""):
            await event.reply(texts.t("needs_admin"))
            return
        persona = await self.personas.aresolve(chat_key)
        opening = [str(o).strip() for o in (persona.get("opening") or []) if str(o or "").strip()]
        if not opening:
            await event.reply(texts.t("opening_empty"))
            return
        text = utils.truncate(
            str(random.choice(opening)),
            max(1, int(getattr(self.cfg, "opening_max_len", 200) or 200)),
        )
        await event.reply(text)
        await self.sessions.set_flags(chat_key, {"opening_sent": True})

    async def _cmd_handover(self, event, chat_key: str, tokens: list) -> None:
        action = tokens[1].strip().lower() if len(tokens) >= 2 else ""
        if action in ("off", "结束", "結束", "stop"):
            state = await self._handover_state(chat_key)
            if state is None:
                await event.reply(texts.t("handover_not_active"))
                return
            await self._end_handover(chat_key, state)
            await event.reply(texts.t("handover_off_done"))
            return
        if not action or action in ("status", "状态", "狀態"):
            state = await self._handover_state(chat_key)
            if state is None:
                await event.reply(texts.t("handover_usage_hint"))
                return
            await event.reply(
                texts.t(
                    "handover_status_line",
                    setup=str(state.get("setup") or "-"),
                    turns=int(state.get("turns") or 0),
                    max_turns=int(state.get("max_turns") or 0),
                    model=str(state.get("model") or "-"),
                    listen=str(state.get("listen") or "inherit"),
                    idle=str(int(float(state.get("idle_minutes") or 0))),
                )
            )
            return
        if not bool(getattr(self.cfg, "handover_enabled", True)):
            await event.reply(texts.t("handover_disabled"))
            return
        setup_text = " ".join(str(t) for t in tokens[1:]).strip()
        if not setup_text:
            await event.reply(texts.t("handover_usage_hint"))
            return
        existing = await self._handover_state(chat_key)
        if existing is not None:
            await event.reply(texts.t("handover_already_active", setup=str(existing.get("setup") or "-")))
            return
        state = await handover.start(self.sdk, self.cfg, chat_key, setup=setup_text)
        self._handover_state_invalidate(chat_key)
        await event.reply(
            texts.t(
                "handover_started_user",
                model=str(state.get("model") or "-"),
                listen=str(state.get("listen") or "inherit"),
            )
        )

    async def _cmd_persona(self, event, chat_key: str, tokens: list) -> None:
        if len(tokens) >= 2:
            pid = tokens[1]
            persona = self.personas.get(pid)
            if persona.get("id") == pid:
                await self.personas.bind(chat_key, pid)
                await event.reply(texts.t("persona_set", id=pid))
            else:
                await event.reply(texts.t("persona_unknown", id=pid))
            return
        lines = []
        for persona in self.personas.list():
            mark = " *" if persona.get("builtin") else ""
            lines.append(f"{persona.get('id')}  {persona.get('name', '')}{mark}")
        await event.reply("\n".join(lines))
