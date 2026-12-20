"""会话 API：消息。"""

from __future__ import annotations

from ...shared.constants import COMPACT_STRATEGY_CHOICES
from ..host import DashboardHost


class MessagesApiMixin(DashboardHost):
    async def prompt_preview(self, request):
        """提示词调试器：dry-run 整条组装链，返回部件明细与全文（不落库、无副作用）。"""
        chat_key = self._query(request, "chat_key")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        try:
            prepared = await self.main.sessions.prepare(
                chat_key,
                "(调试预览：此处将替换为用户本次消息)",
                persist=False,
                debug=True,
                read_only=True,
            )
        except Exception as e:
            self.main.logger.debug(f"prompt preview failed: {e}")
            return ({"error": str(e)}, 500)
        return {
            "chat_key": chat_key,
            "model": prepared.get("model") or "",
            "persona": (prepared.get("persona") or {}).get("name") or "",
            "system_chars": len(prepared.get("system") or ""),
            "history_turns": len(prepared.get("contexts") or []),
            "debug": prepared.get("debug") or {},
            "inject_parts": prepared.get("inject_parts") or [],
            "system": prepared.get("system") or "",
        }

    async def session_messages(self, request):
        chat_key = self._query(request, "chat_key")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        contexts = await self.main.sessions.get_contexts(chat_key)
        total = len(contexts)
        start_raw = self._query(request, "start")
        limit_raw = self._query(request, "limit")
        start_i, limit_n = 0, 0
        try:
            limit_n = max(1, int(limit_raw)) if limit_raw else 0
        except ValueError:
            limit_n = 0
        try:
            start_i = int(start_raw) if start_raw is not None else None
        except ValueError:
            start_i = None
        if limit_n:
            if start_i is None:
                start_i = max(0, total - limit_n)
            start_i = max(0, min(start_i, total))
            window = contexts[start_i : start_i + limit_n]
        else:
            start_i = 0
            window = contexts
        platform = str(chat_key or "").split(":", 1)[0]
        bot_ids: set[str] = set()
        try:
            bot_getter = getattr(self.main, "_platform_bots", None)
            if callable(bot_getter):
                bot_ids = {str(item) for item in (bot_getter(platform) or set()) if str(item)}
        except Exception:
            bot_ids = set()
        for message in window:
            if not isinstance(message, dict):
                continue
            if message.get("role") == "user" and not message.get("sender_is_bot"):
                sender = str(message.get("sender") or "")
                content = str(message.get("content") or "")
                if (sender and sender in bot_ids) or "[bot]:" in content[:240]:
                    message["sender_is_bot"] = True
            if not isinstance(message.get("content"), list):
                continue
            text_parts: list[str] = []
            images: list[dict] = []
            for part in message["content"]:
                if not isinstance(part, dict):
                    continue
                if part.get("type") == "text":
                    text_parts.append(str(part.get("text") or ""))
                elif part.get("type") == "image_url":
                    images.append(
                        {
                            "isImage": True,
                            "name": "image",
                            "data": (part.get("image_url") or {}).get("url", ""),
                        }
                    )
            message["content"] = "\n".join(part for part in text_parts if part)
            if images:
                message["atts"] = images
        return {
            "chat_key": chat_key,
            "summary": await self.main.sessions.summary_of(chat_key) if start_i == 0 else "",
            "messages": window,
            "total": total,
            "start": start_i,
        }

    async def session_messages_search(self, request):
        chat_key = self._query(request, "chat_key")
        query = str(self._query(request, "q") or "").strip()
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        if not query:
            return {"chat_key": chat_key, "query": "", "hits": [], "total": 0}
        try:
            limit_n = max(1, min(int(self._query(request, "limit") or 50), 200))
        except ValueError:
            limit_n = 50
        needle = query.lower()
        contexts = await self.main.sessions.get_contexts(chat_key)
        text_of = self.main.sessions._text_of
        hits: list[dict] = []
        for index in range(len(contexts) - 1, -1, -1):
            message = contexts[index]
            if not isinstance(message, dict):
                continue
            body = text_of(message.get("content"))
            if not body:
                continue
            hit = body.lower().find(needle)
            if hit < 0:
                continue
            radius = 60
            start = max(0, hit - radius)
            end = min(len(body), hit + len(needle) + radius)
            snippet = body[start:end].replace("\n", " ").strip()
            if start > 0:
                snippet = "…" + snippet
            if end < len(body):
                snippet += "…"
            hits.append(
                {
                    "index": index,
                    "role": str(message.get("role") or ""),
                    "ts": message.get("ts"),
                    "snippet": snippet,
                    "match": body[hit : hit + len(needle)],
                }
            )
        total = len(hits)
        return {
            "chat_key": chat_key,
            "query": query,
            "hits": hits[:limit_n],
            "total": total,
        }

    async def session_message_delete(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        try:
            index = int((body or {}).get("index", -1))
        except (TypeError, ValueError):
            return ({"error": "bad index"}, 400)
        if await self.main.conversations.delete_message(chat_key, index):
            return {"ok": True}
        return ({"error": "index out of range"}, 400)

    async def session_context_edit(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        try:
            index = int((body or {}).get("index", -1))
        except (TypeError, ValueError):
            return ({"error": "bad index"}, 400)
        content = str((body or {}).get("content") or "")
        attachments = (body or {}).get("attachments")
        if await self.main.conversations.edit_message(chat_key, index, content, attachments):
            return {"ok": True}
        return ({"error": "index out of range"}, 400)

    async def session_rewind(self, request):
        """编辑并重发：丢弃该条及其之后的消息，返回原文（前端拿到后走正常发送管线）。"""
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        try:
            index = int((body or {}).get("index", -1))
        except (TypeError, ValueError):
            return ({"error": "bad index"}, 400)
        if self._live.busy(chat_key):
            return ({"error": "session busy"}, 409)
        ok, text = await self.main.conversations.rewind_to(chat_key, index)
        if not ok:
            return ({"error": "index out of range"}, 400)
        return {"ok": True, "text": text}

    async def session_regenerate(self, request):
        """F2 重新生成：弹出末轮交换并返回 user 文本，前端再走正常发送管线。"""
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        if self._live.busy(chat_key):
            return ({"error": "session busy"}, 409)
        text = str(await self.main.sessions.pop_last_exchange(chat_key) or "")
        if not text:
            return ({"error": "nothing to regenerate"}, 409)
        return {"ok": True, "text": text}

    async def session_compact(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        strategy = str((body or {}).get("strategy") or "") or None
        if strategy is not None and strategy.lower() not in COMPACT_STRATEGY_CHOICES:
            return ({"error": f"strategy must be one of {', '.join(COMPACT_STRATEGY_CHOICES)}"}, 400)
        raw_keep = (body or {}).get("keep_recent")
        try:
            keep_recent = int(raw_keep) if raw_keep is not None else None
        except (TypeError, ValueError):
            keep_recent = None
        report = await self.main.conversations.compact_now(chat_key, strategy=strategy, keep_recent=keep_recent)
        return {"ok": True, "report": report}

    async def sessions_delete(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        from ...conversation.repository import CONV_PREFIX

        state = await self.sdk.storage.aget(CONV_PREFIX + chat_key, None)
        undo = ""
        if isinstance(state, dict):
            undo = await self._trash_put("session", {"chat_key": chat_key, "state": state})
        ok = await self.main.conversations.delete(chat_key)
        return {"ok": ok, "undo": undo if ok else ""}

    async def sessions_create(self, request):
        body = await request.json()
        chat_key = await self.main.conversations.create(
            platform=str((body or {}).get("platform") or "dashboard"),
            detail_type=str((body or {}).get("detail_type") or "private"),
            target_id=str((body or {}).get("target_id") or ""),
        )
        return {"ok": True, "chat_key": chat_key}

    async def sessions_delete_archived(self, request):
        return {"ok": True, "removed": await self.main.conversations.delete_archived()}

    async def sessions_reset(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        await self.main.sessions.reset(chat_key)
        return {"ok": True}

    async def session_flags(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        pinned = (body or {}).get("pinned")
        archived = (body or {}).get("archived")
        await self.main.sessions.set_flags(
            chat_key,
            pinned=None if pinned is None else bool(pinned),
            archived=None if archived is None else bool(archived),
        )
        return {"ok": True}

    async def session_rename(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        name = str((body or {}).get("name") or "").strip()[:60]
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        await self.main.sessions.set_name(chat_key, name)
        return {"ok": True, "name": name}

    async def session_routes(self, request):
        body = await request.json()
        target = str((body or {}).get("target") or "").strip()
        if not target:
            return ({"error": "target required"}, 400)
        sources = (body or {}).get("sources")
        if isinstance(sources, list):
            routes = {k: v for k, v in (await self.main.sessions.routes()).items() if v != target}
            for src in sources:
                src = str(src).strip()
                if src and src != target:
                    routes[src] = target
            await self.main.sessions.save_routes(routes)
            return {"ok": True, "sources": sorted(k for k, v in routes.items() if v == target)}
        return {"sources": await self.main.sessions.routes_into(target)}
