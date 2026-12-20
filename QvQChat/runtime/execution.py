"""运行接入与观测：内核管线、关联关系、持久化摘要和事件快照。"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Any

from ..core.events import RunEvent, RunEventLog, RunEventType
from ..core.errors import QvQChatError
from ..core.hooks import HookDispatcher, HookPoint
from ..core.interaction import InteractionBroker, InteractionKind, InteractionReply, InteractionRequest
from ..core.pipeline import Pipeline, Stage
from ..core.run import Run, RunManager, RunRequest
from ..shared.constants import (
    EXECUTION_EVENTS_MAX,
    EXECUTION_HISTORY_MAX,
    EXECUTION_INDEX_KEY,
    EXECUTION_PREVIEW_CHARS,
    EXECUTION_RECORD_PREFIX,
    EXECUTION_SHUTDOWN_SECS,
)

__all__ = ["ExecutionRuntime", "ExecutionScope"]


@dataclass(frozen=True)
class ExecutionScope:
    """当前协程的运行身份。"""

    runtime: ExecutionRuntime
    run: Run
    root_id: str


class ExecutionRuntime:
    """将业务执行接入 Harness 并保存有界运行记录。"""

    _scope: ContextVar[ExecutionScope | None] = ContextVar("qvq_execution", default=None)
    _ephemeral = frozenset({RunEventType.DELTA.value, RunEventType.REASONING.value})

    def __init__(self, main: Any, runs: RunManager, events: RunEventLog, hooks: HookDispatcher, interactions: InteractionBroker | None = None) -> None:
        self.main = main
        self.runs = runs
        self.events = events
        self.hooks = hooks
        self.interactions = interactions or InteractionBroker(runs=runs, events=events, logger=main.logger)
        self._confirmation_locks: dict[str, asyncio.Lock] = {}
        self.stream_id = uuid.uuid4().hex
        self._rows: dict[str, dict[str, Any]] = {}
        self._lock = asyncio.Lock()
        self._started = False
        self._closed = False
        self._closing = False
        events.add_sink(self._capture)

    @classmethod
    def current(cls) -> ExecutionScope | None:
        """返回当前协程的运行身份。"""
        return cls._scope.get()

    async def start(self) -> None:
        """加载历史并将上次进程遗留的活跃记录标为中断。"""
        if self._started:
            return
        async with self._lock:
            if self._started:
                return
            stored = await self.main.sdk.storage.aget(EXECUTION_INDEX_KEY, [])
            for item in stored if isinstance(stored, list) else []:
                if not isinstance(item, dict) or not item.get("id"):
                    continue
                row = dict(item)
                if row.get("state") in {"queued", "running", "waiting"}:
                    row.update(state="interrupted", finished_at=time.time(), error="process interrupted")
                    record = await self.main.sdk.storage.aget(EXECUTION_RECORD_PREFIX + str(row["id"]), {})
                    record = dict(record) if isinstance(record, dict) else {}
                    record["run"] = row
                    await self.main.sdk.storage.aset(EXECUTION_RECORD_PREFIX + str(row["id"]), record)
                self._rows[str(row["id"])] = row
            self._started = True
            await self._save_index()

    def _enable_interactions(self, run: Run, ctx: Any) -> None:
        if callable(getattr(ctx, "confirmer", None)):
            async def answerer(active: Run, request: InteractionRequest) -> InteractionReply:
                return InteractionReply(confirmed=bool(await ctx.confirmer(ctx, request.prompt, request.timeout)), user_id=active.request.user_id)
            self.interactions.enable(run.id, answerer)
        elif run.origin == "dashboard":
            self.interactions.enable(run.id)

    def bind_context(self, ctx: Any, text: str = "") -> None:
        """将业务工具上下文绑定到已经开始的入口运行。"""
        scope = self.current()
        if scope is None:
            return
        ctx.run_id = scope.run.id
        ctx.root_run_id = scope.root_id
        scope.run.request = replace(scope.run.request, platform=ctx.platform, detail_type=ctx.detail_type, target_id=ctx.target_id, user_id=ctx.user_id)
        self._rows[scope.run.id]["account"] = ctx.self_id
        if text and not self._rows[scope.run.id].get("text_head"):
            self._rows[scope.run.id]["text_head"] = text[:EXECUTION_PREVIEW_CHARS]
        self._enable_interactions(scope.run, ctx)

    def capture_result(self, result: Any) -> None:
        """记录入口管线中的智能体产出。"""
        scope = self.current()
        if scope is not None:
            for field in ("text", "tool_trace", "rounds", "usage", "model", "delivery_hint", "tool_injection"):
                if hasattr(result, field):
                    setattr(scope.run.result, field, getattr(result, field))

    def fail(self, error: Exception) -> None:
        """记录被业务入口处理的异常。"""
        scope = self.current()
        if scope is not None:
            scope.run.exc = error

    async def note_budget(self, policy: dict[str, Any]) -> None:
        """记录本轮实际使用的低 token 行为。"""
        scope = self.current()
        if scope is not None:
            self._rows[scope.run.id]["budget"] = policy
            await self.emit("run.note", scope.run.id, {"budget": policy})

    async def note_delivery(self, status: str) -> None:
        """记录当前入口的消息投递结果。"""
        scope = self.current()
        if scope is not None:
            await self.mark_delivery(scope.run.id, status)

    async def mark_delivery(self, run_id: str, status: str) -> None:
        """更新指定运行的发送结果，包括已结束回合的延迟重放。"""
        if self._closed or self._closing:
            return
        row = self._rows.get(run_id)
        if row is None:
            return
        row["delivery"] = status
        run = self.runs.get(run_id)
        if run is not None:
            await self._record(run)
        else:
            async with self._lock:
                record = await self.main.sdk.storage.aget(EXECUTION_RECORD_PREFIX + run_id, None)
                if isinstance(record, dict):
                    updated = dict(record)
                    updated["run"] = dict(row)
                    await self.main.sdk.storage.aset(EXECUTION_RECORD_PREFIX + run_id, updated)
        await self.events.emit("run.note", run_id, {"delivery": status})

    async def execute(self, ctx: Any, operation: Callable[[], Awaitable[Any]], *, text: str = "", priority: int = 0, propagate: bool = True) -> Any:
        """执行一个业务回合，保留其返回值与异常语义。"""
        if self._closing:
            raise QvQChatError("execution runtime is closing")
        await self.start()
        inherited = self.current()
        parent_chat_key = str(getattr(ctx, "parent_chat_key", "") or "")
        parent_id = str(getattr(ctx, "parent_run_id", "") or "")
        if not parent_id and parent_chat_key and inherited and inherited.runtime is self:
            parent_id = inherited.run.id
        parent = self.runs.get(parent_id) if parent_id else None
        cause_id = str(getattr(ctx, "cause_run_id", "") or "")
        root_id = str(getattr(ctx, "root_run_id", "") or "")
        if not root_id and parent_id:
            root_id = str(self._rows.get(parent_id, {}).get("root_id") or parent_id)
        if not root_id and cause_id:
            root_id = str(self._rows.get(cause_id, {}).get("root_id") or cause_id)
        origin = "subagent" if parent_chat_key else str(getattr(ctx, "origin", "chat") or "chat")
        kind = str(getattr(ctx, "run_kind", "") or "") or (
            "subagent" if parent_chat_key else "handover" if origin == "handover" else "dashboard" if origin == "dashboard" else "chat" if origin == "chat" else "prompt"
        )
        request = RunRequest(
            origin=origin,
            kind=kind,
            chat_key=str(getattr(ctx, "run_chat_key", "") or getattr(ctx, "chat_key", "") or ""),
            platform=str(getattr(ctx, "platform", "") or ""),
            detail_type=str(getattr(ctx, "detail_type", "") or ""),
            target_id=str(getattr(ctx, "target_id", "") or ""),
            user_id=str(getattr(ctx, "user_id", "") or ""),
            text=text[:EXECUTION_PREVIEW_CHARS],
            priority=priority,
            meta={"root_id": root_id, "cause_id": cause_id, "parent_id": parent_id, "account": str(getattr(ctx, "self_id", "") or ""), "source_platform": str(ctx.event.get_platform() if getattr(ctx, "event", None) is not None else getattr(ctx, "platform", "") or ""), "inbound": getattr(ctx, "event", None) is not None},
        )
        run = await self.runs.create(request, parent=parent)
        root_id = root_id or run.id
        ctx.run_id = run.id
        ctx.root_run_id = root_id
        self._rows[run.id] = {
            **run.summary(),
            "root_id": root_id,
            "parent_id": parent_id,
            "cause_id": cause_id,
            "text_head": request.text,
            "account": request.meta["account"],
            "delivery": "unknown",
        }
        token = self._scope.set(ExecutionScope(self, run, root_id))
        run.task = asyncio.current_task()
        self._enable_interactions(run, ctx)
        await self._record(run)

        value: Any = None

        async def invoke(active: Run, work: dict[str, Any]) -> str | None:
            nonlocal value
            result = await operation()
            value = result
            work["value"] = result
            if active.exc is not None:
                raise active.exc
            if result is None and not active.result.text and not active.result.usage and not active.result.tool_trace:
                return active.skip_reason or "no agent execution"
            for field in ("text", "tool_trace", "rounds", "usage", "model", "delivery_hint", "tool_injection"):
                if hasattr(result, field):
                    setattr(active.result, field, getattr(result, field))
            return None

        work: dict[str, Any] = {}
        pipeline = Pipeline([Stage("agent", HookPoint.TOOLS, invoke)], hooks=self.hooks, runs=self.runs, events=self.events, logger=self.main.logger)
        try:
            await pipeline.execute(run, work=work)
            if run.exc is not None and propagate:
                raise run.exc
            return value
        finally:
            self._scope.reset(token)
            self.interactions.disable(run.id)
            self._confirmation_locks.pop(run.id, None)
            await self._record(run)

    async def confirm(self, text: str, timeout: float) -> bool:
        """串行处理本轮工具确认，聊天与 Dashboard 使用同一个请求。"""
        scope = self.current()
        if scope is None or not self.interactions.is_enabled(scope.run.id):
            return False
        lock = self._confirmation_locks.setdefault(scope.run.id, asyncio.Lock())
        async with lock:
            reply = await self.interactions.ask(scope.run, InteractionRequest(kind=InteractionKind.CONFIRM, prompt=text, timeout=timeout))
            return bool(reply and reply.confirmed)

    async def run_auxiliary(
        self,
        operation: Callable[[], Awaitable[Any]],
        *,
        origin: str = "task",
        kind: str = "",
        chat_key: str = "",
        text: str = "",
        platform: str = "",
        detail_type: str = "",
        target_id: str = "",
        user_id: str = "",
    ) -> Any:
        """在独立运行作用域内执行后台或辅助模型操作。"""
        main = self.main
        ctx = SimpleNamespace(
            main=main,
            sdk=main.sdk,
            config=getattr(main, "cfg", None),
            chat_key=chat_key,
            platform=platform,
            detail_type=detail_type,
            target_id=target_id,
            user_id=user_id,
            origin=origin,
            run_kind=kind,
            self_id="",
            parent_chat_key="",
            parent_run_id="",
            cause_run_id="",
            root_run_id="",
            confirmer=None,
            event=None,
        )
        return await self.execute(ctx, operation, text=text)

    @classmethod
    async def observe_delivery(cls, sdk: Any, status: str) -> None:
        """记录当前宿主的实际发送结果。"""
        scope = cls.current()
        if scope is not None and scope.runtime.main.sdk is sdk:
            await scope.runtime.note_delivery(status)

    @classmethod
    async def observe(cls, event_type: str, data: dict[str, Any]) -> None:
        """在当前运行中追加不含模型正文的结构化观测。"""
        scope = cls.current()
        if scope is not None:
            await scope.runtime.emit(event_type, scope.run.id, data)

    async def emit(self, event_type: str, run_id: str, data: dict[str, Any]) -> None:
        """更新业务摘要并向同一事件源写入观测。"""
        row = self._rows.get(run_id)
        if row is not None:
            if event_type == "run.note" and data.get("kind") in {"context", "retrieval", "tool_injection"}:
                row[str(data["kind"])] = {key: value for key, value in data.items() if key != "kind"}
            if event_type == "model.call" and data.get("phase") == "end":
                row["model_calls"] = int(row.get("model_calls") or 0) + 1
                usage = data.get("usage") or {}
                if usage and ("total_tokens" in usage or "prompt_tokens" in usage and "completion_tokens" in usage):
                    row["observed_tokens"] = int(row.get("observed_tokens") or 0) + int(usage.get("total_tokens", int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)))
                    row["usage_known_calls"] = int(row.get("usage_known_calls") or 0) + 1
                cost = data.get("estimated_cost")
                if isinstance(cost, (int, float)):
                    row["estimated_cost"] = float(row.get("estimated_cost") or 0) + cost
                    row["priced_calls"] = int(row.get("priced_calls") or 0) + 1
        await self.events.emit(event_type, run_id, data)

    async def _capture(self, event: RunEvent) -> None:
        if event.type in self._ephemeral:
            return
        run = self.runs.get(event.run_id)
        if run is not None:
            await self._record(run)

    async def _record(self, run: Run) -> None:
        async with self._lock:
            if self._closed:
                return
            row = self._rows.setdefault(run.id, {})
            parent_id = row.get("parent_id", run.parent_id)
            row.update(run.summary())
            row["parent_id"] = parent_id
            row["stages"] = dict(run.stages)
            row["platform"] = run.request.platform
            row["detail_type"] = run.request.detail_type
            row["updated_at"] = time.time()
            events = [event.to_dict() for event in self.events.events(run.id) if event.type not in self._ephemeral][-EXECUTION_EVENTS_MAX:]
            await self.main.sdk.storage.aset(EXECUTION_RECORD_PREFIX + run.id, {"run": dict(row), "events": events})
            await self._save_index()

    async def _save_index(self) -> None:
        finished = sorted(
            (row for row in self._rows.values() if row.get("id") and row.get("state") not in {"queued", "running", "waiting"}),
            key=lambda row: float(row.get("created_at") or 0),
        )
        for row in finished[:max(0, len(finished) - EXECUTION_HISTORY_MAX)]:
            run_id = str(row["id"])
            self._rows.pop(run_id, None)
            await self.main.sdk.storage.adelete(EXECUTION_RECORD_PREFIX + run_id)
            self.events.forget(run_id)
        await self.main.sdk.storage.aset(EXECUTION_INDEX_KEY, list(self._rows.values()))

    async def listing(self, *, chat_key: str = "", root_id: str = "") -> list[dict[str, Any]]:
        """返回按创建时间倒序排列的轻量运行摘要。"""
        await self.start()
        rows = []
        for stored in self._rows.values():
            if not stored.get("id"):
                continue
            if (chat_key and stored.get("chat_key") != chat_key) or (root_id and stored.get("root_id") != root_id):
                continue
            row = dict(stored)
            run = self.runs.get(str(row["id"]))
            if run is not None:
                parent_id = row.get("parent_id", "")
                row.update(run.summary())
                row["parent_id"] = parent_id
                row["stages"] = dict(run.stages)
                pending = self.interactions.pending(run.id)
                if pending is not None:
                    row["interaction"] = {**pending.request.to_dict(), "id": pending.id}
            rows.append(row)
        return sorted(rows, key=lambda row: float(row.get("created_at") or 0), reverse=True)

    def view(self, run_id: str) -> dict[str, Any] | None:
        """读取当前运行状态，不执行存储写入。"""
        stored = self._rows.get(run_id)
        if stored is None:
            return None
        row = dict(stored)
        run = self.runs.get(run_id)
        if run is not None:
            parent_id = row.get("parent_id", "")
            row.update(run.summary())
            row["parent_id"] = parent_id
            row["stages"] = dict(run.stages)
            pending = self.interactions.pending(run_id)
            if pending is not None:
                row["interaction"] = {**pending.request.to_dict(), "id": pending.id}
        return row

    async def detail(self, run_id: str) -> dict[str, Any] | None:
        """读取一个运行的持久化摘要与事件。"""
        await self.start()
        if self.runs.get(run_id) is not None:
            return {"run": self.view(run_id), "events": [event.to_dict() for event in self.events.events(run_id) if event.type not in self._ephemeral]}
        record = await self.main.sdk.storage.aget(EXECUTION_RECORD_PREFIX + run_id, None)
        return dict(record) if isinstance(record, dict) else None

    async def shutdown(self) -> None:
        """取消本宿主的运行，停止退出后的记录写入。"""
        if self._closing:
            return
        self._closing = True
        current = asyncio.current_task()
        tasks = {run.task for run in self.runs.active() if run.task is not None and run.task is not current and not run.task.done()}
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.wait(tasks, timeout=EXECUTION_SHUTDOWN_SECS)
        for run in self.runs.active():
            if run.task is current:
                continue
            await self.runs.interrupt(run, error="module unloaded")
            await self._record(run)
        self._closed = True

    def cancel(self, run_id: str) -> bool:
        """仅取消指定运行，不隐式取消其它分支。"""
        run = self.runs.get(run_id)
        return self.runs.cancel(run) if run is not None else False
