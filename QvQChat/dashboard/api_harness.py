"""Harness 观测与运营域 API：注册表总览、单个扩展的权限与贡献、批准与启停。"""

from __future__ import annotations

from typing import Any, Final

from .host import DashboardHost
from ..shared.constants import EXECUTION_API_PAGE_DEFAULT, EXECUTION_API_PAGE_MAX
from ..core import ExtensionNotFoundError, ExtensionState
from ..core.constants import HARNESS_API_MAJOR
from ..extensions.host import (
    POLICY_CONFIG_APPROVED,
    POLICY_CONFIG_DISABLED,
    ExtensionHost,
)
from .api_common import ApiError, api_handler, read_json, sget

__all__ = ["HarnessApiMixin"]

CONFIG_OWNER: Final[str] = "QvQChat."

AUDIT_APPROVE: Final[str] = "extension_approve"
AUDIT_ENABLE: Final[str] = "extension_enable"
AUDIT_DISABLE: Final[str] = "extension_disable"


class HarnessApiMixin(DashboardHost):
    """依赖宿主提供 self.main / self.sdk / self._query。"""

    @api_handler
    async def registry_get(self, request) -> dict[str, Any]:
        """注册表总览：全部扩展的状态摘要与审批、停用名单的当前取值。"""
        host: ExtensionHost = self.main.extensions
        policy = host.policy_from_config(self.main.cfg, self.main.logger)
        return {
            "extensions": host.registry.status(),
            "api_major": HARNESS_API_MAJOR,
            "policy": {
                "approval": policy.approval,
                "approved": sorted(policy.approved),
                "denied": policy.describe_denied(),
                "disabled": self._names(getattr(self.main.cfg, POLICY_CONFIG_DISABLED, ())),
            },
        }

    @api_handler
    async def runs_get(self, request) -> dict[str, Any]:
        """分页读取统一运行摘要。"""
        rows = await self.main.execution.listing(chat_key=str(self._query(request, "chat_key") or ""), root_id=str(self._query(request, "root_id") or ""))
        try:
            limit = max(1, min(EXECUTION_API_PAGE_MAX, int(self._query(request, "limit") or EXECUTION_API_PAGE_DEFAULT)))
            start = max(0, int(self._query(request, "start") or 0))
        except ValueError:
            raise ApiError("invalid pagination", 400) from None
        return {"runs": rows[start:start + limit], "total": len(rows), "stream_id": self.main.execution.stream_id}

    @api_handler
    async def runs_detail(self, request) -> dict[str, Any]:
        """读取一个运行及其结构化观测事件。"""
        record = await self.main.execution.detail(str(self._query(request, "id") or ""))
        if record is None:
            raise ApiError("run not found", 404)
        return record

    @api_handler
    async def runs_cancel(self, request) -> dict[str, Any]:
        """取消指定运行，关联分支保持原状态。"""
        body = await read_json(request)
        return {"ok": self.main.execution.cancel(sget(body, "id"))}

    @api_handler
    async def runs_answer(self, request) -> dict[str, Any]:
        """回答指定的待确认事项，拒绝已过期或已替换的请求。"""
        from ..core.interaction import InteractionReply

        body = await read_json(request)
        run_id = sget(body, "id")
        pending = self.main.execution.interactions.pending(run_id)
        if pending is None or pending.id != sget(body, "interaction_id"):
            raise ApiError("interaction expired", 409)
        answer = body.get("confirmed")
        if not isinstance(answer, bool):
            raise ApiError("confirmed must be a boolean", 400)
        return {"ok": self.main.execution.interactions.resolve(run_id, InteractionReply(confirmed=answer, user_id="dashboard"))}

    async def events_subscribe(self, request):
        """统一事件流：连接快照、状态增量和有界订阅。"""
        import asyncio
        import json
        from starlette.responses import StreamingResponse
        from ..shared.constants import EXECUTION_EVENT_HEARTBEAT_SECS

        execution = self.main.execution
        event_types = ("run.created", "run.state", "run.stage", "run.finished", "run.tool", "model.call", "run.interaction", "run.interaction.resolved", "run.note", "session.changed", "todo.changed", "inbox.changed", "usage.changed", "task.changed")

        async def stream():
            subscription = execution.events.subscribe(types=event_types)
            try:
                snapshot = await execution.listing()
                position = execution.events.position
                payload = {"runs": snapshot, "stream_id": execution.stream_id, "seq": position}
                yield "event: snapshot\ndata: " + json.dumps(payload, ensure_ascii=False) + "\n\n"
                while True:
                    try:
                        event = await asyncio.wait_for(subscription.queue.get(), timeout=EXECUTION_EVENT_HEARTBEAT_SECS)
                    except asyncio.TimeoutError:
                        yield ": heartbeat\n\n"
                        continue
                    if subscription.dropped:
                        subscription.dropped = 0
                        payload = {"runs": await execution.listing(), "stream_id": execution.stream_id, "seq": execution.events.position}
                        position = payload["seq"]
                        yield "event: snapshot\ndata: " + json.dumps(payload, ensure_ascii=False) + "\n\n"
                    if event.seq <= position:
                        continue
                    position = event.seq
                    change = {**event.to_dict(), "run": execution.view(event.run_id)}
                    yield "event: change\ndata: " + json.dumps(change, ensure_ascii=False) + "\n\n"
            finally:
                execution.events.unsubscribe(subscription)

        return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Content-Encoding": "identity"})

    @api_handler
    async def registry_detail(self, request) -> dict[str, Any]:
        """单个扩展的清单、逐项权限授予结果、已发布的工具与其它贡献。"""
        registry = self.main.extensions.registry
        entry = self._entry(str(self._query(request, "id") or ""))
        granted = {item.value for item in entry.grant.granted}
        return {
            "extension": entry.status(),
            "permissions": [
                {"name": name, "granted": name in granted}
                for name in sorted(item.value for item in entry.manifest.permissions)
            ],
            "tools": [
                {**record.spec.to_dict(), "withheld": record.withheld}
                for record in registry.tools(available_only=False)
                if record.owner == entry.manifest.id
            ],
            "contributions": entry.contributions.to_dict(),
        }

    @api_handler
    async def registry_approve(self, request) -> dict[str, Any]:
        """批准一个等待审批的扩展：写入已批准名单并重新评估。"""
        body = await read_json(request)
        extension_id = sget(body, "id")
        if self._entry(extension_id).state is not ExtensionState.PENDING_APPROVAL:
            raise ApiError(f"extension is not pending approval: {extension_id}", 409)
        approved = self._names(getattr(self.main.cfg, POLICY_CONFIG_APPROVED, ()))
        if extension_id not in approved:
            approved.append(extension_id)
        changes = await self._apply_list(POLICY_CONFIG_APPROVED, approved)
        await self.main.audit(AUDIT_APPROVE, {"id": extension_id, "changes": changes})
        return {"ok": True, "state": self._entry(extension_id).state.value, "changes": changes}

    @api_handler
    async def registry_enable(self, request) -> dict[str, Any]:
        """解除一个扩展的停用：从停用名单移除并重新评估。"""
        return await self._set_disabled(request, False)

    @api_handler
    async def registry_disable(self, request) -> dict[str, Any]:
        """停用一个扩展：写入停用名单并重新评估。"""
        return await self._set_disabled(request, True)

    async def _set_disabled(self, request, disabled: bool) -> dict[str, Any]:
        body = await read_json(request)
        extension_id = sget(body, "id")
        self._entry(extension_id)
        names = self._names(getattr(self.main.cfg, POLICY_CONFIG_DISABLED, ()))
        listed = extension_id in names
        if disabled and not listed:
            names.append(extension_id)
        elif not disabled and listed:
            names.remove(extension_id)
        changes = await self._apply_list(POLICY_CONFIG_DISABLED, names)
        await self.main.audit(AUDIT_DISABLE if disabled else AUDIT_ENABLE, {"id": extension_id, "changes": changes})
        return {"ok": True, "state": self._entry(extension_id).state.value, "changes": changes}

    def _entry(self, extension_id: str) -> Any:
        try:
            return self.main.extensions.registry.get(extension_id)
        except ExtensionNotFoundError as e:
            raise ApiError(str(e), 404) from None

    async def _apply_list(self, key: str, value: list[str]) -> dict[str, str]:
        self.sdk.config.setConfig(f"{CONFIG_OWNER}{key}", value)
        host: ExtensionHost = self.main.extensions
        return await host.apply_policy({key: value})

    @staticmethod
    def _names(value: Any) -> list[str]:
        if isinstance(value, str):
            value = [value]
        return [str(item) for item in (value or ()) if str(item)]
