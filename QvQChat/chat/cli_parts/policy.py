"""聊天命令的人格与让渡处理器。"""

from __future__ import annotations

import random

from ..host import ChatHost
from ...shared import texts, utils
from ..card_ui import CardRow, CardViews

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
                await self._send_card(
                    event, CardViews.result(texts.t("menu_handover_off"), texts.t("handover_not_active"), tone="info")
                )
                return
            await self._end_handover(chat_key, state)
            await self._send_card(event, CardViews.result(texts.t("menu_handover_off"), texts.t("handover_off_done")))
            return
        if not action or action in ("status", "状态", "狀態"):
            state = await self._handover_state(chat_key)
            if state is None:
                await self._send_card(
                    event,
                    CardViews.result(texts.t("card_handover_title"), texts.t("handover_usage_hint"), tone="info"),
                )
                return
            rows = (
                CardRow(texts.t("card_handover_setup"), str(state.get("setup") or "-")),
                CardRow(
                    texts.t("card_handover_turns"),
                    f"{int(state.get('turns') or 0)} / {int(state.get('max_turns') or 0)}",
                    mono=True,
                ),
                CardRow(texts.t("card_handover_model"), str(state.get("model") or "-"), mono=True),
                CardRow(texts.t("card_handover_listen"), str(state.get("listen") or "inherit"), mono=True),
                CardRow(texts.t("card_handover_idle"), str(int(float(state.get("idle_minutes") or 0))), mono=True),
            )
            await self._send_card(
                event,
                CardViews.detail(
                    eyebrow="QvQChat",
                    title=texts.t("card_handover_title"),
                    subtitle=chat_key,
                    rows=rows,
                    badge=texts.t("card_handover_active"),
                    badge_tone="accent",
                ),
            )
            return
        if not bool(getattr(self.cfg, "handover_enabled", True)):
            await self._send_card(
                event, CardViews.result(texts.t("menu_handover_start"), texts.t("handover_disabled"), tone="warn")
            )
            return
        setup_text = " ".join(str(t) for t in tokens[1:]).strip()
        if not setup_text:
            await self._send_card(
                event, CardViews.result(texts.t("menu_handover_start"), texts.t("handover_usage_hint"), tone="warn")
            )
            return
        existing = await self._handover_state(chat_key)
        if existing is not None:
            await self._send_card(
                event,
                CardViews.result(
                    texts.t("menu_handover_start"),
                    texts.t("handover_already_active", setup=str(existing.get("setup") or "-")),
                    tone="warn",
                ),
            )
            return
        state = await handover.start(self.sdk, self.cfg, chat_key, setup=setup_text)
        self._handover_state_invalidate(chat_key)
        await self._send_card(
            event,
            CardViews.result(
                texts.t("menu_handover_start"),
                texts.t(
                    "handover_started_user",
                    model=str(state.get("model") or "-"),
                    listen=str(state.get("listen") or "inherit"),
                ),
            ),
        )
