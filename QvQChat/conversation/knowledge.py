"""知识库：条目存储、分块、词面检索、世界书与可选向量检索。"""

from __future__ import annotations

import re
import time
import uuid

from ..shared import utils
from ..engine import vectors

KB_KEY = "QvQChat:kb"
VEC_PREFIX = "QvQChat:kbvec:"
CHUNK_SIZE = 400
CHUNK_OVERLAP = 50
DEFAULT_COOLDOWN_MIN = 30
SEMANTIC_MIN_SCORE = 0.2
_TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]")


def _tokenize(text: str) -> list[str]:
    low = str(text or "").lower()
    singles = _TOKEN_RE.findall(low)
    cjk = [c for c in singles if "\u4e00" <= c <= "\u9fff"]
    bigrams = [cjk[i] + cjk[i + 1] for i in range(len(cjk) - 1)]
    words = [t for t in singles if t not in cjk]
    return words + cjk + bigrams


def chunk_text(content: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    text = str(content or "").strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]
    chunks = []
    step = max(1, size - overlap)
    for start in range(0, len(text), step):
        piece = text[start : start + size]
        if piece.strip():
            chunks.append(piece.strip())
        if start + size >= len(text):
            break
    return chunks


class KnowledgeBase:
    def __init__(self, sdk, cfg=None):
        self.sdk = sdk
        self._external_provider = None
        self.cfg = cfg
        self.vectors = vectors

    def _chunk_params(self) -> tuple[int, int]:
        size = int(getattr(self.cfg, "kb_chunk_size", CHUNK_SIZE) or CHUNK_SIZE)
        overlap = int(getattr(self.cfg, "kb_chunk_overlap", CHUNK_OVERLAP) or 0)
        return max(80, size), max(0, min(overlap, size // 2))

    def chunk(self, content: str) -> list[str]:
        size, overlap = self._chunk_params()
        return chunk_text(content, size=size, overlap=overlap)

    async def _load(self) -> dict:
        data = await self.sdk.storage.aget(KB_KEY, {})
        return data if isinstance(data, dict) else {}

    async def _save(self, entries: dict) -> None:
        await self.sdk.storage.aset(KB_KEY, entries)

    def set_external_provider(self, provider) -> None:
        """注入生态模块贡献的只读知识条目（经 qvq_extensions）。"""
        self._external_provider = provider

    def _external_entries(self) -> list[dict]:
        if self._external_provider is None:
            return []
        try:
            items = self._external_provider() or []
        except Exception:
            return []
        return [item for item in items if isinstance(item, dict) and item.get("content")]

    def _norm_triggers(self, triggers) -> list[str]:
        if triggers is None:
            return []
        raw = triggers if isinstance(triggers, (list, tuple)) else str(triggers).split(",")
        return [str(t).strip() for t in raw if str(t).strip()]

    @staticmethod
    def _visible(entry: dict, viewer: str | None) -> bool:
        if viewer is None:
            return True
        owner = str(entry.get("owner") or "")
        if not owner:
            return True
        return owner == viewer or owner == viewer.split(":", 1)[0]

    def _default_cooldown(self) -> int:
        try:
            return int(getattr(self.cfg, "kb_cooldown_min", DEFAULT_COOLDOWN_MIN) or 0)
        except (TypeError, ValueError):
            return DEFAULT_COOLDOWN_MIN

    async def add(
        self,
        title: str,
        content: str,
        source: str = "",
        triggers: list | None = None,
        priority: int = 0,
        cooldown_min: int | None = None,
        owner: str = "",
    ) -> dict:
        entry = {
            "id": uuid.uuid4().hex[:12],
            "title": str(title or "").strip() or "untitled",
            "content": str(content or ""),
            "source": str(source or ""),
            "owner": str(owner or ""),
            "created": utils.now_ts(),
        }
        trig = self._norm_triggers(triggers)
        if trig:
            entry["triggers"] = trig
            entry["priority"] = int(priority or 0)
            entry["cooldown_min"] = int(cooldown_min if cooldown_min is not None else self._default_cooldown())
        entries = await self._load()
        entries[entry["id"]] = entry
        await self._save(entries)
        return entry

    async def update(
        self,
        kb_id: str,
        title: str | None = None,
        content: str | None = None,
        source: str | None = None,
        triggers: list | None = None,
        owner: str | None = None,
    ) -> dict | None:
        """编辑知识库条目：只改传入的字段；triggers 传 [] 清空触发词，None 不动。"""
        entries = await self._load()
        entry = entries.get(kb_id)
        if not isinstance(entry, dict):
            return None
        if title is not None:
            entry["title"] = str(title).strip() or "untitled"
        content_changed = False
        if content is not None and str(content) != entry.get("content", ""):
            entry["content"] = str(content)
            content_changed = True
        if source is not None:
            entry["source"] = str(source)
        if owner is not None:
            entry["owner"] = str(owner or "")
        if triggers is not None:
            trig = self._norm_triggers(triggers)
            if trig:
                entry["triggers"] = trig
            else:
                entry.pop("triggers", None)
                entry.pop("priority", None)
                entry.pop("cooldown_min", None)
        entry["updated"] = utils.now_ts()
        entries[kb_id] = entry
        await self._save(entries)
        if content_changed:
            try:
                await self.sdk.storage.adelete(VEC_PREFIX + kb_id)
            except Exception:
                pass
        return entry

    async def restore_entry(self, entry: dict) -> bool:
        """按原 id 写回条目（回收站恢复；不重生成 id）。"""
        data = await self._load()
        eid = str(entry.get("id") or "")
        if not eid:
            return False
        data[eid] = dict(entry)
        await self._save(data)
        return True

    async def delete(self, kb_id: str) -> bool:
        entries = await self._load()
        if kb_id not in entries:
            return False
        entries.pop(kb_id)
        await self._save(entries)
        await self.sdk.storage.adelete(VEC_PREFIX + kb_id)
        return True

    async def list(self) -> list[dict]:
        entries = await self._load()
        return sorted(entries.values(), key=lambda e: e.get("created", 0), reverse=True)

    async def get(self, kb_id: str) -> dict | None:
        entries = await self._load()
        return entries.get(kb_id)

    async def _chunks(self, viewer: str | None = None, external: bool = True) -> list[dict]:
        out = []
        stored = await self._load()
        entries = list(stored.values()) + (self._external_entries() if external else [])
        for entry in entries:
            if not self._visible(entry, viewer):
                continue
            for piece in self.chunk(entry.get("content", "")):
                out.append({"entry": entry, "text": piece})
        return out

    async def triggered(
        self, context_texts: list[str], now: float | None = None, viewer: str | None = None, *, read_only: bool = False
    ) -> list[dict]:
        """扫描最近消息文本：任一 trigger 关键词命中（大小写不敏感包含）且不在冷却期"""
        if not getattr(self.cfg, "kb_triggers_enabled", True):
            return []
        texts = " \n ".join(str(t or "") for t in (context_texts or []) if str(t or "").strip()).lower()
        if not texts:
            return []
        ts = float(now if now is not None else time.time())
        entries = await self._load()
        external = [] if read_only else self._external_entries()
        hits: list[dict] = []
        changed = False
        for entry in list(entries.values()) + external:
            if not self._visible(entry, viewer):
                continue
            trig = [str(t).lower() for t in (entry.get("triggers") or []) if str(t).strip()]
            if not trig:
                continue
            cooldown = float(int(entry.get("cooldown_min", DEFAULT_COOLDOWN_MIN) or 0))
            last = float(entry.get("last_trigger_ts") or 0)
            if last > 0 and cooldown > 0 and ts - last < cooldown * 60:
                continue
            if any(t in texts for t in trig):
                hits.append(entry)
                if not read_only:
                    entry["last_trigger_ts"] = ts
                    changed = True
        if changed:
            await self._save(entries)
        hits.sort(key=lambda e: (-int(e.get("priority", 0) or 0), float(e.get("created", 0) or 0)))
        return hits

    async def _entry_vectors(self, entry: dict, texts: list[str]) -> list[list[float]] | None:
        size, overlap = self._chunk_params()
        model = self.vectors.model_of(self.cfg)
        cache_key = VEC_PREFIX + str(entry.get("id") or "")
        cached = await self.sdk.storage.aget(cache_key, None)
        if (
            isinstance(cached, dict)
            and cached.get("model") == model
            and cached.get("size") == size
            and cached.get("overlap") == overlap
            and len(cached.get("vecs") or []) == len(texts)
        ):
            return cached["vecs"]
        vecs = self.vectors.embed(texts, self.cfg)
        if vecs is None or len(vecs) != len(texts):
            return None
        await self.sdk.storage.aset(cache_key, {"model": model, "size": size, "overlap": overlap, "vecs": vecs})
        return vecs

    async def _semantic_search(self, query: str, top_k: int, viewer: str | None = None) -> list[dict] | None:
        if not getattr(self.cfg, "embedding_enabled", False) or not self.vectors.available(self.cfg):
            return None
        qvecs = self.vectors.embed([str(query or "")], self.cfg)
        if not qvecs:
            return None
        qvec = qvecs[0]
        scored: list[tuple[float, dict, str]] = []
        stored = await self._load()
        for entry in stored.values():
            if not self._visible(entry, viewer):
                continue
            texts = self.chunk(entry.get("content", ""))
            if not texts:
                continue
            vecs = await self._entry_vectors(entry, texts)
            if vecs is None:
                return None
            best_vec, best_text = max(
                ((v, t) for v, t in zip(vecs, texts)),
                key=lambda pair: self.vectors.cosine(qvec, pair[0]),
            )
            scored.append((self.vectors.cosine(qvec, best_vec), entry, best_text))
        scored.sort(key=lambda item: -item[0])
        results = []
        for score, entry, best_text in scored[: max(1, int(top_k or 0))]:
            if score < SEMANTIC_MIN_SCORE:
                continue
            results.append(
                {
                    "id": entry["id"],
                    "title": entry.get("title", ""),
                    "source": entry.get("source", ""),
                    "snippet": utils.truncate(best_text, 500),
                    "score": round(float(score), 4),
                }
            )
        return results

    async def search(self, query: str, top_k: int = 2, viewer: str | None = None, *, read_only: bool = False) -> list[dict]:
        """检索知识库。viewer=None 全量（面板）；给 chat_key 则全局条目 + 该会话/平台私有条目。"""
        tokens = _tokenize(query)
        if not tokens:
            return []
        semantic = None if read_only else await self._semantic_search(query, top_k, viewer)
        if semantic is not None:
            return semantic
        scored = []
        for chunk in await self._chunks(viewer, external=not read_only):
            chunk_tokens = _tokenize(chunk["text"])
            if not chunk_tokens:
                continue
            bag: dict[str, int] = {}
            for token in chunk_tokens:
                bag[token] = bag.get(token, 0) + 1
            score = sum(bag.get(token, 0) for token in tokens)
            if score >= 2:
                scored.append((score, chunk))
        scored.sort(key=lambda pair: -pair[0])
        results = []
        for score, chunk in scored[: max(1, int(top_k or 0))]:
            entry = chunk["entry"]
            results.append(
                {
                    "id": entry["id"],
                    "title": entry.get("title", ""),
                    "source": entry.get("source", ""),
                    "snippet": utils.truncate(chunk["text"], 500),
                    "score": score,
                }
            )
        return results

    async def stats(self) -> dict:
        entries = await self._load()
        chunks = sum(len(self.chunk(e.get("content", ""))) for e in entries.values())
        return {"entries": len(entries), "chunks": chunks}

    async def export(self) -> list[dict]:
        return await self.list()

    async def import_entries(self, items: list) -> int:
        added = 0
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            content = str(item.get("content") or "")
            if not title or not content.strip():
                continue
            await self.add(
                title,
                content,
                source=str(item.get("source") or ""),
                triggers=item.get("triggers"),
                priority=int(item.get("priority") or 0),
                cooldown_min=int(item["cooldown_min"]) if item.get("cooldown_min") is not None else None,
                owner=str(item.get("owner") or ""),
            )
            added += 1
        return added
