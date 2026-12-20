"""流程与角色控制台接口：列表、保存、删除与运行。"""

from __future__ import annotations

from typing import Any

from .api_common import read_json, sget
from .host import DashboardHost
from ..core.errors import FlowError


class FlowsApiMixin(DashboardHost):
    """流程与角色 API（依赖宿主提供 self.main）。"""

    def _flow_runtime(self) -> Any:
        return getattr(self.main, "flows", None)

    async def flows_get(self, request):
        """读取全部流程与角色定义。"""
        runtime = self._flow_runtime()
        if runtime is None:
            return {"flows": [], "roles": []}
        return {
            "flows": [spec.to_dict() for spec in await runtime.flows()],
            "roles": [spec.to_dict() for spec in await runtime.roles()],
        }

    async def flows_save(self, request):
        """新增或覆盖一个流程定义。"""
        runtime = self._flow_runtime()
        if runtime is None:
            return ({"error": "flows unavailable"}, 503)
        body = await read_json(request)
        if not body:
            return ({"error": "flow body required"}, 400)
        try:
            spec = await runtime.save_flow(body)
        except FlowError as e:
            return ({"error": str(e)}, 400)
        await self.main.audit("flows_save", {"id": spec.id, "nodes": len(spec.nodes)})
        return {"ok": True, "flow": spec.to_dict()}

    async def flows_delete(self, request):
        """删除一个流程定义。"""
        runtime = self._flow_runtime()
        if runtime is None:
            return ({"error": "flows unavailable"}, 503)
        body = await read_json(request)
        flow_id = sget(body, "id")
        ok = await runtime.delete_flow(flow_id)
        await self.main.audit("flows_delete", {"id": flow_id, "ok": ok})
        return {"ok": ok}

    async def roles_save(self, request):
        """新增或覆盖一个角色定义。"""
        runtime = self._flow_runtime()
        if runtime is None:
            return ({"error": "flows unavailable"}, 503)
        body = await read_json(request)
        if not body:
            return ({"error": "role body required"}, 400)
        try:
            spec = await runtime.save_role(body)
        except FlowError as e:
            return ({"error": str(e)}, 400)
        await self.main.audit("roles_save", {"id": spec.id})
        return {"ok": True, "role": spec.to_dict()}

    async def roles_delete(self, request):
        """删除一个角色定义。"""
        runtime = self._flow_runtime()
        if runtime is None:
            return ({"error": "flows unavailable"}, 503)
        body = await read_json(request)
        role_id = sget(body, "id")
        ok = await runtime.delete_role(role_id)
        await self.main.audit("roles_delete", {"id": role_id, "ok": ok})
        return {"ok": ok}

    async def flows_run(self, request):
        """运行一个流程并返回逐步结果。"""
        runtime = self._flow_runtime()
        if runtime is None:
            return ({"error": "flows unavailable"}, 503)
        body = await read_json(request)
        flow_id = sget(body, "id")
        raw_input = body.get("input")
        inputs = raw_input if isinstance(raw_input, dict) else {}
        try:
            result = await runtime.run(flow_id, inputs=inputs, chat_key=sget(body, "chat_key"), user_id=sget(body, "user_id"))
        except FlowError as e:
            return ({"error": str(e)}, 400)
        await self.main.audit("flows_run", {"id": flow_id, "run_id": result.run_id})
        return {
            "ok": True,
            "flow_id": result.flow_id,
            "run_id": result.run_id,
            "text": result.text,
            "steps": result.steps,
        }
