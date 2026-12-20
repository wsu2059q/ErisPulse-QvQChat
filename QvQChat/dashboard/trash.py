"""删除回收站与撤销恢复。"""

from __future__ import annotations

import secrets
import time
from typing import Any

TRASH_PREFIX = "QvQChat:trash:"
TRASH_TTL = 600.0


class TrashStore:
    """删除前暂存（KV 存储）：put 返回撤销 token，pop 取出并核销（过期视作无效）。"""

    def __init__(self, sdk: Any):
        self.sdk = sdk

    async def put(self, kind: str, payload) -> str:
        token = secrets.token_urlsafe(9)
        try:
            await self.sdk.storage.aset(TRASH_PREFIX + token, {"kind": kind, "payload": payload, "ts": time.time()})
        except Exception:
            pass
        return token

    async def pop(self, token: str):
        key = TRASH_PREFIX + str(token or "")
        entry = None
        try:
            entry = await self.sdk.storage.aget(key, None)
            await self.sdk.storage.adelete(key)
        except Exception:
            entry = None
        if not isinstance(entry, dict):
            return None
        if time.time() - float(entry.get("ts") or 0) > TRASH_TTL:
            return None
        return entry

    async def list(self, retention_days: int) -> list[dict]:
        """回收站浏览：kind/摘要/剩余秒（展示口径按 trash_retention_days）。"""
        now = time.time()
        out = []
        keys = [k for k in await self.sdk.storage.aget_all_keys() if isinstance(k, str) and k.startswith(TRASH_PREFIX)]
        entries = await self.sdk.storage.aget_multi(keys) if keys else {}
        for key, entry in entries.items():
            if not isinstance(entry, dict):
                continue
            ts = float(entry.get("ts") or 0)
            payload = entry.get("payload")
            summary = ""
            if isinstance(payload, dict):
                summary = str(payload.get("chat_key") or payload.get("name") or payload.get("title") or "")
                if payload.get("entries") is not None:
                    summary += f" ({len(payload['entries'])} entries)"
                if payload.get("items") is not None:
                    summary += f" ({len(payload['items'])} items)"
            out.append(
                {
                    "token": key[len(TRASH_PREFIX) :],
                    "kind": str(entry.get("kind") or ""),
                    "summary": summary or "-",
                    "ts": ts,
                    "expires_in": max(0, int(ts + retention_days * 86400 - now)) if retention_days else -1,
                }
            )
        out.sort(key=lambda item: -item["ts"])
        return out[:200]


def build_restore_registry(main) -> dict:
    """kind -> restore(payload)。还原实现挂在 main 的各服务上；"""

    async def _restore_session(payload):
        from ..conversation.service import CONV_PREFIX

        chat_key = str(payload.get("chat_key") or "")
        repository = getattr(getattr(main, "conversations", None), "repository", None)
        state = payload.get("state")
        if repository is not None:
            await repository.adopt_state(chat_key, state if isinstance(state, dict) else {})
            return
        await main.sdk.storage.aset(CONV_PREFIX + chat_key, state)

    async def _restore_skill(payload):
        await main.skills.save_skill(
            str(payload.get("name") or ""), str(payload.get("description") or ""), str(payload.get("body") or "")
        )

    async def _restore_kb(payload):
        await main.knowledge.restore_entry(dict(payload))

    async def _restore_kb_batch(payload):
        for kb_entry in payload.get("entries") or []:
            await _restore_kb(kb_entry)

    async def _restore_skill_batch(payload):
        for sk in payload.get("items") or []:
            await _restore_skill(sk)

    return {
        "session": _restore_session,
        "skill": _restore_skill,
        "persona": lambda payload: main.personas.save(dict(payload)),
        "provider": lambda payload: main.pool.save_provider(dict(payload)),
        "kb": _restore_kb,
        "binding": lambda payload: main.personas.bind(
            str(payload.get("chat_key") or ""), str(payload.get("persona") or "") or None
        ),
        "kb_batch": _restore_kb_batch,
        "skill_batch": _restore_skill_batch,
    }
