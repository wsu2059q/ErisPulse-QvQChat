"""会话级 TODO 清单存储。"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from ..shared.constants import TODO_ASSIGNEE_MAX, TODO_COMPLETED_TTL_HOURS, TODO_MAX

TODO_PREFIX = "QvQChat:todo:"
CONTENT_MAX = 200
STATUSES = ("pending", "in_progress", "completed")
_STATUS_MARK = {"pending": "[ ]", "in_progress": "[~]", "completed": "[x]"}


@dataclass
class TodoItem:
    """TODO 条目形状权威（KV 中为 to_dict 形态；读取侧保持 dict 不包对象）。"""

    id: str
    content: str
    status: str = "pending"
    created: float = field(default_factory=time.time)
    updated: float = field(default_factory=time.time)
    due_at: float = 0.0
    assignee: str = ""
    reminder_task_id: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "content": self.content,
            "status": self.status,
            "created": self.created,
            "updated": self.updated,
            "due_at": self.due_at,
            "assignee": self.assignee,
            "reminder_task_id": self.reminder_task_id,
        }

    @classmethod
    def create(
        cls, content: str, status: str = "pending", now: float | None = None, due_at: float = 0.0, assignee: str = ""
    ) -> dict | None:
        """新建条目 dict：内容清洗（trim/≤200）+ 状态合法性；不合法返回 None。"""
        text = str(content or "").strip()[:CONTENT_MAX]
        if not text or status not in STATUSES:
            return None
        ts = time.time() if now is None else now
        return cls(
            id="",
            content=text,
            status=status,
            created=ts,
            updated=ts,
            due_at=max(0.0, float(due_at or 0)),
            assignee=str(assignee or "").strip()[:TODO_ASSIGNEE_MAX],
        ).to_dict()


class TodoStore:
    def __init__(self, sdk: Any, config: Any = None, main: Any = None):
        self.sdk = sdk
        self.config = config
        self.main = main

    def _key(self, chat_key: str) -> str:
        return TODO_PREFIX + str(chat_key or "")

    async def _load(self, chat_key: str, read_only: bool = False) -> list:
        raw = await self.sdk.storage.aget(self._key(chat_key), [])
        if isinstance(raw, list):
            cutoff = self._now() - TODO_COMPLETED_TTL_HOURS * 3600
            kept = [
                item
                for item in raw
                if not (
                    isinstance(item, dict)
                    and str(item.get("status") or "") == "completed"
                    and float(item.get("updated") or item.get("created") or 0) < cutoff
                )
            ]
            if len(kept) != len(raw):
                if not read_only:
                    await self.sdk.storage.aset(self._key(chat_key), kept)
                raw = kept
        return [item for item in (raw if isinstance(raw, list) else []) if isinstance(item, dict)]

    async def _save(self, chat_key: str, items: list) -> None:
        await self.sdk.storage.aset(self._key(chat_key), items[:TODO_MAX])
        execution = getattr(self.main, "execution", None)
        if execution is not None:
            await execution.emit("todo.changed", "", {"chat_key": chat_key})

    async def items(self, chat_key: str) -> list:
        return await self._load(chat_key)

    async def replace(self, chat_key: str, contents: list) -> list:
        """全量替换（TodoWrite 语义）：旧清单清空，按新内容建 pending 条目。"""
        now = self._now()
        stored = await self._load(chat_key)
        kept = [dict(item) for item in stored if item.get("status") == "in_progress"]
        out: list = []
        for entry in contents:
            if isinstance(entry, dict):
                content = entry.get("content", "")
                status = str(entry.get("status") or "pending")
                due_at = float(entry.get("due_at") or 0)
                assignee = str(entry.get("assignee") or "")
            else:
                content, status, due_at, assignee = entry, "pending", 0.0, ""
            item = TodoItem.create(content, status=status, now=now, due_at=due_at, assignee=assignee)
            if item is None:
                continue
            item["id"] = self._new_id(out)
            out.append(item)
        for item in kept[:5]:
            out.append({**item, "id": self._new_id(out), "updated": now})
        await self._save(chat_key, out)
        return out

    async def update(
        self,
        chat_key: str,
        todo_id: str,
        status: str = "",
        content: str = "",
        due_at: float | None = None,
        assignee: str | None = None,
        reminder_task_id: str | None = None,
    ) -> dict | None:
        """更新单条：状态/内容/截止/负责人/提醒任务；status 非法或条目不存在返回 None。"""
        status = str(status or "").strip().lower()
        if status and status not in STATUSES:
            return None
        content = str(content or "").strip()[:CONTENT_MAX]
        items = await self._load(chat_key)
        for item in items:
            if str(item.get("id")) == str(todo_id):
                if status:
                    item["status"] = status
                if content:
                    item["content"] = content
                if due_at is not None:
                    item["due_at"] = max(0.0, float(due_at))
                if assignee is not None:
                    item["assignee"] = str(assignee or "").strip()[:TODO_ASSIGNEE_MAX]
                if reminder_task_id is not None:
                    item["reminder_task_id"] = str(reminder_task_id or "")
                item["updated"] = self._now()
                await self._save(chat_key, items)
                return item
        return None

    async def get(self, chat_key: str, todo_id: str) -> dict | None:
        for item in await self._load(chat_key):
            if str(item.get("id")) == str(todo_id):
                return item
        return None

    async def add(
        self, chat_key: str, content: str, status: str = "pending", due_at: float = 0.0, assignee: str = ""
    ) -> dict | None:
        item = TodoItem.create(content, status=status, due_at=due_at, assignee=assignee)
        if item is None:
            return None
        items = await self._load(chat_key)
        item["id"] = self._new_id(items)
        items.append(item)
        await self._save(chat_key, items)
        return item

    async def remove(self, chat_key: str, todo_id: str) -> bool:
        """删除单条（面板用）：按 id 精确移除，不影响其余条目状态。"""
        items = await self._load(chat_key)
        kept = [item for item in items if str(item.get("id")) != str(todo_id)]
        if len(kept) == len(items):
            return False
        await self._save(chat_key, kept)
        return True

    async def render(self, chat_key: str, read_only: bool = False) -> str:
        """复选框文本（系统提示注入用）；空清单返回空串（不注入部件）。"""
        lines = []
        now = self._now()
        for item in await self._load(chat_key, read_only=read_only):
            mark = _STATUS_MARK.get(str(item.get("status")), "[ ]")
            line = f"{mark} {item.get('content', '')}"
            due = float(item.get("due_at") or 0)
            if due:
                label = time.strftime("%m-%d %H:%M", time.localtime(due))
                overdue = due < now and item.get("status") != "completed"
                line += f" [due {label}{' overdue' if overdue else ''}]"
            assignee = str(item.get("assignee") or "")
            if assignee:
                line += f" @{assignee}"
            lines.append(line)
        return "\n".join(lines)

    async def clear(self, chat_key: str) -> None:
        await self.sdk.storage.adelete(self._key(chat_key))

    @staticmethod
    def _now() -> float:
        return time.time()

    @staticmethod
    def _new_id(existing: list) -> str:
        used = {str(i.get("id")) for i in existing}
        while True:
            new = uuid.uuid4().hex[:6]
            if new not in used:
                return new
