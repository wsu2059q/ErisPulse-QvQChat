"""会话仓库：状态、索引、元数据、上下文与身份迁移。"""

from __future__ import annotations

import asyncio
from copy import deepcopy
import base64 as _base64
import functools
import json as _json
import re as _re

from ..shared import texts, utils
from ..shared.constants import (
    CONV_META_PREFIX,
    SESSION_META_MULTI_CHUNK,
    SESSION_META_PREVIEW_CHARS,
)

CONV_PREFIX = "QvQChat:conv:"
ROUTES_KEY = "QvQChat:routes"
IDENTITY_MAP_KEY = "QvQChat:identity_map"
CONV_INDEX_KEY = "QvQChat:conv_index"
USER_SEEN_PREFIX = "QvQChat:user_seen:"
USER_SEEN_MAX = 20

DASHBOARD_PLATFORM = "dashboard"
LOW_TOKEN_CONTENT_CHARS = 300


def _translation_values(key: str) -> tuple[str, ...]:
    table = texts.STRINGS.get(key, {})
    return tuple(str(value) for value in table.values() if value)


SEED_BOT_PREFIXES = tuple(f"[{value}] " for value in _translation_values("seed_bot_note"))
SEED_HEADER_PREFIXES = tuple(f"{value}\n" for value in _translation_values("seed_history_header"))

__all__ = [
    "CONV_PREFIX",
    "CONV_INDEX_KEY",
    "CONV_META_PREFIX",
    "ROUTES_KEY",
    "IDENTITY_MAP_KEY",
    "USER_SEEN_PREFIX",
    "USER_SEEN_MAX",
    "DASHBOARD_PLATFORM",
    "LOW_TOKEN_CONTENT_CHARS",
    "SEED_BOT_PREFIXES",
    "SEED_HEADER_PREFIXES",
    "SessionRepository",
    "SessionIndex",
    "session_write",
    "make_chat_key",
    "parse_chat_key",
    "strip_isolation",
    "strip_account",
    "account_of",
]


def make_chat_key(platform: str, detail_type: str, target_id: str) -> str:
    return f"{platform}:{detail_type}:{target_id}"


def parse_chat_key(chat_key: str) -> tuple[str, str, str]:
    parts = chat_key.split(":", 2)
    if len(parts) != 3:
        return ("", "", "")
    return (parts[0], parts[1], parts[2])


_ISOLATION_RE = _re.compile(r"^([^:]+):group:([^:]+):u[^:]+$")


def strip_isolation(chat_key: str) -> str:
    """仅对形如 platform:group:<群>:u<成员> 的隔离 key 剥离成员后缀"""
    m = _ISOLATION_RE.match(chat_key or "")
    return f"{m.group(1)}:group:{m.group(2)}" if m else (chat_key or "")


def strip_account(chat_key: str) -> str:
    """剥离账户隔离后缀（platform:group:123@bot_a → platform:group:123）。"""
    text = str(chat_key or "")
    return text.rsplit("@", 1)[0] if "@" in text.rsplit(":", 2)[-1] else text


def account_of(chat_key: str) -> str:
    """取账户隔离后缀（无则空串）。"""
    text = str(chat_key or "")
    tail = text.rsplit(":", 2)[-1]
    return tail.rsplit("@", 1)[1] if "@" in tail else ""


class _TaskLock:
    __slots__ = ("_lock", "_owner", "_depth")

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._owner: object | None = None
        self._depth = 0

    async def __aenter__(self) -> None:
        task = asyncio.current_task()
        if self._owner is not task:
            await self._lock.acquire()
            self._owner = task
        self._depth += 1

    async def __aexit__(self, *_exc) -> None:
        self._depth -= 1
        if self._depth == 0:
            self._owner = None
            self._lock.release()


def session_write(fn):
    """会话状态写入串行化：按首参 chat_key 持可重入锁，覆盖整个读-改-写。"""

    @functools.wraps(fn)
    async def wrapper(self, *args, **kwargs):
        key = args[0] if args else kwargs.get("chat_key")
        holder = getattr(self, "repository", None)
        async with (holder if holder is not None else self).write_lock(key):
            return await fn(self, *args, **kwargs)

    return wrapper


class SessionRepository:
    """存储半区：_state/_save/索引/contexts/append/倒排/路由/身份迁移。"""

    def __init__(self, svc):
        self.svc = svc
        self._index_ready = False
        self._write_locks: dict[str, _TaskLock] = {}
        self._identity_cache: dict | None = None
        self._routes_cache: dict | None = None
        self.index = SessionIndex(self)

    def write_lock(self, chat_key) -> _TaskLock:
        key = str(chat_key or "")
        lock = self._write_locks.get(key)
        if lock is None:
            if len(self._write_locks) > 1024:
                for stale in [k for k, item in self._write_locks.items() if item._depth == 0]:
                    self._write_locks.pop(stale, None)
            lock = self._write_locks[key] = _TaskLock()
        return lock

    @property
    def sdk(self):
        return self.svc.sdk

    @property
    def main(self):
        return self.svc.main

    @property
    def config(self):
        return self.svc.config

    async def _state(self, chat_key: str) -> dict:
        return self._normalize_state(await self.sdk.storage.aget(CONV_PREFIX + chat_key, None))

    @staticmethod
    def _normalize_state(raw) -> dict:
        state = deepcopy(raw) if isinstance(raw, dict) else {}
        contexts = state.get("contexts")
        if not isinstance(contexts, list):
            contexts = []
        cleaned: list = []
        for entry in contexts:
            if not isinstance(entry, dict):
                cleaned.append(entry)
                continue
            content = entry.get("content")
            if isinstance(content, str):
                for prefix in SEED_HEADER_PREFIXES:
                    if content.startswith(prefix):
                        content = content[len(prefix) :]
                        break
                if entry.get("role") == "assistant":
                    for prefix in SEED_BOT_PREFIXES:
                        if content.startswith(prefix):
                            content = content[len(prefix) :]
                            break
                entry["content"] = content
            if (
                entry.get("role") in ("user", "assistant")
                and isinstance(entry.get("content"), str)
                and not entry["content"].strip()
                and not entry.get("rounds")
                and not entry.get("trace")
            ):
                continue
            cleaned.append(entry)
        state["contexts"] = cleaned
        if not isinstance(state.get("facts"), list):
            state["facts"] = []
        state.setdefault("persona", None)
        state.setdefault("updated", 0.0)
        return state

    @staticmethod
    def build_meta(chat_key: str, state: dict) -> dict:
        """从会话状态提取列表用轻量元数据（与会话 blob 同步落盘）。

        :param chat_key: [str] 会话键
        :param state: [dict] 会话状态（contexts 需已是落盘形态）
        :return: [dict] 元数据：updated/pinned/archived/manual/listen_off/name/group_name/user_name/
                 platform/detail_type/target_id/turns/preview/persona/members/ui
        """
        platform, detail_type, target_id = parse_chat_key(chat_key)
        preview = ""
        for entry in reversed(state.get("contexts") or []):
            content = entry.get("content") if isinstance(entry, dict) else None
            if content:
                preview = utils.truncate(utils.content_text(content), SESSION_META_PREVIEW_CHARS)
                break
        members = state.get("members")
        return {
            "updated": float(state.get("updated") or 0.0),
            "pinned": bool(state.get("pinned")),
            "archived": bool(state.get("archived")),
            "manual": bool(state.get("manual")),
            "listen_off": bool(state.get("listen_off")),
            "name": str(state.get("name") or "")
            or str(state.get("group_name") or "")
            or str(state.get("user_name") or ""),
            "group_name": str(state.get("group_name") or ""),
            "user_name": str(state.get("user_name") or ""),
            "platform": platform,
            "detail_type": detail_type,
            "target_id": target_id,
            "turns": len(state.get("contexts") or []),
            "preview": preview,
            "persona": state.get("persona"),
            "members": members if isinstance(members, list) and members else ["*"],
            "ui": state.get("ui") if isinstance(state.get("ui"), dict) else {},
        }

    async def _persist_meta(self, chat_key: str, state: dict) -> None:
        """把元数据写入独立键并同步进程内索引（与会话 blob 同一保存路径调用）。"""
        meta = self.build_meta(chat_key, state)
        await self.sdk.storage.aset(CONV_META_PREFIX + chat_key, meta)
        self.index.record(chat_key, meta)
        execution = getattr(self.main, "execution", None)
        if execution is not None:
            await execution.emit("session.changed", "", {"chat_key": chat_key})

    async def drop_meta(self, chat_key: str) -> None:
        """删除会话时同步移除其元数据键与索引缓存。

        :param chat_key: [str] 会话键
        """
        await self.sdk.storage.adelete(CONV_META_PREFIX + chat_key)
        self.index.remove(chat_key)
        execution = getattr(self.main, "execution", None)
        if execution is not None:
            await execution.emit("session.changed", "", {"chat_key": chat_key, "removed": True})

    @session_write
    async def adopt_state(self, chat_key: str, state: dict) -> None:
        """把一份完整的会话状态原样落库，并像常规写盘一样维护元数据与索引

        用于回收站恢复与数据导入等绕过逐条追加的写入来源；不裁剪、不归一化、不改动 updated，
        保证存档往返保真。

        :param chat_key: [str] 会话键
        :param state: [dict] 完整会话状态；不是非空字典时不做任何事
        """
        if not isinstance(state, dict) or not state:
            return
        await self.sdk.storage.aset(CONV_PREFIX + chat_key, state)
        await self._persist_meta(chat_key, state)
        await self._index_add(chat_key)

    async def _save(self, chat_key: str, state: dict) -> None:
        state["updated"] = utils.now_ts()
        limit = max(2, int(getattr(self.config, "context_limit", 30))) * 2
        state["contexts"] = state["contexts"][-limit:]
        await self.sdk.storage.aset(CONV_PREFIX + chat_key, state)
        await self._persist_meta(chat_key, state)
        await self._index_add(chat_key)

    async def _save_no_touch(self, chat_key: str, state: dict) -> None:
        limit = max(2, int(getattr(self.config, "context_limit", 30))) * 2
        state["contexts"] = state["contexts"][-limit:]
        await self.sdk.storage.aset(CONV_PREFIX + chat_key, state)
        await self._persist_meta(chat_key, state)
        await self._index_add(chat_key)

    async def _index_add(self, chat_key: str) -> None:
        index = await self.a_index_load()
        if index is None:
            index = await self.rebuild_index()
        if chat_key in index:
            return
        await self.a_index_save(index + [chat_key])

    async def _index_remove(self, chat_key: str) -> None:
        index = await self.a_index_load()
        if index is None or chat_key not in index:
            return
        await self.a_index_save([k for k in index if k != chat_key])

    async def rebuild_index(self) -> list[str]:
        """全量对账：keys() 扫描 vs 索引差集修复（首访一次；索引缺失/失同步时自愈）。"""
        scanned = sorted(
            key[len(CONV_PREFIX) :]
            for key in await self.sdk.storage.aget_all_keys()
            if isinstance(key, str) and key.startswith(CONV_PREFIX)
        )
        index = await self.a_index_load()
        known = list(index) if index is not None else []
        if index is None:
            self.main.logger.debug("conv_index missing/corrupt, rebuilding from storage scan")
        elif sorted(known) != scanned:
            self.main.logger.debug(f"conv_index out of sync (index={len(known)}, storage={len(scanned)}), repairing")
        else:
            self._index_ready = True
            return known
        await self.a_index_save(scanned)
        self._index_ready = True
        return scanned

    async def _session_keys(self) -> list[str]:
        if not self._index_ready:
            await self.rebuild_index()
        index = await self.a_index_load()
        if index is not None:
            return index
        self.main.logger.debug("conv_index unreadable, falling back to storage scan")
        scanned = sorted(
            key[len(CONV_PREFIX) :]
            for key in await self.sdk.storage.aget_all_keys()
            if isinstance(key, str) and key.startswith(CONV_PREFIX)
        )
        await self.a_index_save(scanned)
        return scanned

    async def a_index_load(self) -> list[str] | None:
        data = await self.sdk.storage.aget(CONV_INDEX_KEY, None)
        if not isinstance(data, list):
            return None
        return [str(k) for k in data if isinstance(k, str) and k]

    async def a_index_save(self, keys: list[str]) -> None:
        await self.sdk.storage.aset(CONV_INDEX_KEY, keys)

    async def a_index_add(self, chat_key: str) -> None:
        """a_save 路径的索引维护（去重）；索引缺失时以单键索引落盘（首次会话场景）。"""
        index = await self.a_index_load()
        if index is None:
            index = [chat_key]
        elif chat_key not in index:
            index = index + [chat_key]
        else:
            return
        await self.a_index_save(index)

    async def a_index_remove(self, chat_key: str) -> None:
        index = await self.a_index_load()
        if index is None or chat_key not in index:
            return
        await self.a_index_save([k for k in index if k != chat_key])

    async def a_session_keys(self) -> list[str]:
        """list_sessions 专用：索引优先；首访全量对账一次；索引缺失/损坏回退"""
        index = await self.a_index_load()
        if index is not None and self._index_ready:
            return index
        scanned = sorted(
            key[len(CONV_PREFIX) :]
            for key in await self.sdk.storage.aget_all_keys()
            if isinstance(key, str) and key.startswith(CONV_PREFIX)
        )
        if index is None or sorted(index) != scanned:
            await self.a_index_save(scanned)
            self._index_ready = True
            return scanned
        self._index_ready = True
        return index

    async def a_state(self, chat_key: str) -> dict | None:
        raw = await self.sdk.storage.aget(CONV_PREFIX + chat_key, None)
        return self._normalize_state(raw) if isinstance(raw, dict) else None

    async def a_user_seen(self, uid: str) -> list[dict] | None:
        """读倒排（异步）；损坏/缺失返回 None（调用方回退全表扫描）。"""
        data = await self.sdk.storage.aget(USER_SEEN_PREFIX + uid, None)
        if not isinstance(data, list):
            return None
        return [
            item
            for item in data
            if isinstance(item, dict) and isinstance(item.get("chat_key"), str) and item["chat_key"]
        ]

    async def get_contexts(self, chat_key: str) -> list:
        return list((await self._state(chat_key))["contexts"])

    @session_write
    async def replace_contexts(self, chat_key: str, contexts: list) -> None:
        state = await self._state(chat_key)
        state["contexts"] = list(contexts)
        await self._save(chat_key, state)

    @session_write
    async def seed_contexts(self, chat_key: str, seed: list) -> list:
        state = await self._state(chat_key)
        if state["contexts"]:
            return list(state["contexts"])
        state["contexts"] = list(seed)
        await self._save(chat_key, state)
        return list(seed)

    @session_write
    async def append(
        self,
        chat_key: str,
        role: str,
        content,
        trace: list | None = None,
        rounds: list | None = None,
        meta: dict | None = None,
    ) -> None:
        state = await self._state(chat_key)
        entry: dict = {"role": role, "content": content, "ts": utils.now_ts()}
        if meta:
            entry["meta"] = dict(meta)
        if trace and not rounds:
            entry["trace"] = list(trace)
        if rounds:
            if not getattr(self.config, "persist_thinking", True):
                rounds = [
                    {k: v for k, v in r.items() if k in ("text", "tools")} if isinstance(r, dict) else r for r in rounds
                ]
            entry["rounds"] = list(rounds)
            if bool(getattr(self.config, "log_debug", False)):
                logger = getattr(self.main, "logger", None)
                if logger is not None:
                    shape = [
                        {
                            "len": len(r.get("text") or ""),
                            "tools": len(r.get("tools") or []),
                            "think": len(r.get("think") or ""),
                        }
                        for r in rounds
                        if isinstance(r, dict)
                    ]
                    logger.debug(
                        f"persist assistant ({chat_key}): rounds={shape} trace={'dropped' if trace else 'n/a'}"
                    )
        state["contexts"].append(entry)
        await self._save(chat_key, state)

    @session_write
    async def append_user(
        self,
        chat_key: str,
        content,
        sender_id: str = "",
        sender_name: str = "",
        sender_is_bot: bool = False,
    ) -> None:

        state = await self._state(chat_key)
        entry: dict = {"role": "user", "content": content, "ts": utils.now_ts()}
        if sender_id:
            entry["sender"] = sender_id
        if sender_name:
            entry["sender_name"] = str(sender_name)
        if sender_is_bot:
            entry["sender_is_bot"] = True
        state["contexts"].append(entry)
        state["turns"] = int(state.get("turns") or 0) + 1
        await self._save(chat_key, state)
        if sender_id:
            await self._user_seen_record(sender_id, chat_key, self.svc._text_of(content))

    @session_write
    async def pop_last_exchange(self, chat_key: str) -> str:
        """F2 重新生成：弹出末尾的 assistant 与其前一条 user 消息，返回该 user 文本。"""
        state = await self._state(chat_key)
        contexts = state["contexts"]
        if not contexts or contexts[-1].get("role") != "assistant":
            return ""
        contexts.pop()
        text = ""
        if contexts and contexts[-1].get("role") == "user":
            text = self.svc._text_of(contexts[-1].get("content"))
            contexts.pop()
        await self._save(chat_key, state)
        return text

    @session_write
    async def pop_last_user_if(self, chat_key: str, text: str) -> bool:
        """末条上下文为内容匹配的 user 消息时弹出并保存（悬空恢复防重复；仅动末条）。"""
        state = await self._state(chat_key)
        contexts = state["contexts"]
        if not contexts:
            return False
        entry = contexts[-1]
        if not isinstance(entry, dict) or entry.get("role") != "user":
            return False
        if self.svc._text_of(entry.get("content")) != str(text or ""):
            return False
        contexts.pop()
        await self._save(chat_key, state)
        return True

    async def _user_seen_record(self, uid: str, chat_key: str, head: str) -> None:
        if ":group:" not in chat_key:
            return
        seen = await self.a_user_seen(uid) or []
        rest = [item for item in seen if item.get("chat_key") != chat_key]
        from ..runtime.execution import ExecutionRuntime
        scope = ExecutionRuntime.current()
        platform = scope.run.request.meta.get("source_platform") if scope is not None else parse_chat_key(chat_key)[0]
        entry = {"chat_key": chat_key, "platform": platform, "ts": utils.now_ts(), "head": utils.truncate(str(head or ""), 60)}
        await self.sdk.storage.aset(USER_SEEN_PREFIX + uid, ([entry] + rest)[:USER_SEEN_MAX])

    async def record_user_reply(self, uid: str, chat_key: str, reply: str) -> None:
        """为已记录的群聊发言补充该回合的助手线索。"""
        from ..runtime.execution import ExecutionRuntime
        from ..shared.constants import CONTEXT_REPLY_CHARS
        scope = ExecutionRuntime.current()
        if not uid or ":group:" not in chat_key or scope is None or not scope.run.request.meta.get("inbound"):
            return
        seen = await self.a_user_seen(uid) or []
        for row in seen:
            if row.get("chat_key") == chat_key and row.get("platform") == scope.run.request.meta.get("source_platform"):
                row["reply_head"] = utils.truncate(reply, CONTEXT_REPLY_CHARS)
                row["ts"] = utils.now_ts()
        await self.sdk.storage.aset(USER_SEEN_PREFIX + uid, seen)

    @session_write
    async def reset(self, chat_key: str) -> None:
        state = await self._state(chat_key)
        state["contexts"] = []
        state["summary"] = ""
        state["facts"] = []
        state["turns"] = 0
        state["compacted_at_turn"] = 0
        await self._save(chat_key, state)

    @session_write
    async def edit_message(self, chat_key: str, index: int, content: str, attachments: list | None = None) -> bool:
        contexts = await self.get_contexts(chat_key)
        if not (0 <= index < len(contexts)):
            return False
        entry = contexts[index]
        if isinstance(attachments, list):
            entry["content"] = self.svc.rebuild_user_content(content, attachments, chat_key)
        elif isinstance(entry.get("content"), list):
            kept = [p for p in entry["content"] if isinstance(p, dict) and p.get("type") != "text"]
            merged = ([{"type": "text", "text": content}] + kept) if content else kept
            entry["content"] = merged or content
        else:
            entry["content"] = content
        await self.replace_contexts(chat_key, contexts)
        return True

    @session_write
    async def delete_message(self, chat_key: str, index: int) -> bool:
        contexts = await self.get_contexts(chat_key)
        if not (0 <= index < len(contexts)):
            return False
        contexts.pop(index)
        await self.replace_contexts(chat_key, contexts)
        return True

    @session_write
    async def rewind_to(self, chat_key: str, index: int) -> tuple[bool, str]:
        """回滚到第 index 条之前（删除该条及其之后所有消息）。"""
        contexts = await self.get_contexts(chat_key)
        if not (0 <= index < len(contexts)):
            return (False, "")
        text = self.svc._text_of(contexts[index].get("content"))
        await self.replace_contexts(chat_key, contexts[:index])
        return (True, text)

    @session_write
    async def trim_overflow(self, chat_key: str, keep: int) -> list:
        state = await self._state(chat_key)
        contexts = state["contexts"]
        if len(contexts) <= keep:
            return []
        removed = contexts[: len(contexts) - keep]
        state["contexts"] = contexts[-keep:]
        await self._save(chat_key, state)
        return removed

    @session_write
    async def set_persona(self, chat_key: str, persona_id: str | None) -> None:
        state = await self._state(chat_key)
        state["persona"] = persona_id
        await self._save_no_touch(chat_key, state)

    async def persona_of(self, chat_key: str) -> str | None:
        return (await self._state(chat_key))["persona"]

    @session_write
    async def set_name(self, chat_key: str, name: str) -> str:
        """F2 会话手动改名（空串清除自定义名，回落显示规则）。"""
        state = await self._state(chat_key)
        state["name"] = str(name or "")
        await self._save_no_touch(chat_key, state)
        return state["name"]

    @session_write
    async def set_flags(
        self, chat_key: str, flags: dict | None = None, pinned: bool | None = None, archived: bool | None = None
    ) -> None:
        """置会话标记。兼容旧签名（pinned/archived 关键字）；起支持任意布尔标记 dict"""
        state = await self._state(chat_key)
        if pinned is not None:
            state["pinned"] = bool(pinned)
        if archived is not None:
            state["archived"] = bool(archived)
        if flags:
            for name, value in flags.items():
                state[str(name)] = bool(value)
        await self._save_no_touch(chat_key, state)

    async def get_flag(self, chat_key: str, name: str) -> bool:
        """读会话布尔标记（缺省 False），与 set_flags 的 dict 形态配对。"""
        return bool((await self._state(chat_key)).get(name))

    @session_write
    async def set_trigger(self, chat_key: str, mode: str) -> None:
        """会话级触发规则覆盖（all 视为未覆盖，删除覆盖回退全局）。"""
        state = await self._state(chat_key)
        mode = str(mode or "").strip().lower()
        if mode in ("", "all"):
            state.pop("trigger_mode", None)
        elif mode in ("at_only", "lurk", "off"):
            state["trigger_mode"] = mode
        await self._save_no_touch(chat_key, state)

    async def trigger_mode_of(self, chat_key: str) -> str:
        """会话触发规则覆盖值（"" 表示未覆盖，跟随全局）；设置弹窗存于 ui。"""
        ui = (await self._state(chat_key)).get("ui")
        if isinstance(ui, dict):
            mode = str(ui.get("trigger_mode") or "").strip().lower()
            if mode in ("at_only", "lurk", "off", "all"):
                return "" if mode == "all" else mode
        return str((await self._state(chat_key)).get("trigger_mode") or "")

    async def routes(self) -> dict:
        if self._routes_cache is None:
            data = await self.sdk.storage.aget(ROUTES_KEY, {})
            self._routes_cache = (
                {k: str(v) for k, v in data.items() if isinstance(k, str) and v} if isinstance(data, dict) else {}
            )
        return dict(self._routes_cache)

    async def save_routes(self, routes: dict) -> None:
        cleaned = {str(k): str(v) for k, v in (routes or {}).items() if v}
        await self.sdk.storage.aset(ROUTES_KEY, cleaned)
        self._routes_cache = dict(cleaned)

    async def resolve_route(self, chat_key: str) -> str:
        """消息来源 key → 目标会话 key；群隔离 key 先精确匹配再回落到群 base key"""
        routes = await self.routes()
        if not routes:
            return ""
        if chat_key in routes:
            return routes[chat_key]
        base = strip_isolation(chat_key)
        if base != chat_key:
            return routes.get(base, "")
        return ""

    async def identity_map(self) -> dict:
        if self._identity_cache is None:
            data = await self.sdk.storage.aget(IDENTITY_MAP_KEY, {})
            self._identity_cache = (
                {k: str(v) for k, v in data.items() if isinstance(k, str) and v} if isinstance(data, dict) else {}
            )
        return dict(self._identity_cache)

    async def set_identity(self, source: str, target: str) -> None:
        """绑定身份映射：source 键的事件此后按 target 会话处理。"""
        source, target = str(source or "").strip(), str(target or "").strip()
        if not source or not target or source == target:
            return
        mapping = await self.identity_map()
        mapping[source] = target
        await self.sdk.storage.aset(IDENTITY_MAP_KEY, mapping)
        self._identity_cache = dict(mapping)

    async def remove_identity(self, source: str) -> bool:
        mapping = await self.identity_map()
        if str(source or "") in mapping:
            mapping.pop(str(source), None)
            await self.sdk.storage.aset(IDENTITY_MAP_KEY, mapping)
            return True
        return False

    async def resolve_identity(self, chat_key: str) -> str:
        """跟随身份映射（含链式，环安全）：返回最终会话键；无映射原样返回。"""
        seen = set()
        current = str(chat_key or "")
        while current not in seen:
            seen.add(current)
            nxt = (await self.identity_map()).get(current, "")
            if not nxt or nxt == current:
                break
            current = nxt
        return current

    async def migrate_identity(self, source: str, target: str, mode: str = "alias") -> dict:
        """身份迁移：把 source 的对话身份并入 target，支持三种模式。"""
        source, target = str(source or "").strip(), str(target or "").strip()
        mode = str(mode or "alias").strip().lower()
        if not source or not target or source == target:
            return {"ok": False, "error": "source/target 必填且不能相同"}
        if mode not in ("alias", "merge", "overwrite"):
            return {"ok": False, "error": f"未知模式：{mode}"}

        summary: dict = {"ok": True, "mode": mode, "contexts": 0, "facts": 0, "memories": 0, "backup": ""}
        src_state = await self._state(source)
        tgt_state = await self._state(target)

        if mode in ("merge", "overwrite"):
            if mode == "overwrite":
                import secrets as _secrets

                token = _secrets.token_urlsafe(9)
                await self.sdk.storage.aset(
                    "QvQChat:trash:" + token,
                    {"kind": "session", "payload": {"chat_key": target, "state": tgt_state}, "ts": utils.now_ts()},
                )
                summary["backup"] = token
                tgt_state["contexts"] = [e for e in (src_state.get("contexts") or []) if isinstance(e, dict)]
                tgt_state["facts"] = [str(f) for f in (src_state.get("facts") or [])]
                summary["contexts"] = len(tgt_state["contexts"])
                summary["facts"] = len(tgt_state["facts"])
            else:
                seen_ctx = set()
                merged_ctx: list = []
                for entry in (tgt_state.get("contexts") or []) + (src_state.get("contexts") or []):
                    if not isinstance(entry, dict):
                        continue
                    key = (entry.get("role"), str(entry.get("content") or ""))
                    if key in seen_ctx:
                        continue
                    seen_ctx.add(key)
                    merged_ctx.append(entry)
                merged_ctx.sort(key=lambda e: float(e.get("ts") or 0))
                tgt_state["contexts"] = merged_ctx
                summary["contexts"] = len(merged_ctx)

                facts_max = int(getattr(self.config, "facts_max", 100) or 100)
                seen_f: set[str] = set()
                merged_facts: list[str] = []
                for fact in (tgt_state.get("facts") or []) + (src_state.get("facts") or []):
                    text = str(fact).strip()
                    if not text or text in seen_f:
                        continue
                    seen_f.add(text)
                    merged_facts.append(text)
                tgt_state["facts"] = merged_facts[-facts_max:]
                summary["facts"] = len(tgt_state["facts"])

            mem = getattr(self.main, "memory", None)
            if mem is not None:
                tgt_entries = list(await mem.entries(target))
                seen_n = {mem._normalized(e.get("content", "")) for e in tgt_entries}
                merged_m = list(tgt_entries)
                for entry in await mem.entries(source):
                    normalized = mem._normalized(entry.get("content", ""))
                    if not normalized or normalized in seen_n:
                        continue
                    seen_n.add(normalized)
                    merged_m.append(dict(entry))
                merged_m.sort(key=lambda e: e.get("ts", 0))
                max_items = int(getattr(self.config, "memory_max", 200) or 200)
                if len(merged_m) > max_items:
                    merged_m = merged_m[-max_items:]
                await mem._save(target, merged_m)
                summary["memories"] = len(merged_m)
            await self._save_no_touch(target, tgt_state)

        await self.set_identity(source, target)
        return summary


class SessionIndex:
    """会话元数据索引：进程内缓存 + `QvQChat:conv_meta:*` 键，支撑零会话 blob 的计数与列表。

    {!--< internal-use >!--}
    首次访问经 conv_index 对账取得会话键全集，再分片批量读取既有元数据；
    无元数据的会话键（遗留数据）按行惰性回填。写入方为 SessionRepository._persist_meta。
    """

    def __init__(self, repo: "SessionRepository"):
        self._repo = repo
        self._keys: list[str] = []
        self._rows: dict[str, dict] = {}
        self._loaded = False
        self._removed_at: float = 0.0

    def record(self, chat_key: str, meta: dict) -> None:
        """写入路径回调：同步缓存（未加载时仅落盘，缓存留给下次 ensure）。"""
        if not self._loaded:
            return
        if chat_key not in self._rows and chat_key not in self._keys:
            self._keys.append(chat_key)
        self._rows[chat_key] = meta

    def remove(self, chat_key: str) -> None:
        """删除路径回调：从缓存移除该会话，并记录删除时刻供变更检测。"""
        self._rows.pop(chat_key, None)
        if chat_key in self._keys:
            self._keys.remove(chat_key)
        self._removed_at = max(self._removed_at, utils.now_ts())

    def invalidate(self) -> None:
        """丢弃缓存，下次访问重新对账加载。"""
        self._loaded = False
        self._keys = []
        self._rows = {}

    async def _ensure(self) -> None:
        if self._loaded:
            return
        self._keys = list(dict.fromkeys(await self._repo.a_session_keys()))
        storage = self._repo.sdk.storage
        meta_keys = [
            key for key in await storage.aget_all_keys() if isinstance(key, str) and key.startswith(CONV_META_PREFIX)
        ]
        rows: dict[str, dict] = {}
        for start in range(0, len(meta_keys), SESSION_META_MULTI_CHUNK):
            chunk = await storage.aget_multi(meta_keys[start : start + SESSION_META_MULTI_CHUNK])
            for key, meta in chunk.items():
                if isinstance(meta, dict):
                    rows[key[len(CONV_META_PREFIX) :]] = meta
        self._rows = rows
        self._loaded = True

    async def _backfill(self, chat_key: str) -> dict | None:
        """遗留会话回填：读会话 blob 建元数据并落盘；blob 已不存在时清理索引。"""
        state = await self._repo.a_state(chat_key)
        if state is None:
            self.remove(chat_key)
            await self._repo.a_index_remove(chat_key)
            return None
        meta = self._repo.build_meta(chat_key, state)
        await self._repo.sdk.storage.aset(CONV_META_PREFIX + chat_key, meta)
        self.record(chat_key, meta)
        return meta

    async def _backfill_many(self, chat_keys: list[str]) -> None:
        """批量回填遗留会话：分片批量读 blob、写元数据；blob 已不存在时清理索引。"""
        storage = self._repo.sdk.storage
        removed: list[str] = []
        for start in range(0, len(chat_keys), SESSION_META_MULTI_CHUNK):
            chunk = chat_keys[start : start + SESSION_META_MULTI_CHUNK]
            blobs = await storage.aget_multi([CONV_PREFIX + chat_key for chat_key in chunk])
            items: dict[str, dict] = {}
            for chat_key in chunk:
                raw = blobs.get(CONV_PREFIX + chat_key)
                if not isinstance(raw, dict):
                    removed.append(chat_key)
                    continue
                meta = self._repo.build_meta(chat_key, self._repo._normalize_state(dict(raw)))
                items[CONV_META_PREFIX + chat_key] = meta
                self._rows[chat_key] = meta
            if items:
                await storage.aset_multi(items)
        if not removed:
            return
        for chat_key in removed:
            self._rows.pop(chat_key, None)
            if chat_key in self._keys:
                self._keys.remove(chat_key)
        index = await self._repo.a_index_load()
        if index is not None:
            await self._repo.a_index_save([key for key in index if key not in removed])

    async def count(self) -> int:
        """会话总数（含尚未回填元数据的遗留会话），零会话 blob 读取。

        :return: [int] 会话键数
        """
        await self._ensure()
        return len(self._keys)

    async def get(self, chat_key: str) -> dict | None:
        """单会话元数据；缺失时按行回填。

        :param chat_key: [str] 会话键
        :return: dict | None 元数据；会话不存在返回 None
        """
        await self._ensure()
        meta = self._rows.get(chat_key)
        if meta is not None:
            return dict(meta)
        meta = await self._backfill(chat_key)
        return dict(meta) if meta is not None else None

    async def rows(self) -> list[dict]:
        """全部会话的列表行（元数据合成，惰性回填缺元数据的会话），按置顶/更新时间倒序。

        :return: list[dict] 行字段与旧 list_sessions 完全一致
        """
        await self._ensure()
        missing = [chat_key for chat_key in self._keys if chat_key not in self._rows]
        if missing:
            await self._backfill_many(missing)
        out: list[dict] = []
        for chat_key in list(self._keys):
            meta = self._rows.get(chat_key)
            if meta is None:
                continue
            out.append(self._row(chat_key, meta))
        out.sort(key=self.sort_key)
        return out

    async def last_updated(self) -> float:
        """全部会话中最新的 updated 时间戳（无会话为 0），用于 changed_since 短路。

        :return: [float] 最新 updated；无会话返回 0.0
        """
        await self._ensure()
        return max(self._removed_at, max((float(meta.get("updated") or 0.0) for meta in self._rows.values()), default=0.0))

    async def refresh(self) -> None:
        """强制重新对账加载（索引可能被外部改动时使用）。"""
        self.invalidate()
        await self._ensure()

    @staticmethod
    def _row(chat_key: str, meta: dict) -> dict:
        row = dict(meta)
        row["chat_key"] = chat_key
        return row

    @staticmethod
    def sort_key(row: dict) -> tuple[int, float, str]:
        """列表排序键：置顶在前、updated 新在前、chat_key 升序定序（与旧实现的
        (not pinned, -updated) 稳定序在无并列时一致，并列时以键名消除不稳定顺序）。"""
        return (0 if row.get("pinned") else 1, -float(row.get("updated") or 0.0), str(row.get("chat_key") or ""))

    @staticmethod
    def encode_cursor(row: dict) -> str:
        """把行位置编码为不透明分页游标（base64url 的 [pinned, updated, chat_key]）。"""
        payload = _json.dumps(
            [1 if row.get("pinned") else 0, float(row.get("updated") or 0.0), str(row.get("chat_key") or "")],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return _base64.urlsafe_b64encode(payload.encode("utf-8")).decode("ascii")

    @staticmethod
    def decode_cursor(token: str) -> tuple[int, float, str] | None:
        """解析分页游标为与 sort_key 同构的比较元组；非法输入返回 None。

        :param token: [str] encode_cursor 产出的游标
        :return: tuple[int, float, str] | None (置顶序, -updated, chat_key)；解析失败返回 None
        """
        try:
            data = _json.loads(_base64.urlsafe_b64decode(str(token or "").encode("ascii")).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        if not (isinstance(data, list) and len(data) == 3 and isinstance(data[2], str)):
            return None
        try:
            return (1 - int(data[0]), -float(data[1]), data[2])
        except (TypeError, ValueError):
            return None
