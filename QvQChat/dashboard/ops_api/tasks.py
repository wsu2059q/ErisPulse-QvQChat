"""运维 API：定时任务与熔断。"""

from __future__ import annotations

import json

from ..host import DashboardHost
from ...shared import texts, utils
from .common import AUDIT_STORAGE_KEY


class TasksApiMixin(DashboardHost):
    async def tasks_get(self, request):
        tasks = []
        for task in await self.main.scheduler.list():
            item = dict(task)
            item["next_run"] = float(task.get("next_run", 0) or 0)
            item["next_formatted"] = utils.format_ts(float(task.get("next_run", 0)))
            if task.get("last_run"):
                item["last_formatted"] = utils.format_ts(float(task.get("last_run") or 0))
            tasks.append(item)
        runs = [
            {**run, "at_formatted": utils.format_ts(float(run.get("at") or 0))}
            for run in reversed(await self.main.scheduler.runs())
        ]
        return {"tasks": tasks, "runs": runs}

    async def tasks_save(self, request):
        """创建/编辑定时任务（复用 scheduler.add 的校验链；id 存在即更新）。"""
        from ...shared.utils import parse_schedule

        body = await request.json()
        if not isinstance(body, dict):
            return ({"error": "body required"}, 400)
        task_id = str(body.get("id") or "")
        try:
            parsed = parse_schedule(str(body.get("schedule") or ""))
        except ValueError as e:
            return ({"error": f"schedule invalid: {e}"}, 400)
        existing = await self.main.scheduler.list()
        if task_id:
            known = {t.get("id") for t in existing}
            if task_id not in known:
                return ({"error": "task not found"}, 404)
        spec = {
            "name": str(body.get("name") or "task"),
            "schedule": parsed,
            "schedule_raw": str(body.get("schedule") or ""),
            "platform": str(body.get("platform") or ""),
            "target_type": str(body.get("target_type") or "user"),
            "target_id": str(body.get("target_id") or ""),
            "prompt": str(body.get("prompt") or ""),
            "persona": str(body.get("persona") or ""),
            "account": str(body.get("account") or ""),
            "chat_key": str(body.get("chat_key") or ""),
            "model": str(body.get("model") or ""),
            "task_kind": str(body.get("task_kind") or ""),
        }
        if task_id:
            spec["id"] = task_id
        task = await self.main.scheduler.add(spec)
        await self.main.audit("tasks_save", {"id": task["id"], "name": task.get("name", "")})
        return {"ok": True, "task": task}

    async def tasks_run(self, request):
        """手动触发一次任务（不改下次计划时间）。"""
        body = await request.json()
        task_id = str((body or {}).get("id") or "")
        name = await self.main.scheduler.run_now(task_id)
        if not name:
            return ({"error": "task not found"}, 404)
        await self.main.audit("tasks_run", {"id": task_id, "name": name})
        return {"ok": True, "name": name}

    async def tasks_delete(self, request):
        body = await request.json()
        ok = await self.main.scheduler.cancel(str((body or {}).get("id") or ""))
        return {"ok": ok}

    async def breakers_get(self, request):
        return {"breakers": self.main.pool.breaker_state()}

    async def breakers_reset(self, request):
        body = await request.json() or {}
        cleared = self.main.pool.breaker_reset(str(body.get("model") or ""))
        return {"ok": True, "cleared": cleared}
