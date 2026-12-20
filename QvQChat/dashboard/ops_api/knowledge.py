"""运维 API：知识库与批量删除。"""

from __future__ import annotations

from ...shared import texts
from ..host import DashboardHost


class KnowledgeApiMixin(DashboardHost):
    async def _kb_stats_of(self, entries: list) -> dict:
        """知识库统计（条目数与分块总数）；按内容标记缓存，内容未变时不重复分块。

        :param entries: [list] 本次请求已取出的知识条目
        :return: [dict] {entries, chunks}
        """
        marker = (
            len(entries),
            max((float(e.get("created") or 0) for e in entries), default=0.0),
            max((float(e.get("updated") or 0) for e in entries), default=0.0),
            sum(len(str(e.get("content") or "")) for e in entries),
        )
        cache = getattr(self, "_kb_stats_cache", None)
        if not isinstance(cache, dict):
            cache = self._kb_stats_cache = {}
        cached = cache.get(marker)
        if isinstance(cached, dict):
            return cached
        kb = self.main.knowledge
        stats = {"entries": len(entries), "chunks": sum(len(kb.chunk(e.get("content", ""))) for e in entries)}
        cache.clear()
        cache[marker] = stats
        return stats

    async def kb_get(self, request):
        """知识库列表/检索：KB blob 单次读取；stats 基于同一份条目按标记缓存。"""
        query = self._query(request, "q") or ""
        kb = self.main.knowledge
        entries = await kb.list()
        if query:
            by_id = {str(e.get("id") or ""): e for e in entries}
            hits = await kb.search(query, top_k=8)
            items = [by_id[str(h.get("id") or "")] for h in hits if by_id.get(str(h.get("id") or ""))]
        else:
            items = entries
        stats = await self._kb_stats_of(entries)
        try:
            limit = max(1, min(int(self._query(request, "limit") or 100), 500))
        except ValueError:
            limit = 100
        try:
            offset = max(0, int(self._query(request, "offset") or 0))
        except ValueError:
            offset = 0
        total = len(items)
        return {"entries": items[offset : offset + limit], "total": total, "stats": stats}

    async def kb_add(self, request):
        body = await request.json()
        title = str((body or {}).get("title") or "").strip()
        content = str((body or {}).get("content") or "")
        if not title or not content.strip():
            return ({"error": texts.t("kb_need_title_content")}, 400)
        cooldown = (body or {}).get("cooldown_min")
        entry = await self.main.knowledge.add(
            title,
            content,
            source=str((body or {}).get("source") or ""),
            triggers=(body or {}).get("triggers"),
            priority=int((body or {}).get("priority") or 0),
            cooldown_min=int(cooldown) if cooldown is not None else None,
            owner=str((body or {}).get("scope") or ""),
        )
        await self.main.audit(
            "kb_add", {"id": entry.get("id"), "title": title, "scope": str((body or {}).get("scope") or "")}
        )
        return {"ok": True, "entry": entry}

    async def kb_update(self, request):
        body = await request.json()
        kb_id = str((body or {}).get("id") or "")
        if not kb_id:
            return ({"error": "id required"}, 400)
        updates: dict = {}
        if (body or {}).get("title") is not None:
            updates["title"] = str((body or {}).get("title") or "")
        if (body or {}).get("content") is not None:
            updates["content"] = str((body or {}).get("content") or "")
        if (body or {}).get("source") is not None:
            updates["source"] = str((body or {}).get("source") or "")
        if (body or {}).get("triggers") is not None:
            raw = (body or {}).get("triggers")
            if isinstance(raw, str):
                raw = [t.strip() for t in raw.split(",") if t.strip()]
            updates["triggers"] = raw
        if (body or {}).get("scope") is not None:
            updates["owner"] = str((body or {}).get("scope") or "")
        entry = await self.main.knowledge.update(kb_id, **updates)
        if entry is None:
            return ({"error": texts.t("kb_not_found", kb_id=kb_id)}, 404)
        await self.main.audit("kb_update", {"id": kb_id, "fields": sorted(updates.keys())})
        return {"ok": True, "entry": entry}

    async def kb_delete(self, request):
        body = await request.json()
        kid = str((body or {}).get("id") or "")
        entry = await self.main.knowledge.get(kid)
        ok = await self.main.knowledge.delete(kid)
        undo = ""
        if ok and entry:
            undo = await self._trash_put("kb", dict(entry))
            await self.main.audit("kb_delete", {"id": kid, "title": str(entry.get("title") or "")})
        return {"ok": ok, "undo": undo if ok else ""}

    async def kb_search(self, request):
        """检索测试：复用对话链路同一套打分（kb_auto_inject 同源），面板验证命中。"""
        body = await request.json()
        query = str((body or {}).get("query") or "").strip()
        if not query:
            return ({"error": "query required"}, 400)
        hits = await self.main.knowledge.search(query, top_k=5)
        return {"hits": hits}

    async def kb_export(self, request):
        return {"entries": await self.main.knowledge.export()}

    async def kb_import(self, request):
        body = await request.json()
        added = await self.main.knowledge.import_entries((body or {}).get("entries") or [])
        return {"ok": True, "added": added}

    async def kb_batch_delete(self, request):
        body = await request.json()
        ids = body.get("ids")
        if not isinstance(ids, list):
            return ({"error": "ids required"}, 400)
        removed = 0
        saved = []
        for kid in ids:
            entry = await self.main.knowledge.get(str(kid))
            if await self.main.knowledge.delete(str(kid)):
                removed += 1
                if entry:
                    saved.append(dict(entry))
        undo = await self._trash_put("kb_batch", {"entries": saved}) if saved else ""
        return {"ok": True, "removed": removed, "undo": undo}

    async def skills_batch_delete(self, request):
        body = await request.json()
        names = body.get("names")
        if not isinstance(names, list):
            return ({"error": "names required"}, 400)
        removed = 0
        saved = []
        for name in names:
            try:
                sk = await self.main.skills.get_skill(str(name))
                if sk and await self.main.skills.delete_skill(str(name)):
                    removed += 1
                    saved.append(
                        {
                            "name": sk.get("name") or str(name),
                            "description": sk.get("description") or "",
                            "body": sk.get("body") or "",
                        }
                    )
            except Exception:
                continue
        undo = await self._trash_put("skill_batch", {"items": saved}) if saved else ""
        return {"ok": True, "removed": removed, "undo": undo}

    async def sessions_batch_delete(self, request):
        body = await request.json()
        chat_keys = body.get("chat_keys")
        if not isinstance(chat_keys, list):
            return ({"error": "chat_keys required"}, 400)
        removed = 0
        for key in chat_keys:
            key = str(key or "")
            if not key:
                continue
            try:
                if await self.main.conversations.delete(key):
                    removed += 1
            except Exception:
                continue
        return {"ok": True, "removed": removed}
