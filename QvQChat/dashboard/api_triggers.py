"""触发器控制台接口：列表、保存、删除、启停与提示词预览。"""

from __future__ import annotations

from .host import DashboardHost
from ..shared import utils


class TriggersApiMixin(DashboardHost):
    """触发器 API（依赖宿主提供 self.main）。"""

    def _trigger_manager(self):
        return getattr(self.main, "triggers", None)

    async def triggers_get(self, request):
        manager = self._trigger_manager()
        if manager is None:
            return {"triggers": [], "runs": []}
        records = []
        for item in await manager.list():
            row = dict(item)
            if row.get("last_run"):
                row["last_formatted"] = utils.format_ts(float(row.get("last_run") or 0))
            records.append(row)
        runs = [
            {**run, "at_formatted": utils.format_ts(float(run.get("at") or 0))}
            for run in reversed(await manager.runs())
        ]
        return {"triggers": records, "runs": runs}

    async def triggers_save(self, request):
        manager = self._trigger_manager()
        if manager is None:
            return ({"error": "triggers unavailable"}, 503)
        body = await request.json()
        if not isinstance(body, dict):
            return ({"error": "body required"}, 400)
        try:
            record = await manager.save(body, source="console")
        except ValueError as e:
            return ({"error": str(e)}, 400)
        await self.main.audit("triggers_save", {"id": record["id"], "name": record["name"]})
        return {"ok": True, "trigger": record}

    async def triggers_delete(self, request):
        manager = self._trigger_manager()
        if manager is None:
            return ({"error": "triggers unavailable"}, 503)
        body = await request.json()
        trigger_id = str((body or {}).get("id") or "")
        try:
            ok = await manager.delete(trigger_id, source="console")
        except ValueError as e:
            return ({"error": str(e)}, 400)
        if ok:
            await self.main.audit("triggers_delete", {"id": trigger_id})
        return {"ok": ok}

    async def triggers_toggle(self, request):
        manager = self._trigger_manager()
        if manager is None:
            return ({"error": "triggers unavailable"}, 503)
        body = await request.json()
        trigger_id = str((body or {}).get("id") or "")
        enabled = bool((body or {}).get("enabled", True))
        record = await manager.set_enabled(trigger_id, enabled)
        if record is None:
            return ({"error": "trigger not found"}, 404)
        await self.main.audit("triggers_toggle", {"id": trigger_id, "enabled": enabled})
        return {"ok": True, "trigger": record}

    async def triggers_preview(self, request):
        manager = self._trigger_manager()
        if manager is None:
            return ({"error": "triggers unavailable"}, 503)
        body = await request.json()
        trigger_id = str((body or {}).get("id") or "")
        draft = (body or {}).get("trigger")
        if not isinstance(draft, dict):
            draft = next((item for item in await manager.list() if item.get("id") == trigger_id), None)
        if not isinstance(draft, dict):
            return ({"error": "trigger not found"}, 404)
        return manager.preview(
            draft,
            text=str((body or {}).get("text") or ""),
            chat_key=str((body or {}).get("chat_key") or "onebot11:group:1"),
            sender_id=str((body or {}).get("sender_id") or "10001"),
            sender_name=str((body or {}).get("sender_name") or "User"),
        )
