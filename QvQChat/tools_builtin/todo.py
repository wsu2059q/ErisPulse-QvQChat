from __future__ import annotations

import time
from datetime import datetime

from ..shared import utils
from ..agent.tools import Tool, ToolContext, ToolRegistry
from ..shared.utils import parse_schedule


def _s(**simple) -> dict:
    return simple


def _schema(properties: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": properties, "required": required}


def _store(ctx: ToolContext):
    return ctx.main.conversations.todos


def _snapshot(items: list) -> list:
    return [
        {
            "id": i.get("id", ""),
            "status": i.get("status", "pending"),
            "content": i.get("content", ""),
            "due_at": float(i.get("due_at") or 0),
            "assignee": str(i.get("assignee") or ""),
            "reminder_task_id": str(i.get("reminder_task_id") or ""),
        }
        for i in items
    ]


def _due_ts(value: str) -> float:
    text = str(value or "").strip()
    if not text:
        return 0.0
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return float(text)
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(text).timestamp()
    except ValueError:
        pass
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M").timestamp()
    except ValueError as e:
        raise ValueError("due must be ISO 8601 (2026-12-14T18:00) or YYYY-MM-DD HH:MM") from e


async def todo_write(ctx: ToolContext, items: list) -> str:
    """全量替换清单（长任务开始/计划变更时重写）。"""
    entries = items if isinstance(items, list) else []
    result = await _store(ctx).replace(ctx.chat_key, entries)
    return utils.to_text({"updated": len(result), "todos": _snapshot(result)})


async def todo_update(
    ctx: ToolContext,
    todo_id: str,
    status: str = "",
    content: str = "",
    due: str | None = None,
    assignee: str | None = None,
) -> str:
    """更新单条状态/内容/截止时间/负责人（推进进度用：完成一条就标一条）。"""
    due_at = None
    if due is not None:
        try:
            due_at = _due_ts(due)
        except ValueError as e:
            return utils.to_text({"ok": False, "error": str(e)})
    item = await _store(ctx).update(
        ctx.chat_key,
        str(todo_id),
        status=status,
        content=content,
        due_at=due_at,
        assignee=assignee,
    )
    if item is None:
        return utils.to_text({"ok": False, "error": f"todo {todo_id} not found or invalid status"})
    if item.get("status") == "completed" and item.get("reminder_task_id"):
        try:
            await ctx.main.scheduler.cancel(str(item["reminder_task_id"]))
        except Exception:
            pass
        item = await _store(ctx).update(ctx.chat_key, str(todo_id), reminder_task_id="") or item
    return utils.to_text({"ok": True, "todo": _snapshot([item])[0]})


async def todo_list(ctx: ToolContext) -> str:
    result = await _store(ctx).items(ctx.chat_key)
    if not result:
        return utils.to_text({"todos": []})
    return utils.to_text({"todos": _snapshot(result)})


async def todo_remind(ctx: ToolContext, todo_id: str, schedule: str = "", prompt: str = "") -> str:
    """为 TODO 创建到期/定时提醒任务；schedule 为空时使用条目自身的 due_at。"""
    store = _store(ctx)
    item = await store.get(ctx.chat_key, str(todo_id))
    if item is None:
        return utils.to_text({"ok": False, "error": f"todo {todo_id} not found"})
    raw = str(schedule or "").strip()
    if not raw:
        due = float(item.get("due_at") or 0)
        if due <= 0:
            return utils.to_text({"ok": False, "error": "todo has no due_at; pass a schedule"})
        if due <= time.time():
            return utils.to_text({"ok": False, "error": "todo due time is already in the past"})
        raw = "at:" + time.strftime("%Y-%m-%d %H:%M", time.localtime(due))
    try:
        parsed = parse_schedule(raw)
    except ValueError as e:
        return utils.to_text({"ok": False, "error": str(e)})
    if not ctx.platform or not ctx.target_id:
        return utils.to_text({"ok": False, "error": "current chat has no sendable target for a reminder"})
    target_type = str(ctx.detail_type or "private")
    if target_type not in ("user", "group", "channel"):
        target_type = "group" if target_type == "group" else "user"
    old_task = str(item.get("reminder_task_id") or "")
    if old_task:
        try:
            await ctx.main.scheduler.cancel(old_task)
        except Exception:
            pass
    content = str(item.get("content") or "")
    assignee = str(item.get("assignee") or "")
    body = str(prompt or "").strip() or (
        f"Remind the user about this TODO: {content}"
        + (f" (assignee: {assignee})" if assignee else "")
        + ". Keep it short and send it to the current chat."
    )
    task = await ctx.main.scheduler.add(
        {
            "name": f"todo:{todo_id}:{content[:24]}",
            "schedule": parsed,
            "schedule_raw": raw,
            "platform": ctx.platform,
            "target_type": target_type,
            "target_id": ctx.target_id,
            "prompt": body,
            "persona": "",
            "account": ctx.self_id,
            "chat_key": ctx.chat_key,
            "created_by": ctx.user_id,
            "origin": ctx.origin,
            "model": "",
            "task_kind": "chat",
        }
    )
    await store.update(ctx.chat_key, str(todo_id), reminder_task_id=str(task["id"]))
    return utils.to_text(
        {
            "ok": True,
            "task": {"id": task["id"], "schedule": raw, "next": utils.format_ts(task.get("next_run", 0))},
        }
    )


def register(registry: ToolRegistry, main) -> None:
    registry.register(
        Tool(
            name="todo_write",
            access="safe",
            description=(
                "Replace the whole session TODO list (zcode TodoWrite semantics). Use when starting a "
                "multi-step task: break it into concrete items; keep exactly one item in_progress while working. "
                "Items may be plain strings or objects {content, status, due_at, assignee}."
            ),
            parameters=_schema(
                {
                    "items": _s(
                        type="array",
                        description="Full list of task contents, in order (string or object)",
                        items=_s(
                            anyOf=[
                                _s(type="string"),
                                _s(
                                    type="object",
                                    properties={
                                        "content": _s(type="string"),
                                        "status": _s(type="string", description="pending / in_progress / completed"),
                                        "due_at": _s(type="number", description="Unix timestamp (seconds)"),
                                        "assignee": _s(type="string"),
                                    },
                                    required=["content"],
                                ),
                            ]
                        ),
                    ),
                },
                ["items"],
            ),
            handler=todo_write,
        )
    )
    registry.register(
        Tool(
            name="todo_update",
            access="safe",
            description=(
                "Update one todo item: mark progress (pending -> in_progress -> completed), edit its content, "
                "set a due time (ISO 8601) or assignee. Call as soon as a step's state changes, not in batches."
            ),
            parameters=_schema(
                {
                    "todo_id": _s(type="string", description="Todo item id"),
                    "status": _s(type="string", description="pending / in_progress / completed"),
                    "content": _s(type="string", description="Optional new content"),
                    "due": _s(
                        type="string", description="Due time as ISO 8601 (2026-12-14T18:00), or empty string to clear"
                    ),
                    "assignee": _s(type="string", description="Who owns the item, empty string to clear"),
                },
                ["todo_id", "status"],
            ),
            handler=todo_update,
        )
    )
    registry.register(
        Tool(
            name="todo_list",
            access="safe",
            description="List the current session TODO items with ids, statuses, due times and assignees.",
            parameters={"type": "object", "properties": {}, "required": []},
            handler=todo_list,
        )
    )
    registry.register(
        Tool(
            name="todo_remind",
            access="safe",
            description=(
                "Create a scheduled reminder for a TODO item. Without a schedule it fires at the item's due_at. "
                "Schedules: cron:m h dom mon dow | at:YYYY-MM-DD HH:MM | in:30m | every:2h. "
                "Only one reminder is kept per TODO; a new call replaces the old task."
            ),
            parameters=_schema(
                {
                    "todo_id": _s(type="string", description="Todo item id"),
                    "schedule": _s(type="string", description="Optional schedule; empty = use due_at"),
                    "prompt": _s(type="string", description="Optional custom reminder prompt"),
                },
                ["todo_id"],
            ),
            handler=todo_remind,
        )
    )
