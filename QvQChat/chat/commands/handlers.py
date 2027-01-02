"""命令树叶子的业务实现。"""

from __future__ import annotations

import time

from ..host import ChatHost
from ...conversation.policy import get_policy, set_policy
from ...engine.base import ChatRequest
from ...shared import texts, utils
from ...tools_builtin import erispulse
from ...tools_builtin.agent import cancel_subjob, list_subjobs
from ..card_ui import CardItem, CardMetric, CardRow, CardSection, CardViews

__all__ = ["CommandHandlersMixin"]


class CommandHandlersMixin(ChatHost):
    """命令处理器；权限已由路由器检查。"""

    async def _command_result(self, event, title: str, message: str, tone: str = "ok") -> None:
        await self._send_card(event, CardViews.result(title, message, tone))

    async def _h_help(self, event, args: list[str]) -> None:
        await self._command_home(event)

    async def _h_session_status(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        trigger = await self._trigger_mode_of(chat_key)
        override = await self.sessions.trigger_mode_of(chat_key)
        policy = await get_policy(self.sdk, chat_key)
        persona = await self.personas.aresolve(chat_key)
        tasks = [t for t in await self.scheduler.list() if str(t.get("chat_key") or "") == chat_key]
        budget = int(policy.get("session_budget") or 0)
        priority = str(policy.get("priority") or "normal")
        low_token = bool(policy.get("low_token"))
        rows = (
            CardRow(texts.t("menu_trigger"), trigger, badge=override, badge_tone="accent" if override else "neutral"),
            CardRow(texts.t("menu_persona"), str(persona.get("name") or persona.get("id") or "-")),
            CardRow(
                texts.t("card_session_priority"),
                "",
                badge=self._priority_label(priority),
                badge_tone=self._priority_tone(priority),
            ),
            CardRow(
                texts.t("card_session_lowtoken"),
                "",
                badge=texts.t("card_on" if low_token else "card_off"),
                badge_tone="ok" if low_token else "neutral",
            ),
        )
        metrics = (
            CardMetric(texts.t("menu_tasks"), str(len(tasks))),
            CardMetric(
                texts.t("card_session_budget"),
                f"{budget:,}" if budget else "—",
                hint="" if budget else texts.t("quota_no_limit"),
            ),
        )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_session_status"),
                subtitle=chat_key,
                metrics=metrics,
                rows=rows,
                badge=self._command_role(event),
                badge_tone="accent",
            ),
        )

    async def _h_session_reset(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        await self.sessions.reset(chat_key)
        reply = texts.t("reset_done")
        if getattr(self.cfg, "opening_on_reset", False) and await self.sessions.get_flag(chat_key, "opening_sent"):
            await self.sessions.set_flags(chat_key, {"opening_sent": False})
            reply += "\n" + texts.t("opening_sent")
        await self._command_result(event, texts.t("menu_reset"), reply)

    async def _h_session_compact(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        report = await self.sessions.compact_now(chat_key)
        await self._command_result(
            event,
            texts.t("menu_compact"),
            texts.t("compact_done", actions=", ".join(report.get("actions") or ["noop"])),
        )

    async def _h_session_rewind(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        try:
            count = max(1, int(args[0])) if args else 1
        except ValueError:
            count = 1
        user_id = str(event.get_user_id() or "")
        if count > 6 and not self.is_admin(user_id, platform=event.get_platform() or ""):
            await event.reply(texts.t("needs_admin"))
            return
        count = min(count, 50)
        contexts = await self.sessions.get_contexts(chat_key)
        index = max(0, len(contexts) - count)
        if index >= len(contexts):
            await self._command_result(event, texts.t("menu_rewind"), texts.t("rewind_empty"), tone="info")
            return
        ok, removed_text = await self.sessions.rewind_to(chat_key, index)
        await self._command_result(
            event,
            texts.t("menu_rewind"),
            texts.t("rewind_done", count=count, preview=utils.truncate(removed_text, 120) if ok else ""),
        )

    async def _h_session_takeover(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        try:
            minutes = max(1, int(args[0])) if args else 10
        except ValueError:
            minutes = 10
        result = await erispulse.takeover_session(self._chat_ctx(event, chat_key), duration_minutes=minutes)
        await self._command_result(event, texts.t("menu_takeover"), result)

    async def _h_session_release(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        result = await erispulse.release_takeover(self._chat_ctx(event, chat_key))
        await self._command_result(event, texts.t("menu_release"), result)

    async def _h_session_mute(self, event, args: list[str]) -> None:
        await set_policy(self.sdk, self._chat_key_of(event), muted=True)
        await self._command_result(event, texts.t("cmd_desc_mute"), texts.t("policy_muted_on"))

    async def _h_session_unmute(self, event, args: list[str]) -> None:
        await set_policy(self.sdk, self._chat_key_of(event), muted=False)
        await self._command_result(event, texts.t("cmd_desc_unmute"), texts.t("policy_muted_off"))

    async def _h_persona(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        persona = await self.personas.aresolve(chat_key)
        roster = self.personas.list()
        rows = (
            CardRow("ID", str(persona.get("id") or "-"), mono=True),
            CardRow(texts.t("card_persona_name"), str(persona.get("name") or "-")),
            CardRow(texts.t("card_persona_nickname"), str(persona.get("nickname") or "-")),
            CardRow(texts.t("card_persona_owner"), str(persona.get("owner_title") or "-")),
            CardRow(texts.t("card_persona_catchphrases"), "、".join(persona.get("catchphrases") or []) or "-"),
        )
        metrics = (
            CardMetric(
                texts.t("card_persona_temperature"),
                str(persona.get("temperature") if persona.get("temperature") is not None else "auto"),
            ),
            CardMetric(texts.t("card_persona_roster"), str(len(roster))),
        )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow=texts.t("menu_persona"),
                title=str(persona.get("name") or persona.get("id") or "Persona"),
                subtitle=chat_key,
                metrics=metrics,
                rows=rows,
                badge=self._command_role(event),
                badge_tone="accent",
            ),
        )

    async def _h_persona_set(self, event, args: list[str]) -> None:
        if not args:
            await self._command_result(event, texts.t("menu_persona_set"), "/qvq persona set <id>", tone="warn")
            return
        pid = args[0]
        persona = self.personas.get(pid)
        if persona.get("id") != pid:
            await self._command_result(event, texts.t("menu_persona_set"), texts.t("persona_unknown", id=pid), tone="warn")
            return
        await self.personas.bind(self._chat_key_of(event), pid)
        await self._command_result(event, texts.t("menu_persona"), texts.t("persona_set", id=pid))

    async def _h_persona_start(self, event, args: list[str]) -> None:
        await self._cmd_start(event, self._chat_key_of(event), str(event.get_user_id() or ""))

    async def _h_memory(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        user_id = str(event.get_user_id() or "")
        entries = await self.memory.entries(chat_key)
        facts = await self.sessions.facts_of(chat_key)
        profile_user = self._profile_user_of(event, chat_key, user_id)
        metrics = (
            CardMetric(texts.t("card_memory_entries"), str(len(entries))),
            CardMetric(texts.t("card_memory_facts"), str(len(facts))),
        )
        items = tuple(
            CardItem(title=str(entry.get("content") or "")[:100])
            for entry in entries[:5]
            if entry.get("content")
        )
        blocks: list[CardSection] = [CardSection(metrics=metrics)]
        if items:
            blocks.append(CardSection(title=texts.t("card_memory_recent"), items=items))
        if profile_user:
            from ...conversation.policy import ContextPolicy
            policy = await ContextPolicy.resolve(self.sdk, self.cfg, chat_key)
            profile_text = (
                await self.sessions.profile.describe(profile_user)
                if policy.profile_allowed(chat_key)
                else texts.t("profile_group_restricted")
            )
            blocks.append(CardSection(title=texts.t("memories_profile_title", user=profile_user).rstrip("：:"), lines=(profile_text,)))
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_memories"),
                subtitle=chat_key,
                sections=tuple(blocks),
            ),
        )

    async def _h_memory_clear_usage(self, event, args: list[str]) -> None:
        await self._command_result(event, texts.t("menu_memories_clear"), texts.t("memories_clear_usage"), tone="warn")

    async def _h_memory_clear_profile(self, event, args: list[str]) -> None:
        await self._clear_memory(event, self._chat_key_of(event), str(event.get_user_id() or ""), "profile", args)

    async def _h_memory_clear_facts(self, event, args: list[str]) -> None:
        await self._clear_memory(event, self._chat_key_of(event), str(event.get_user_id() or ""), "facts", args)

    async def _h_memory_clear_chat(self, event, args: list[str]) -> None:
        await self._clear_memory(event, self._chat_key_of(event), str(event.get_user_id() or ""), "memory", args)

    async def _clear_memory(self, event, chat_key: str, user_id: str, kind: str, args: list[str]) -> None:
        if not args or args[-1].lower() not in ("confirm", "yes", "y", "确认", "確認", "确定", "確定"):
            await self._command_result(
                event, texts.t("menu_memories_clear"), texts.t("memories_clear_need_confirm"), tone="warn"
            )
            return
        if kind == "profile":
            profile_user = self._profile_user_of(event, chat_key, user_id)
            if not profile_user:
                await self._command_result(event, texts.t("menu_memories_clear"), texts.t("profile_empty"), tone="warn")
                return
            removed = await self.sessions.profile.clear(profile_user)
        elif kind == "facts":
            state = await self.sessions._state(chat_key)
            removed = len(state.get("facts") or [])
            state["facts"] = []
            await self.sessions._save_no_touch(chat_key, state)
        else:
            removed = await self.memory.clear(chat_key)
        await self._command_result(
            event, texts.t("menu_memories_clear"), texts.t("memories_cleared", target=kind, count=removed)
        )

    async def _h_todo(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        todos = await self.sessions.todos.items(chat_key)
        items = tuple(self._todo_item(item) for item in todos[:15])
        lines = () if items else (texts.t("todo_empty"),)
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_todo"),
                subtitle=texts.t("todo_list_header", count=len(todos)).rstrip("：:"),
                items=items,
                lines=lines,
            ),
        )

    async def _h_todo_done(self, event, args: list[str]) -> None:
        if not args:
            await self._command_result(event, texts.t("menu_todo_done"), "/qvq todo done <id>", tone="warn")
            return
        todo = await self.sessions.todos.update(self._chat_key_of(event), str(args[0]), status="completed")
        if todo is None:
            await self._command_result(
                event, texts.t("menu_todo_done"), texts.t("task_not_found", id=str(args[0])), tone="warn"
            )
            return
        await self._h_todo(event, [])

    async def _h_todo_clear(self, event, args: list[str]) -> None:
        confirm = args[-1].lower() if args else ""
        if confirm not in ("confirm", "确认", "確認"):
            await self._command_result(
                event, texts.t("menu_todo_clear"), texts.t("memories_clear_need_confirm"), tone="warn"
            )
            return
        chat_key = self._chat_key_of(event)
        todos = await self.sessions.todos.items(chat_key)
        await self.sessions.todos.replace(chat_key, [])
        await self._command_result(
            event, texts.t("menu_todo_clear"), texts.t("memories_cleared", target="todo", count=len(todos))
        )

    async def _h_usage(self, event, args: list[str]) -> None:
        usage = await self._usage_today()
        counts = self.registry.count_by_origin()
        user_id = str(event.get_user_id() or "")
        info = self.diagnose_admin(user_id, "chat", event.get_platform() or "")
        uptime = max(1, int(time.time() - float(getattr(self, "started_at", time.time()))))
        tokens = int(usage.get("tokens", 0) or 0)
        limit = int(usage.get("limit", 0) or 0)
        pct = min(100.0, tokens * 100.0 / limit) if limit else None
        metrics = (
            CardMetric(texts.t("card_usage_tokens"), f"{tokens:,}", hint=f"/ {limit:,}" if limit else "", progress=pct),
            CardMetric(texts.t("card_usage_calls"), f"{int(usage.get('calls', 0) or 0):,}"),
            CardMetric(texts.t("card_usage_tools"), str(sum(counts.values())), hint=f"eco {counts.get('eco', 0)}"),
        )
        rows = (
            CardRow(
                texts.t("card_usage_uptime"),
                f"{uptime // 3600}h{(uptime % 3600) // 60:02d}m"
                if uptime >= 3600
                else f"{uptime // 60}m{uptime % 60:02d}s",
            ),
            CardRow(
                texts.t("card_usage_identity"),
                texts.t("status_admin") if info["is_admin"] else texts.t("status_member"),
            ),
        )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_usage"),
                subtitle=time.strftime("%Y-%m-%d"),
                rows=rows,
                metrics=metrics,
            ),
        )

    async def _h_task(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        show_all = bool(args and args[0].lower() in ("all", "全部"))
        tasks = await self.scheduler.list()
        if not show_all:
            tasks = [t for t in tasks if str(t.get("chat_key") or "") == chat_key]
        items = tuple(self._task_item(task) for task in tasks[:10])
        lines = () if items else (texts.t("task_list_empty"),)
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_tasks"),
                subtitle=chat_key if not show_all else "all",
                items=items,
                lines=lines,
            ),
        )

    async def _h_task_run(self, event, args: list[str]) -> None:
        if not args:
            await self._command_result(event, texts.t("menu_task_run"), "/qvq task run <id>", tone="warn")
            return
        name = await self.scheduler.run_now(str(args[0]))
        if not name:
            await self._command_result(event, texts.t("menu_task_run"), texts.t("task_not_found", id=str(args[0])), tone="warn")
            return
        await self._command_result(event, texts.t("menu_tasks"), texts.t("task_triggered", name=name, id=str(args[0])))

    async def _h_trigger(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        effective = await self._trigger_mode_of(chat_key)
        override = await self.sessions.trigger_mode_of(chat_key)
        rows = (
            CardRow(texts.t("card_trigger_global_label"), str(getattr(self.cfg, "trigger_mode", "all") or "all"), mono=True),
            CardRow(
                texts.t("card_trigger_override_label"),
                override or "-",
                mono=True,
                badge=texts.t("card_override_on") if override else "",
                badge_tone="accent" if override else "neutral",
            ),
        )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow=texts.t("menu_trigger"),
                title=texts.t("card_trigger_current"),
                metrics=(CardMetric(texts.t("card_trigger_effective"), effective, tone="accent"),),
                rows=rows,
                note=texts.t("card_trigger_options"),
            ),
        )

    async def _h_policy(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        policy = await get_policy(self.sdk, chat_key)
        budget = int(policy.get("session_budget") or 0)
        priority = str(policy.get("priority") or "normal")
        low_token = bool(policy.get("low_token"))
        rows = (
            CardRow(
                texts.t("card_session_priority"),
                "",
                badge=self._priority_label(priority),
                badge_tone=self._priority_tone(priority),
            ),
            CardRow(
                texts.t("card_session_lowtoken"),
                "",
                badge=texts.t("card_on" if low_token else "card_off"),
                badge_tone="ok" if low_token else "neutral",
            ),
            CardRow(
                texts.t("card_session_budget"),
                f"{budget:,}" if budget else texts.t("quota_no_limit"),
                mono=bool(budget),
            ),
        )
        await self._send_card(
            event,
            CardViews.detail(eyebrow="QvQChat", title=texts.t("card_policy_title"), subtitle=chat_key, rows=rows),
        )

    async def _h_policy_priority(self, event, args: list[str]) -> None:
        if not args or args[0].lower() not in ("high", "normal", "low"):
            await self._command_result(event, texts.t("card_policy_title"), texts.t("cmd_policy_usage"), tone="warn")
            return
        await set_policy(self.sdk, self._chat_key_of(event), priority=args[0].lower())
        await self._h_policy(event, [])

    async def _h_policy_lowtoken(self, event, args: list[str]) -> None:
        if not args or args[0].lower() not in ("on", "off"):
            await self._command_result(event, texts.t("card_policy_title"), texts.t("cmd_policy_usage"), tone="warn")
            return
        await set_policy(self.sdk, self._chat_key_of(event), low_token=args[0].lower() == "on")
        await self._h_policy(event, [])

    async def _h_policy_budget(self, event, args: list[str]) -> None:
        try:
            value = max(0, int(args[0])) if args else -1
        except (TypeError, ValueError):
            value = -1
        if value < 0:
            await self._command_result(event, texts.t("card_policy_title"), texts.t("cmd_policy_usage"), tone="warn")
            return
        await set_policy(self.sdk, self._chat_key_of(event), session_budget=value)
        await self._h_policy(event, [])

    async def _h_trigger_set(self, event, args: list[str]) -> None:
        valid = ("all", "at_only", "lurk", "off")
        if not args or args[0].lower() not in valid:
            await self._command_result(event, texts.t("menu_trigger_set"), texts.t("cmd_trigger_usage"), tone="warn")
            return
        await self.sessions.set_trigger(self._chat_key_of(event), args[0].lower())
        await self._h_trigger(event, [])

    async def _h_listen(self, event, args: list[str]) -> None:
        if not args or args[0].lower() not in ("on", "off", "开", "关"):
            await self._command_result(event, texts.t("menu_listen"), texts.t("cmd_listen_usage"), tone="warn")
            return
        listening = args[0].lower() in ("on", "开")
        await self.sessions.set_flags(self._chat_key_of(event), {"listen_off": not listening})
        await self._command_result(
            event,
            texts.t("menu_listen"),
            texts.t("listen_set", state=texts.t("listen_on_state" if listening else "listen_off_state"), effect=""),
        )

    async def _h_handover_start(self, event, args: list[str]) -> None:
        if not args:
            await self._command_result(event, texts.t("menu_handover_start"), texts.t("handover_usage_hint"), tone="warn")
            return
        await self._cmd_handover(event, self._chat_key_of(event), ["handover", *args])

    async def _h_handover_status(self, event, args: list[str]) -> None:
        await self._cmd_handover(event, self._chat_key_of(event), ["handover"])

    async def _h_handover_off(self, event, args: list[str]) -> None:
        await self._cmd_handover(event, self._chat_key_of(event), ["handover", "off"])

    async def _h_status(self, event, args: list[str]) -> None:
        counts = self.registry.count_by_origin()
        user_id = str(event.get_user_id() or "")
        info = self.diagnose_admin(user_id, "chat", event.get_platform() or "")
        uptime = max(1, int(time.time() - float(getattr(self, "started_at", time.time()))))
        usage = await self._usage_today()
        metrics = (
            CardMetric(texts.t("card_status_tokens"), f"{int(usage.get('tokens', 0) or 0):,}", tone="accent"),
            CardMetric(texts.t("card_status_calls"), f"{int(usage.get('calls', 0) or 0):,}"),
            CardMetric(texts.t("card_status_models"), str(len(self.pool.list_models()))),
            CardMetric(texts.t("card_status_tools"), f"{sum(counts.values())}", hint=f"eco {counts.get('eco', 0)}"),
        )
        runtime_rows = (
            CardRow(texts.t("card_status_version"), utils.module_version(), mono=True),
            CardRow(texts.t("card_status_framework"), str(info["framework_version"] or "-"), mono=True),
            CardRow(texts.t("card_status_platform"), str(event.get_platform() or "-")),
            CardRow(
                texts.t("card_status_uptime"),
                f"{uptime // 3600}h{(uptime % 3600) // 60:02d}m"
                if uptime >= 3600
                else f"{uptime // 60}m{uptime % 60:02d}s",
                mono=True,
            ),
        )
        resource_rows = (
            CardRow(texts.t("card_status_sessions"), str(len(await self.sessions.list_sessions()))),
            CardRow(texts.t("card_status_tasks"), str(len(await self.scheduler.list()))),
        )
        sections = (
            CardSection(title=texts.t("card_status_section_runtime"), rows=runtime_rows),
            CardSection(title=texts.t("card_status_section_resources"), rows=resource_rows),
        )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_status"),
                metrics=metrics,
                sections=sections,
                badge=texts.t("cmd_role_master")
                if info.get("master_is_master") or info.get("framework_master_matched")
                else (texts.t("status_admin") if info["is_admin"] else texts.t("status_member")),
                badge_tone="accent" if info["is_admin"] else "neutral",
            ),
        )

    async def _h_whoami(self, event, args: list[str]) -> None:
        user_id = str(event.get_user_id() or "")
        info = self.diagnose_admin(user_id, "chat", event.get_platform() or "")
        if info["master_is_master"] or info["framework_master_matched"]:
            source = texts.t("whoami_source_master")
        elif info["admins_matched"]:
            source = texts.t("whoami_source_admins")
        else:
            source = texts.t("whoami_source_none")
        rows = (
            CardRow(texts.t("card_whoami_source"), source),
            CardRow(texts.t("card_whoami_account"), str(info["user_id"] or "-"), mono=True),
            CardRow(texts.t("card_status_platform"), str(info["platform"] or "-")),
            CardRow(
                texts.t("card_whoami_scope"),
                texts.t("whoami_scope_admin" if info["is_admin"] else "whoami_scope_member"),
            ),
        )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_whoami"),
                rows=rows,
                badge=texts.t("whoami_admin" if info["is_admin"] else "whoami_member"),
                badge_tone="accent" if info["is_admin"] else "neutral",
            ),
        )

    async def _h_quota(self, event, args: list[str]) -> None:
        user_id = str(event.get_user_id() or "")
        today = time.strftime("%Y-%m-%d")
        data = await self.sdk.storage.aget(f"QvQChat:usage:{today}", {})
        by_user = data.get("by_user") if isinstance(data, dict) else {}
        used = int((by_user or {}).get(user_id, 0) or 0)
        personal = int(getattr(self.cfg, "user_daily_budget", 0) or 0)
        global_usage = await self._usage_today()
        tokens = int(global_usage.get("tokens", 0) or 0)
        calls = int(global_usage.get("calls", 0) or 0)
        metrics = (
            CardMetric(
                texts.t("quota_self_label"),
                f"{used:,}",
                hint=f"/ {personal:,}" if personal else texts.t("quota_no_limit"),
                progress=min(100.0, used * 100.0 / personal) if personal else None,
            ),
            CardMetric(texts.t("quota_global_label"), f"{tokens:,}", hint=texts.t("quota_calls_hint", calls=calls)),
        )
        note = texts.t("quota_admin_hint") if self.is_admin(user_id, platform=event.get_platform() or "") else ""
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_quota"),
                subtitle=today,
                metrics=metrics,
                note=note,
            ),
        )

    async def _h_health(self, event, args: list[str]) -> None:
        problems: list[str] = []
        try:
            await self.pool.chat(ChatRequest(messages=[{"role": "user", "content": "ping"}], max_tokens=1))
        except Exception as e:
            problems.append(texts.t("probe_models_down", error=utils.truncate(str(e), 100)))
        try:
            for name in self.sdk.adapter.list_registered():
                try:
                    bots = self.sdk.adapter.list_bots(str(name)) or {}
                    per = bots.get(name, bots) if isinstance(bots, dict) else {}
                    if isinstance(per, dict) and not per:
                        problems.append(texts.t("probe_adapter_offline", platform=str(name)))
                except Exception:
                    pass
        except Exception:
            pass
        if problems:
            lines = tuple(problems)
            tone = "warn"
            badge = texts.t("health_problem")
        else:
            lines = (texts.t("health_ok"),)
            tone = "ok"
            badge = texts.t("health_ok")
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_health"),
                lines=lines,
                badge=badge,
                badge_tone=tone,
            ),
        )

    async def _h_jobs(self, event, args: list[str]) -> None:
        jobs = await list_subjobs(self, limit=15)
        items = tuple(self._job_item(job) for job in jobs)
        lines = () if items else (texts.t("subjob_none"),)
        await self._send_card(
            event,
            CardViews.detail(eyebrow="QvQChat", title=texts.t("menu_subjobs"), items=items, lines=lines),
        )

    async def _h_jobs_cancel(self, event, args: list[str]) -> None:
        if not args:
            await self._command_result(event, texts.t("menu_jobs_cancel"), "/qvq jobs cancel <key>", tone="warn")
            return
        ok = cancel_subjob(self, str(args[0]))
        await self._command_result(
            event, texts.t("menu_subjobs"), texts.t("subjob_cancel_ok" if ok else "subjob_cancel_miss")
        )

    @staticmethod
    def _profile_user_of(event, chat_key: str, user_id: str) -> str:
        platform = str(event.get_platform() or "")
        uid = str(user_id or "")
        if not uid:
            parts = chat_key.split(":")
            if len(parts) == 3 and parts[1] == "private":
                uid = parts[2]
        return f"{platform}:{uid}" if (platform and uid) else ""

    @staticmethod
    def _priority_label(priority: str) -> str:
        key = f"card_priority_{priority}"
        return texts.t(key) if key in texts.STRINGS else texts.t("card_priority_normal")

    @staticmethod
    def _priority_tone(priority: str) -> str:
        return {"high": "warn", "normal": "accent", "low": "neutral"}.get(priority, "neutral")

    @staticmethod
    def _todo_item(item: dict) -> CardItem:
        marks = {
            "pending": ("neutral", "card_todo_status_pending"),
            "in_progress": ("accent", "card_todo_status_in_progress"),
            "completed": ("ok", "card_todo_status_completed"),
        }
        tone, key = marks.get(str(item.get("status")), marks["pending"])
        return CardItem(
            title=str(item.get("content") or "")[:80],
            meta=str(item.get("id") or ""),
            badge=texts.t(key),
            badge_tone=tone,
        )

    @staticmethod
    def _task_item(task: dict) -> CardItem:
        enabled = bool(task.get("enabled", True))
        name = str(task.get("name") or task.get("id") or "-")
        return CardItem(
            title=name,
            body=utils.truncate(str(task.get("prompt") or ""), 80),
            meta=utils.format_ts(float(task.get("next_run", 0))),
            badge="" if enabled else texts.t("card_paused"),
            badge_tone="neutral",
        )

    @staticmethod
    def _job_item(job: dict) -> CardItem:
        marks = {
            "running": ("accent", "card_job_running"),
            "done": ("ok", "card_job_done"),
            "error": ("err", "card_job_error"),
            "cancelled": ("neutral", "card_job_cancelled"),
            "interrupted": ("warn", "card_job_interrupted"),
        }
        tone, key = marks.get(str(job.get("status") or ""), ("neutral", ""))
        return CardItem(
            title=utils.truncate(str(job.get("task") or "-"), 60),
            body=utils.truncate(str(job.get("error") or ""), 120),
            meta=str(job.get("sub_key") or ""),
            badge=texts.t(key) if key else str(job.get("status") or ""),
            badge_tone=tone,
        )
