"""会话 API：TODO。"""

from __future__ import annotations

from pathlib import Path

from ..host import DashboardHost
from ...shared import texts, utils
from ...engine.base import ChatRequest
from ...chat.events import EVENT_INBOX_KEY
from ...conversation.service import parse_chat_key, strip_account, strip_isolation
from ...tools_builtin import agent as agent_tools
from ..api_common import ApiError, api_handler, read_json, sget
from .common import SHARES_KEY, TEMPLATES, UI_DEFAULTS_KEY, _sub_decoration


class TodoApiMixin(DashboardHost):
    def _todo_store(self):
        return self.main.conversations.todos

    async def todo_list(self, request):
        chat_key = str(self._query(request, "chat_key") or "")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        todos = await self._todo_store().items(chat_key)
        return {"todos": todos}

    async def todo_save(self, request):
        """整表替换（与 AI 的 todo_write 同语义）；空列表 = 清空。"""
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        items = (body or {}).get("items")
        if not chat_key or not isinstance(items, list):
            return ({"error": "chat_key and items required"}, 400)
        todos = await self._todo_store().replace(chat_key, items)
        return {"ok": True, "todos": todos}

    async def todo_update(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        todo_id = str((body or {}).get("id") or "")
        status = str((body or {}).get("status") or "")
        content = str((body or {}).get("content") or "")
        if not chat_key or not todo_id:
            return ({"error": "chat_key and id required"}, 400)
        due_at = None
        if "due_at" in (body or {}):
            try:
                due_at = float((body or {}).get("due_at") or 0)
            except (TypeError, ValueError):
                return ({"error": "due_at must be a number"}, 400)
        assignee = str(body.get("assignee") or "") if "assignee" in (body or {}) else None
        todo = await self._todo_store().update(
            chat_key,
            todo_id,
            status=status,
            content=content,
            due_at=due_at,
            assignee=assignee,
        )
        if todo is None:
            return ({"error": "todo not found"}, 404)
        return {"ok": True, "todo": todo}

    async def todo_delete(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        todo_id = str((body or {}).get("id") or "")
        if not chat_key or not todo_id:
            return ({"error": "chat_key and id required"}, 400)
        if not await self._todo_store().remove(chat_key, todo_id):
            return ({"error": "todo not found"}, 404)
        return {"ok": True}

    async def todo_add(self, request):
        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        content = str((body or {}).get("content") or "")
        if not chat_key or not content.strip():
            return ({"error": "chat_key and content required"}, 400)
        try:
            due_at = float((body or {}).get("due_at") or 0)
        except (TypeError, ValueError):
            return ({"error": "due_at must be a number"}, 400)
        assignee = str((body or {}).get("assignee") or "")
        todo = await self._todo_store().add(chat_key, content, due_at=due_at, assignee=assignee)
        if todo is None:
            return ({"error": "todo rejected"}, 400)
        return {"ok": True, "todo": todo}
