from __future__ import annotations

import time
from typing import Any
from collections.abc import Callable

from ..shared import texts, utils

MEM_PREFIX = "QvQChat:mem:"
GLOBAL_SCOPE = "global"
FORGET_PRUNE_KEY = "QvQChat:memforget:last_prune"

RETENTION_DAYS = {1: 14, 2: 14, 3: 60, 4: 180, 5: 0}


class MemoryStore:
    def __init__(self, sdk: Any, config: Any):
        self.sdk = sdk
        self.config = config
        self._vectors = None
        self._external_provider = None

    def set_external_provider(self, fn) -> None:
        """注册外部记忆提供者（fn() -> list[dict]，形状同内置条目）。"""
        self._external_provider = fn

    def _external_entries(self) -> list[dict]:
        fn = self._external_provider
        if fn is None:
            return []
        try:
            raw = fn() or []
        except Exception:
            return []
        out = []
        for item in raw:
            if not isinstance(item, dict) or not str(item.get("content") or "").strip():
                continue
            out.append(
                {
                    "content": str(item.get("content") or ""),
                    "category": str(item.get("category") or "general"),
                    "importance": max(1, min(5, int(item.get("importance") or 3))),
                    "ts": float(item.get("ts") or 0) or utils.now_ts(),
                    "source": str(item.get("source") or "ext"),
                    "external": True,
                    "scope": str(item.get("scope") or GLOBAL_SCOPE),
                    "source_chat_key": str(item.get("source_chat_key") or ""),
                }
            )
        return out

    def _vectors_if_enabled(self):
        if not getattr(self.config, "embedding_enabled", False):
            return None
        if self._vectors is not None:
            return self._vectors
        try:
            from ..engine import vectors as _vectors

            if (
                getattr(self.config, "embedding_enabled", False)
                and _vectors.available(self.config)
            ):
                self._vectors = _vectors
                return self._vectors
        except Exception:
            pass
        return None

    async def entries(self, chat_key: str) -> list[dict]:
        data = await self.sdk.storage.aget(MEM_PREFIX + chat_key, [])
        return data if isinstance(data, list) else []

    async def _save(self, chat_key: str, entries: list[dict]) -> None:
        await self.sdk.storage.aset(MEM_PREFIX + chat_key, entries)

    @staticmethod
    def _normalized(text: str) -> str:
        return "".join(str(text).lower().split())

    async def remember(
        self, chat_key: str, content: str, category: str = "", importance: int = 3, source: str = "user", *, source_chat_key: str = ""
    ) -> str:
        content = content.strip()
        if not content:
            return texts.t("memory_empty_content")
        entries = await self.entries(chat_key)
        normalized = self._normalized(content)
        for entry in entries:
            existing = self._normalized(entry.get("content", ""))
            if not existing:
                continue
            if (
                existing == normalized
                or (normalized in existing and len(normalized) * 3 >= len(existing))
                or (existing in normalized and len(existing) * 3 >= len(normalized))
            ):
                return texts.t("memory_duplicate")
        entries.append(
            {
                "content": content,
                "category": category or "general",
                "importance": max(1, min(5, int(importance or 3))),
                "ts": utils.now_ts(),
                "source": source if source in ("user", "auto") else "user",
                "source_chat_key": source_chat_key or (chat_key if not chat_key.startswith("usermem:") else ""),
            }
        )
        await self._maybe_forget(chat_key, entries)
        max_items = int(getattr(self.config, "memory_max", 200))
        if len(entries) > max_items:
            entries.sort(key=lambda e: (e.get("importance", 3), e.get("ts", 0)), reverse=True)
            entries = entries[:max_items]
        await self._save(chat_key, entries)
        return texts.t("memory_added", count=len(entries))

    async def _maybe_forget(self, chat_key: str, entries: list) -> int:
        if not bool(getattr(self.config, "memory_forget", True)):
            return 0
        today = time.strftime("%Y-%m-%d")
        try:
            last = await self.sdk.storage.aget(FORGET_PRUNE_KEY, "")
            if last == today:
                return 0
        except Exception:
            pass
        removed_total = 0
        try:
            now = time.time()
            mem_keys = [str(k) for k in (await self.sdk.storage.aget_all_keys() or []) if str(k).startswith(MEM_PREFIX)]
            stored_map = await self.sdk.storage.aget_multi(mem_keys) if mem_keys else {}
            updates: dict = {}
            for key, stored in stored_map.items():
                if not isinstance(stored, list) or not stored:
                    continue
                kept = []
                for entry in stored:
                    if not isinstance(entry, dict) or entry.get("source") != "auto":
                        kept.append(entry)
                        continue
                    days = RETENTION_DAYS.get(int(entry.get("importance") or 3), 60)
                    if days <= 0:
                        kept.append(entry)
                        continue
                    if now - float(entry.get("ts") or 0) > days * 86400:
                        removed_total += 1
                        continue
                    kept.append(entry)
                if len(kept) != len(stored):
                    updates[key] = kept
            if updates:
                await self.sdk.storage.aset_multi(updates)
            await self.sdk.storage.aset(FORGET_PRUNE_KEY, today)
        except Exception:
            return removed_total
        return removed_total

    async def recall(self, chat_key: str, query: str = "", limit: int = 0, *, semantic: bool | None = None, external: bool = True, visible: Callable[[dict], bool] | None = None) -> list[dict]:
        from .policy import BudgetPolicy
        if semantic is None:
            semantic = not (await BudgetPolicy.resolve(self.sdk, self.config, chat_key)).has("keyword_memory")
        extra = self._external_entries() if external else []
        extra = [entry for entry in extra if entry.get("scope", GLOBAL_SCOPE) == chat_key or (not chat_key.startswith("usermem:") and entry.get("scope", GLOBAL_SCOPE) == GLOBAL_SCOPE)]
        entries = await self.entries(chat_key) + extra
        if visible is not None:
            entries = [entry for entry in entries if visible(entry)]
        if not entries:
            return []
        now = utils.now_ts()
        if limit <= 0:
            limit = int(getattr(self.config, "memory_recall", 6))
        if not query.strip():
            return sorted(entries, key=lambda e: e.get("ts", 0), reverse=True)[:limit]
        vectors = self._vectors_if_enabled() if semantic else None
        if vectors is not None:
            try:
                qvecs = vectors.embed([query], self.config)
                qvec = qvecs[0] if qvecs else None
                if qvec is not None:
                    contents = [str(e.get("content") or "") for e in entries]
                    dvecs = vectors.embed(contents, self.config) if contents else []
                    if len(dvecs) == len(entries):
                        scored = []
                        for entry, dvec in zip(entries, dvecs):
                            score = vectors.cosine(qvec, dvec) * 3.0
                            if score <= 0:
                                continue
                            score += entry.get("importance", 3) * 0.1
                            days = max(0.0, (now - entry.get("ts", now)) / 86400)
                            score -= days * 0.05
                            scored.append((score, entry))
                        scored.sort(key=lambda pair: pair[0], reverse=True)
                        return [entry for score, entry in scored[:limit] if score > 0.2]
            except Exception:
                pass
        scored = []
        for entry in entries:
            score = utils.overlap_score(query, entry.get("content", "")) * 2.0
            if score <= 0:
                continue
            score += entry.get("importance", 3) * 0.1
            days = max(0.0, (now - entry.get("ts", now)) / 86400)
            score -= days * 0.05
            scored.append((score, entry))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [entry for score, entry in scored[:limit] if score > 0.2]

    async def forget(self, chat_key: str, query: str) -> int:
        query_norm = self._normalized(query)
        if not query_norm:
            return 0
        entries = await self.entries(chat_key)
        remaining = [
            e
            for e in entries
            if query_norm not in self._normalized(e.get("content", ""))
            and self._normalized(e.get("content", "")) not in query_norm
        ]
        removed = len(entries) - len(remaining)
        if removed:
            await self._save(chat_key, remaining)
        return removed

    async def remove(self, chat_key: str, content: str) -> bool:
        entries = await self.entries(chat_key)
        remaining = [e for e in entries if e.get("content") != content]
        if len(remaining) == len(entries):
            return False
        if remaining:
            await self._save(chat_key, remaining)
        else:
            await self.sdk.storage.adelete(MEM_PREFIX + chat_key)
        return True

    async def clear(self, chat_key: str) -> int:
        entries = await self.entries(chat_key)
        if entries:
            await self.sdk.storage.adelete(MEM_PREFIX + chat_key)
        return len(entries)

    async def list_scopes(self) -> list[dict]:
        """全作用域清单：keys + 逐键 get 合并为 aget_all_keys + aget_multi（一次批量读取）。"""
        scopes: list[dict] = []
        mem_keys = [
            str(k)
            for k in (await self.sdk.storage.aget_all_keys() or [])
            if isinstance(k, str) and k.startswith(MEM_PREFIX)
        ]
        stored_map = await self.sdk.storage.aget_multi(mem_keys) if mem_keys else {}
        for key, stored in stored_map.items():
            entries = stored if isinstance(stored, list) else []
            chat_key = key[len(MEM_PREFIX) :]
            last = entries[-1] if entries else {}
            scopes.append(
                {
                    "chat_key": chat_key,
                    "count": len(entries),
                    "last_ts": float(last.get("ts") or 0),
                    "last_text": str(last.get("content") or "")[:80],
                }
            )
        scopes.sort(key=lambda s: s["chat_key"])
        return scopes
