"""触发器编排：命令触发、消息匹配、上下文注入与一次智能体运行。"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Callable

from ..shared import utils
from ..shared.constants import (
    TRIGGER_ALIASES_MAX,
    TRIGGER_CONTEXT_MAX_CHARS,
    TRIGGER_COOLDOWN_MAX_SECS,
    TRIGGER_KEYWORDS_MAX,
    TRIGGER_MAX_COUNT,
    TRIGGER_PROMPT_MAX_CHARS,
    TRIGGER_RUNS_KEEP,
)

TRIGGERS_KEY = "QvQChat:triggers"
TRIGGER_RUNS_KEY = "QvQChat:trigger_runs"
RESERVED_COMMANDS = frozenset({"qvq", "qvqchat"})
TRIGGER_KINDS = ("command", "message")
TRIGGER_PERMISSIONS = ("all", "admin")


class TriggerManager:
    """触发器存储、命令注册与执行入口。"""

    def __init__(self, main) -> None:
        self.main = main
        self.sdk = main.sdk
        self.logger = getattr(main, "logger", None)
        self._lock = asyncio.Lock()
        self._command_handlers: dict[str, Callable] = {}
        self._last_fire: dict[str, float] = {}
        self._command_api = None

    def _commands(self):
        if self._command_api is not None:
            return self._command_api
        try:
            from ErisPulse.Core.Event import command as _command

            return _command
        except Exception:
            return None

    async def _load(self) -> list[dict]:
        data = await self.sdk.storage.aget(TRIGGERS_KEY, [])
        return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []

    async def _save(self, records: list[dict]) -> None:
        await self.sdk.storage.aset(TRIGGERS_KEY, records)

    async def list(self) -> list[dict]:
        return await self._load()

    async def runs(self, limit: int = TRIGGER_RUNS_KEEP) -> list[dict]:
        data = await self.sdk.storage.aget(TRIGGER_RUNS_KEY, [])
        rows = [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []
        return rows[-limit:]

    async def start(self) -> None:
        await self.sync_commands()

    async def shutdown(self) -> None:
        self._unregister_commands()

    async def save(self, spec: dict, source: str = "console") -> dict:
        """创建或更新触发器；source 决定可修改的记录范围。"""
        if not isinstance(spec, dict):
            raise ValueError("trigger body must be an object")
        async with self._lock:
            records = await self._load()
            trigger_id = str(spec.get("id") or "")
            existing = next((item for item in records if item.get("id") == trigger_id), None) if trigger_id else None
            if existing is not None and str(existing.get("source") or "").startswith("eco:"):
                raise ValueError("ecosystem triggers are read-only; disable it instead")
            if existing is not None and source == "agent" and existing.get("source") != "agent":
                raise ValueError("agent can only modify triggers it created")
            if existing is None and len(records) >= TRIGGER_MAX_COUNT:
                raise ValueError(f"trigger limit reached ({TRIGGER_MAX_COUNT})")
            record = self._normalize(spec, existing, source)
            if record.get("kind") == "command":
                name = str(record.get("command") or "")
                api = self._commands()
                registered = getattr(api, "commands", {}) if api is not None else {}
                if name and name in registered and name not in self._command_handlers:
                    raise ValueError(f"command already registered by another module: {name}")
                if any(
                    item.get("id") != record.get("id")
                    and item.get("kind") == "command"
                    and str(item.get("command") or "").lower() == name.lower()
                    for item in records
                ):
                    raise ValueError(f"duplicate trigger command: {name}")
            if existing is None:
                records.append(record)
            else:
                records = [record if item.get("id") == record["id"] else item for item in records]
            await self._save(records)
        await self.sync_commands()
        return record

    async def delete(self, trigger_id: str, source: str = "console") -> bool:
        async with self._lock:
            records = await self._load()
            target = next((item for item in records if item.get("id") == trigger_id), None)
            if target is None:
                return False
            if str(target.get("source") or "").startswith("eco:"):
                raise ValueError("ecosystem triggers are read-only")
            if source == "agent" and target.get("source") != "agent":
                raise ValueError("agent can only delete triggers it created")
            records = [item for item in records if item.get("id") != trigger_id]
            await self._save(records)
        await self.sync_commands()
        return True

    async def set_enabled(self, trigger_id: str, enabled: bool) -> dict | None:
        async with self._lock:
            records = await self._load()
            target = next((item for item in records if item.get("id") == trigger_id), None)
            if target is None:
                return None
            target = dict(target, enabled=bool(enabled), updated=utils.now_ts())
            records = [target if item.get("id") == trigger_id else item for item in records]
            await self._save(records)
        await self.sync_commands()
        return target

    def preview(
        self,
        record: dict,
        text: str = "",
        chat_key: str = "onebot11:group:1",
        sender_id: str = "10001",
        sender_name: str = "User",
    ) -> dict:
        values = self._values(record, text, chat_key, sender_id, sender_name)
        return {
            "prompt": self._render(record.get("prompt") or "{text}", values) or text,
            "context": self._render(record.get("context") or "", values),
            "command": f"/{record.get('command')} {text}".strip() if record.get("kind") == "command" else "",
        }

    async def replace_external(self, mapping: dict[str, list[dict]]) -> None:
        """用生态模块的最新 qvq_triggers 声明替换生态触发器。"""
        async with self._lock:
            current = await self._load()
            previous = {
                str(item.get("id")): item for item in current if str(item.get("source") or "").startswith("eco:")
            }
            kept = [item for item in current if not str(item.get("source") or "").startswith("eco:")]
            used_names = {str(item.get("command") or "").lower() for item in kept if item.get("kind") == "command"}
            external: list[dict] = []
            for module, defs in mapping.items():
                if not isinstance(defs, list):
                    continue
                for index, definition in enumerate(defs):
                    if not isinstance(definition, dict):
                        continue
                    base_id = str(definition.get("id") or f"t{index}")
                    trigger_id = f"eco.{module}.{base_id}"
                    source = f"eco:{module}"
                    try:
                        record = self._normalize(dict(definition, id=trigger_id), previous.get(trigger_id), source)
                    except ValueError as e:
                        self._warn(f"ecosystem trigger skipped ({module}/{base_id}): {e}")
                        continue
                    command = str(record.get("command") or "").lower()
                    if record.get("kind") == "command" and command in used_names:
                        self._warn(f"ecosystem trigger command conflict skipped: {command}")
                        continue
                    if record.get("kind") == "command":
                        used_names.add(command)
                    external.append(record)
            await self._save(kept + external)
        await self.sync_commands()

    async def sync_commands(self) -> None:
        api = self._commands()
        if api is None:
            return
        self._unregister_commands()
        records = await self._load()
        existing = getattr(api, "commands", {}) or {}
        seen: set[str] = set()
        for record in records:
            if not record.get("enabled", True) or record.get("kind") != "command":
                continue
            name = str(record.get("command") or "")
            if not name or name in seen or name in existing:
                continue
            seen.add(name)
            handler = self._make_command_handler(record["id"], name)
            aliases = [str(item) for item in record.get("aliases") or []]
            try:
                self._command_api = api
                api(name, aliases=aliases, help=f"QvQChat trigger: {record.get('name') or name}")(handler)
                self._command_handlers[name] = handler
            except Exception as e:
                self._warn(f"trigger command register failed ({name}): {e}")

    def _unregister_commands(self) -> None:
        api = self._commands()
        if api is None:
            return
        for handler in list(self._command_handlers.values()):
            try:
                api.unregister(handler)
            except Exception as e:
                self._warn(f"trigger command unregister failed: {e}")
        self._command_handlers.clear()

    async def handle_message(self, event, chat_key: str, text: str, sibling: bool = False) -> bool:
        """匹配并触发消息触发器；返回 True 表示该消息已被触发器认领。"""
        if sibling or not str(text or "").strip():
            return False
        records = await self._load()
        for record in records:
            if not record.get("enabled", True) or record.get("kind") != "message":
                continue
            if not self._match_message(record, chat_key, text, event):
                continue
            key = f"{record['id']}:{chat_key}"
            now = time.time()
            if now - float(self._last_fire.get(key) or 0) < float(record.get("cooldown") or 0):
                return True
            self._last_fire[key] = now
            sender_id = str(getattr(event, "get_user_id", lambda: "")() or "")
            sender_name = str(getattr(event, "get_user_nickname", lambda: "")() or "")
            self.main.spawn(self._execute(record, chat_key, text, sender_id, sender_name))
            return True
        return False

    def _make_command_handler(self, trigger_id: str, command_name: str) -> Callable:
        async def handler(event) -> None:
            records = await self._load()
            record = next((item for item in records if item.get("id") == trigger_id), None)
            if record is None or not record.get("enabled", True):
                return
            platform = str(event.get_platform() or "")
            user_id = str(event.get_user_id() or "")
            if record.get("permission") == "admin" and not self.main.is_admin(user_id, "chat", platform):
                return
            text = str(event.get_alt_message() or "")
            args = self._command_args(text, command_name, record.get("aliases") or [])
            chat_key = self._chat_key_of(event)
            sender_name = str(event.get_user_nickname() or "")
            await self._execute(record, chat_key, args, user_id, sender_name)

        return handler

    async def _execute(self, record: dict, chat_key: str, text: str, sender_id: str, sender_name: str) -> None:
        values = self._values(record, text, chat_key, sender_id, sender_name)
        prompt = self._render(record.get("prompt") or "{text}", values) or text
        context = self._render(record.get("context") or "", values)
        status = "ok"
        error = ""
        try:
            await self.main.run_prompt(
                chat_key,
                prompt,
                persona_id=str(record.get("persona") or ""),
                origin="trigger",
                send=True,
                user_id=sender_id,
                model=str(record.get("model") or ""),
                persist=bool(record.get("persist")),
                extra_system=context,
            )
        except Exception as e:
            status = "error"
            error = str(e)
            self._warn(f"trigger {record.get('name')} failed: {e}")
        await self._record_run(record, chat_key, text, status, error)

    async def _record_run(self, record: dict, chat_key: str, text: str, status: str, error: str) -> None:
        try:
            rows = await self.runs(TRIGGER_RUNS_KEEP - 1)
            rows.append(
                {
                    "trigger_id": record.get("id"),
                    "name": record.get("name"),
                    "kind": record.get("kind"),
                    "chat_key": chat_key,
                    "text": utils.truncate(text, 120),
                    "status": status,
                    "error": utils.truncate(error, 200),
                    "at": utils.now_ts(),
                }
            )
            await self.sdk.storage.aset(TRIGGER_RUNS_KEY, rows)
            records = await self._load()
            for item in records:
                if item.get("id") != record.get("id"):
                    continue
                item["last_run"] = utils.now_ts()
                item["runs_count"] = int(item.get("runs_count") or 0) + 1
                item["last_error"] = error
            await self._save(records)
        except Exception as e:
            self._warn(f"trigger run record failed: {e}")

    def _normalize(self, spec: dict, existing: dict | None, source: str) -> dict:
        now = utils.now_ts()
        kind = str(spec.get("kind") or (existing or {}).get("kind") or "message").lower()
        if kind not in TRIGGER_KINDS:
            raise ValueError("kind must be command or message")
        name = str(spec.get("name") or (existing or {}).get("name") or "").strip()
        if not name:
            raise ValueError("name is required")
        command = ""
        aliases: list[str] = []
        if kind == "command":
            command = str(spec.get("command", (existing or {}).get("command", "")) or "").strip().lstrip("/#")
            if not re.fullmatch(r"[\w-]{1,32}", command, re.UNICODE):
                raise ValueError("command must be 1-32 letters, digits, _ or -")
            if command.lower() in RESERVED_COMMANDS:
                raise ValueError("command name is reserved")
            aliases = [
                str(item).strip().lstrip("/#")
                for item in (spec.get("aliases", (existing or {}).get("aliases", [])) or [])[:TRIGGER_ALIASES_MAX]
                if str(item).strip()
            ]
        match = spec.get("match", (existing or {}).get("match", {})) or {}
        if not isinstance(match, dict):
            match = {}
        keywords = [
            str(item).strip()[:64] for item in (match.get("keywords") or [])[:TRIGGER_KEYWORDS_MAX] if str(item).strip()
        ]
        pattern = str(match.get("regex") or "")[:200]
        if pattern:
            try:
                re.compile(pattern)
            except re.error as e:
                raise ValueError(f"invalid regex: {e}") from e
        chat_keys = [str(item).strip()[:160] for item in (match.get("chat_keys") or [])[:20] if str(item).strip()]
        if kind == "message" and not keywords and not pattern:
            raise ValueError("message trigger needs keywords or regex")
        prompt = str(spec.get("prompt", (existing or {}).get("prompt", "")) or "")[:TRIGGER_PROMPT_MAX_CHARS]
        context = str(spec.get("context", (existing or {}).get("context", "")) or "")[:TRIGGER_CONTEXT_MAX_CHARS]
        permission = str(spec.get("permission", (existing or {}).get("permission", "all")) or "all").lower()
        if permission not in TRIGGER_PERMISSIONS:
            permission = "all"
        cooldown = int(spec.get("cooldown", (existing or {}).get("cooldown", 0)) or 0)
        cooldown = max(0, min(cooldown, TRIGGER_COOLDOWN_MAX_SECS))
        return {
            "id": str(spec.get("id") or (existing or {}).get("id") or utils.new_id()),
            "name": name[:80],
            "kind": kind,
            "enabled": bool(spec.get("enabled", (existing or {}).get("enabled", True))),
            "command": command,
            "aliases": aliases,
            "match": {"keywords": keywords, "regex": pattern, "chat_keys": chat_keys},
            "prompt": prompt,
            "context": context,
            "persona": str(spec.get("persona", (existing or {}).get("persona", "")) or ""),
            "model": str(spec.get("model", (existing or {}).get("model", "")) or ""),
            "persist": bool(spec.get("persist", (existing or {}).get("persist", False))),
            "cooldown": cooldown,
            "permission": permission,
            "source": str((existing or {}).get("source") or source),
            "created": float((existing or {}).get("created") or now),
            "updated": now,
            "last_run": float((existing or {}).get("last_run") or 0),
            "runs_count": int((existing or {}).get("runs_count") or 0),
            "last_error": str((existing or {}).get("last_error") or ""),
        }

    def _match_message(self, record: dict, chat_key: str, text: str, event) -> bool:
        match = record.get("match") or {}
        scopes = match.get("chat_keys") or []
        if scopes and not utils.match_pattern(chat_key, scopes):
            return False
        if record.get("permission") == "admin":
            platform = str(event.get_platform() or "")
            user_id = str(event.get_user_id() or "")
            if not self.main.is_admin(user_id, "chat", platform):
                return False
        keywords = match.get("keywords") or []
        pattern = str(match.get("regex") or "")
        if keywords:
            lowered = text.lower()
            if any(str(word).lower() in lowered for word in keywords):
                return True
        if pattern:
            try:
                return bool(re.search(pattern, text))
            except re.error:
                return False
        return False

    def _command_args(self, text: str, name: str, aliases: list[str]) -> str:
        body = str(text or "").lstrip()
        while body.startswith(("/", "#")):
            body = body[1:].lstrip()
        first, _, rest = body.partition(" ")
        known = {name.lower(), *(str(item).lower() for item in aliases)}
        if first.lower() in known:
            return rest.strip()
        return body.split(None, 1)[1].strip() if " " in body else ""

    def _chat_key_of(self, event) -> str:
        key_fn = getattr(self.main, "_chat_key_of", None)
        if callable(key_fn):
            try:
                return str(key_fn(event) or "")
            except Exception as e:
                self._warn(f"trigger chat key helper failed: {e}")
        from ..conversation.service import make_chat_key

        platform = str(event.get_platform() or "")
        if event.is_group_message():
            return make_chat_key(platform, "group", str(event.get_group_id() or ""))
        return make_chat_key(platform, "private", str(event.get_user_id() or ""))

    @staticmethod
    def _render(template: str, values: dict[str, str]) -> str:
        text = str(template or "")
        for key, value in values.items():
            text = text.replace("{" + key + "}", str(value))
        return text

    @staticmethod
    def _values(record: dict, text: str, chat_key: str, sender_id: str, sender_name: str) -> dict[str, str]:
        return {
            "text": text,
            "args": text,
            "sender": sender_id,
            "sender_name": sender_name or sender_id,
            "chat_key": chat_key,
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "trigger": str(record.get("name") or ""),
        }

    def _warn(self, message: str) -> None:
        if self.logger is not None:
            self.logger.warning(message)
