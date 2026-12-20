"""命令树叶子的业务实现。"""

from __future__ import annotations

import time

from ..host import ChatHost
from ...conversation.policy import get_policy, set_policy
from ...engine.base import ChatRequest
from ...shared import texts, utils
from ...tools_builtin import erispulse
from ...tools_builtin.agent import cancel_subjob, list_subjobs
from ..card_ui import CardMetric, CardRow, CardViews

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
        trigger_text = trigger + (f"  ·  {override}" if override else "")
        budget = int(policy.get("session_budget") or 0)
        rows = (
            CardRow(texts.t("cmd_menu_g_session"), trigger_text),
            CardRow(texts.t("menu_persona"), str(persona.get("name") or persona.get("id") or "-")),
            CardRow(texts.t("card_session_priority"), str(policy.get("priority") or "normal")),
            CardRow(texts.t("card_session_lowtoken"), "on" if policy.get("low_token") else "off"),
            CardRow(texts.t("card_session_budget"), f"{budget}" if budget else texts.t("quota_no_limit")),
            CardRow(texts.t("menu_tasks"), str(len(tasks))),
        )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_session_status"),
                subtitle=chat_key,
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
            await event.reply(texts.t("rewind_empty"))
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
            CardRow(
                texts.t("card_persona_temperature"),
                str(persona.get("temperature") if persona.get("temperature") is not None else "auto"),
            ),
            CardRow(texts.t("card_persona_roster"), str(len(roster))),
        )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow=texts.t("menu_persona"),
                title=str(persona.get("name") or persona.get("id") or "Persona"),
                subtitle=chat_key,
                rows=rows,
                badge=self._command_role(event),
                badge_tone="accent",
            ),
        )

    async def _h_persona_set(self, event, args: list[str]) -> None:
        if not args:
            await event.reply("/qvq persona set <id>")
            return
        pid = args[0]
        persona = self.personas.get(pid)
        if persona.get("id") != pid:
            await event.reply(texts.t("persona_unknown", id=pid))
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
        lines = [
            texts.t("memories_memory_count", count=len(entries)),
            texts.t("memories_facts_count", count=len(facts)),
        ]
        for entry in entries[:5]:
            content = str(entry.get("content") or "")
            if content:
                lines.append(f"· {content[:100]}")
        if profile_user:
            lines.append("")
            lines.append(texts.t("memories_profile_title", user=profile_user))
            from ...conversation.policy import ContextPolicy
            policy = await ContextPolicy.resolve(self.sdk, self.cfg, chat_key)
            lines.append(await self.sessions.profile.describe(profile_user) if policy.profile_allowed(chat_key) else texts.t("profile_group_restricted"))
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_memories"),
                subtitle=chat_key,
                lines=tuple(lines),
            ),
        )

    async def _h_memory_clear_usage(self, event, args: list[str]) -> None:
        await event.reply(texts.t("memories_clear_usage"))

    async def _h_memory_clear_profile(self, event, args: list[str]) -> None:
        await self._clear_memory(event, self._chat_key_of(event), str(event.get_user_id() or ""), "profile", args)

    async def _h_memory_clear_facts(self, event, args: list[str]) -> None:
        await self._clear_memory(event, self._chat_key_of(event), str(event.get_user_id() or ""), "facts", args)

    async def _h_memory_clear_chat(self, event, args: list[str]) -> None:
        await self._clear_memory(event, self._chat_key_of(event), str(event.get_user_id() or ""), "memory", args)

    async def _clear_memory(self, event, chat_key: str, user_id: str, kind: str, args: list[str]) -> None:
        if not args or args[-1].lower() not in ("confirm", "yes", "y", "确认", "確認", "确定", "確定"):
            await event.reply(texts.t("memories_clear_need_confirm"))
            return
        if kind == "profile":
            profile_user = self._profile_user_of(event, chat_key, user_id)
            if not profile_user:
                await event.reply(texts.t("profile_empty"))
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
        items = self.sessions.todos.items(chat_key)
        if not items:
            lines = (texts.t("todo_empty"),)
        else:
            marks = {"pending": "[ ]", "in_progress": "[~]", "completed": "[x]"}
            lines = tuple(
                f"{marks.get(str(item.get('status')), '[ ]')} {str(item.get('content') or '')[:80]}  ({item.get('id')})"
                for item in items[:15]
            )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_todo"),
                subtitle=texts.t("todo_list_header", count=len(items)),
                lines=lines,
            ),
        )

    async def _h_todo_done(self, event, args: list[str]) -> None:
        if not args:
            await event.reply("/qvq todo done <id>")
            return
        await self._cmd_todo(event, self._chat_key_of(event), str(event.get_user_id() or ""), ["todo", "done", *args])

    async def _h_todo_clear(self, event, args: list[str]) -> None:
        await self._cmd_todo(event, self._chat_key_of(event), str(event.get_user_id() or ""), ["todo", "clear", *args])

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
                badge=texts.t("menu_usage"),
                badge_tone="accent",
            ),
        )

    async def _h_task(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        show_all = bool(args and args[0].lower() in ("all", "全部"))
        tasks = await self.scheduler.list()
        if not show_all:
            tasks = [t for t in tasks if str(t.get("chat_key") or "") == chat_key]
        if not tasks:
            lines = (texts.t("task_list_empty"),)
        else:
            lines = tuple(
                f"{t.get('name') or t.get('id')}  ·  {utils.format_ts(float(t.get('next_run', 0)))}\n{utils.truncate(str(t.get('prompt') or ''), 80)}"
                for t in tasks[:10]
            )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_tasks"),
                subtitle=chat_key if not show_all else "all",
                lines=lines,
            ),
        )

    async def _h_task_run(self, event, args: list[str]) -> None:
        if not args:
            await event.reply("/qvq task run <id>")
            return
        name = await self.scheduler.run_now(str(args[0]))
        if not name:
            await event.reply(texts.t("task_not_found", id=str(args[0])))
            return
        await self._command_result(event, texts.t("menu_tasks"), texts.t("task_triggered", name=name, id=str(args[0])))

    async def _h_trigger(self, event, args: list[str]) -> None:
        chat_key = self._chat_key_of(event)
        effective = await self._trigger_mode_of(chat_key)
        override = await self.sessions.trigger_mode_of(chat_key)
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow=texts.t("menu_trigger"),
                title=texts.t("card_trigger_current"),
                subtitle=effective,
                lines=(
                    texts.t("card_trigger_global", mode=str(getattr(self.cfg, "trigger_mode", "all") or "all")),
                    texts.t("card_trigger_override", mode=override or "-"),
                    texts.t("card_trigger_options"),
                ),
            ),
        )

    async def _h_policy(self, event, args: list[str]) -> None:
        policy = await get_policy(self.sdk, self._chat_key_of(event))
        budget = int(policy.get("session_budget") or 0)
        rows = (
            CardRow(texts.t("card_session_priority"), str(policy.get("priority") or "normal")),
            CardRow(texts.t("card_session_lowtoken"), "on" if policy.get("low_token") else "off"),
            CardRow(texts.t("card_session_budget"), f"{budget}" if budget else texts.t("quota_no_limit")),
        )
        await self._send_card(
            event,
            CardViews.detail(eyebrow=texts.t("cmd_desc_policy"), title=texts.t("cmd_desc_policy"), rows=rows),
        )

    async def _h_policy_priority(self, event, args: list[str]) -> None:
        if not args or args[0].lower() not in ("high", "normal", "low"):
            await event.reply(texts.t("cmd_policy_usage"))
            return
        await set_policy(self.sdk, self._chat_key_of(event), priority=args[0].lower())
        await self._h_policy(event, [])

    async def _h_policy_lowtoken(self, event, args: list[str]) -> None:
        if not args or args[0].lower() not in ("on", "off"):
            await event.reply(texts.t("cmd_policy_usage"))
            return
        await set_policy(self.sdk, self._chat_key_of(event), low_token=args[0].lower() == "on")
        await self._h_policy(event, [])

    async def _h_policy_budget(self, event, args: list[str]) -> None:
        try:
            value = max(0, int(args[0])) if args else -1
        except (TypeError, ValueError):
            value = -1
        if value < 0:
            await event.reply(texts.t("cmd_policy_usage"))
            return
        await set_policy(self.sdk, self._chat_key_of(event), session_budget=value)
        await self._h_policy(event, [])

    async def _h_trigger_set(self, event, args: list[str]) -> None:
        valid = ("all", "at_only", "lurk", "off")
        if not args or args[0].lower() not in valid:
            await event.reply(texts.t("cmd_trigger_usage"))
            return
        await self.sessions.set_trigger(self._chat_key_of(event), args[0].lower())
        await self._h_trigger(event, [])

    async def _h_listen(self, event, args: list[str]) -> None:
        if not args or args[0].lower() not in ("on", "off", "开", "关"):
            await event.reply(texts.t("cmd_listen_usage"))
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
            await event.reply(texts.t("handover_usage_hint"))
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
        rows = (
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
            CardRow(texts.t("card_status_tokens"), f"{int(usage.get('tokens', 0) or 0):,}", mono=True),
            CardRow(texts.t("card_status_calls"), f"{int(usage.get('calls', 0) or 0):,}", mono=True),
            CardRow(texts.t("card_status_models"), str(len(self.pool.list_models()))),
            CardRow(texts.t("card_status_tools"), f"{sum(counts.values())} · eco {counts.get('eco', 0)}"),
            CardRow(texts.t("card_status_sessions"), str(len(await self.sessions.list_sessions()))),
            CardRow(texts.t("card_status_tasks"), str(len(await self.scheduler.list()))),
            CardRow(
                texts.t("card_status_identity"),
                texts.t("status_admin") if info["is_admin"] else texts.t("status_member"),
            ),
        )
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_status"),
                rows=rows,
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
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow="QvQChat",
                title=texts.t("menu_whoami"),
                lines=(
                    texts.t(
                        "cmd_whoami",
                        identity=texts.t("whoami_admin" if info["is_admin"] else "whoami_member"),
                        source=source,
                        uid=info["user_id"] or "-",
                        platform=info["platform"] or "-",
                        scope=texts.t("whoami_scope_admin" if info["is_admin"] else "whoami_scope_member"),
                    ),
                ),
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
        lines = [
            texts.t("quota_self_line", used=used, limit=(f"{personal:,}" if personal else texts.t("quota_no_limit"))),
            texts.t(
                "quota_global_line",
                tokens=int(global_usage.get("tokens", 0) or 0),
                calls=int(global_usage.get("calls", 0) or 0),
            ),
        ]
        if self.is_admin(user_id, platform=event.get_platform() or ""):
            lines.append(texts.t("quota_admin_hint"))
        await self._send_card(
            event,
            CardViews.detail(eyebrow="QvQChat", title=texts.t("menu_quota"), subtitle=today, lines=tuple(lines)),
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
                eyebrow="QvQChat", title=texts.t("menu_health"), lines=lines, badge=badge, badge_tone=tone
            ),
        )

    async def _h_jobs(self, event, args: list[str]) -> None:
        jobs = await list_subjobs(self, limit=15)
        if not jobs:
            lines = (texts.t("subjob_none"),)
        else:
            marks = {"running": "▶", "done": "✓", "error": "✗", "cancelled": "⊘", "interrupted": "⏸"}
            lines = tuple(
                f"{marks.get(str(j.get('status') or '?'), '·')} [{j.get('status')}] {utils.truncate(str(j.get('task') or ''), 60)}"
                for j in jobs
            )
        await self._send_card(
            event,
            CardViews.detail(eyebrow="QvQChat", title=texts.t("menu_subjobs"), lines=lines),
        )

    async def _h_jobs_cancel(self, event, args: list[str]) -> None:
        if not args:
            await event.reply("/qvq jobs cancel <key>")
            return
        ok = cancel_subjob(self, str(args[0]))
        await self._command_result(
            event, texts.t("menu_subjobs"), texts.t("subjob_cancel_ok" if ok else "subjob_cancel_miss")
        )
