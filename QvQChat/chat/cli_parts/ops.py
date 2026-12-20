"""聊天命令的运维子命令。"""

from __future__ import annotations

import time

from ..host import ChatHost
from ...shared import texts, utils
from ...engine.base import ChatRequest

from ...tools_builtin import erispulse


class OpsCommandsMixin(ChatHost):
    async def _cmd_todo(self, event, chat_key: str, user_id: str, tokens: list) -> None:
        store = self.sessions.todos
        action = tokens[1].lower() if len(tokens) >= 2 else ""
        if action in ("clear", "清空"):
            from ...runtime.authorization import is_framework_master

            if not is_framework_master(user_id, event.get_platform() or ""):
                await event.reply(texts.t("needs_master"))
                return
            confirm = tokens[2].lower() if len(tokens) >= 3 else ""
            if confirm not in ("confirm", "确认", "確認"):
                await event.reply(texts.t("memories_clear_need_confirm"))
                return
            todos = store.items(chat_key)
            store.replace(chat_key, [])
            await event.reply(texts.t("memories_cleared", target="todo", count=len(todos)))
            return
        if action in ("done", "完成", "done") and len(tokens) >= 3:
            todo = store.update(chat_key, str(tokens[2]), status="completed")
            if todo is None:
                await event.reply(texts.t("task_not_found", id=str(tokens[2])))
                return
        scope_all = action in ("all", "全部")
        key = self._all_todo_key(chat_key) if scope_all else chat_key
        todos = store.items(key) if not scope_all else []
        if scope_all:
            platform = chat_key.split(":", 1)[0]
            count = 0
            todos = []
            for session in await self.sessions.list_sessions():
                if count >= 20:
                    break
                k = str(session.get("chat_key") or "")
                if not k.startswith(platform + ":"):
                    continue
                count += 1
                for item in store.items(k):
                    await todos.append({**item, "_key": k})
        mark = {"pending": "[ ]", "in_progress": "[~]", "completed": "[x]"}
        if not todos:
            await event.reply(texts.t("todo_empty"))
            return
        lines = [
            f"{mark.get(t.get('status'), '[ ]')} {t.get('content', '')[:60]}（{t.get('id')}）"
            + (f" @{t.get('_key')}" if scope_all else "")
            for t in todos[:15]
        ]
        await event.reply(texts.t("todo_list_header", count=len(todos)) + "\n" + "\n".join(lines))

    @staticmethod
    def _all_todo_key(chat_key: str) -> str:
        return chat_key

    async def _cmd_subjobs(self, event, user_id: str, tokens: list) -> None:
        from ...tools_builtin.agent import list_subjobs, cancel_subjob

        if len(tokens) >= 2 and tokens[1].lower() in ("cancel", "取消") and len(tokens) >= 3:
            ok = cancel_subjob(self, str(tokens[2]))
            await event.reply(texts.t("subjob_cancel_ok" if ok else "subjob_cancel_miss"))
            return
        jobs = await list_subjobs(self, limit=15)
        if not jobs:
            await event.reply(texts.t("subjob_none"))
            return
        lines = []
        for j in jobs:
            status = str(j.get("status") or "?")
            mark = {"running": "▶", "done": "✓", "error": "✗", "cancelled": "⊘", "interrupted": "⏸"}.get(status, "·")
            line = f"{mark} [{status}] {utils.truncate(str(j.get('task') or ''), 40)}（{j.get('sub_key', '')[:28]}…）"
            if j.get("error"):
                line += f"\n   ⚠ {utils.truncate(str(j.get('error')), 80)}"
            lines.append(line)
        await event.reply(texts.t("subjob_list_header", count=len(jobs)) + "\n" + "\n".join(lines))

    async def _cmd_health(self, event) -> None:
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
        if not problems:
            await event.reply(texts.t("health_ok"))
            return
        await event.reply(texts.t("probe_report", problems="\n".join(f"- {p}" for p in problems)))

    async def _cmd_quota(self, event, user_id: str) -> None:
        today = time.strftime("%Y-%m-%d")
        data = await self.sdk.storage.aget(f"QvQChat:usage:{today}", {})
        data = data if isinstance(data, dict) else {}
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
        if self.is_admin(user_id, platform=""):
            lines.append(texts.t("quota_admin_hint"))
        await event.reply("\n".join(lines))

    @staticmethod
    def _profile_user_of(event, chat_key: str, user_id: str) -> str:
        platform = str(event.get_platform() or "")
        uid = str(user_id or "")
        if not uid:
            parts = chat_key.split(":")
            if len(parts) == 3 and parts[1] == "private":
                uid = parts[2]
        return f"{platform}:{uid}" if (platform and uid) else ""

    async def _cmd_memories(self, event, chat_key: str, user_id: str, tokens: list) -> None:
        action = tokens[1].lower() if len(tokens) > 1 else ""
        if action in ("clear", "清空"):
            await self._cmd_memories_clear(event, chat_key, user_id, tokens)
            return
        entries = await self.memory.entries(chat_key)
        facts = await self.sessions.facts_of(chat_key)
        profile_user = self._profile_user_of(event, chat_key, user_id)
        lines = [
            texts.t("memories_title"),
            texts.t("memories_memory_count", count=len(entries)),
            texts.t("memories_facts_count", count=len(facts)),
        ]
        for entry in entries[:3]:
            content = str(entry.get("content") or "")
            if content:
                lines.append(f"- {content[:80]}")
        if profile_user:
            lines.append(texts.t("memories_profile_title", user=profile_user))
            from ...conversation.policy import ContextPolicy
            policy = await ContextPolicy.resolve(self.sdk, self.cfg, chat_key)
            lines.append(await self.sessions.profile.describe(profile_user) if policy.profile_allowed(chat_key) else texts.t("profile_group_restricted"))
        else:
            lines.append(texts.t("profile_empty"))
        await event.reply("\n".join(lines))

    async def _cmd_memories_clear(self, event, chat_key: str, user_id: str, tokens: list) -> None:
        if not self.is_admin(user_id, platform=event.get_platform() or ""):
            await event.reply(texts.t("needs_admin"))
            return
        target = tokens[2].lower() if len(tokens) > 2 else ""
        aliases = {
            "profile": "profile",
            "画像": "profile",
            "facts": "facts",
            "事实": "facts",
            "memory": "memory",
            "记忆": "memory",
            "記憶": "memory",
        }
        kind = aliases.get(target)
        if kind is None:
            await event.reply(texts.t("memories_clear_usage"))
            return
        from ...runtime.authorization import is_framework_master

        if kind in ("profile", "facts") and not is_framework_master(user_id, event.get_platform() or ""):
            await event.reply(texts.t("needs_master"))
            return
        confirm = tokens[3].lower() if len(tokens) > 3 else ""
        if confirm not in ("confirm", "yes", "y", "确认", "確認", "确定", "確定"):
            await event.reply(texts.t("memories_clear_need_confirm"))
            return
        if kind == "profile":
            profile_user = self._profile_user_of(event, chat_key, user_id)
            if not profile_user:
                await event.reply(texts.t("profile_empty"))
                return
            removed = await self.sessions.profile.clear(profile_user)
            await event.reply(texts.t("memories_cleared", target=kind, count=removed))
            return
        if kind == "facts":
            state = await self.sessions._state(chat_key)
            count = len(state.get("facts") or [])
            state["facts"] = []
            await self.sessions._save_no_touch(chat_key, state)
            await event.reply(texts.t("memories_cleared", target=kind, count=count))
            return
        removed = await self.memory.clear(chat_key)
        await event.reply(texts.t("memories_cleared", target=kind, count=removed))
