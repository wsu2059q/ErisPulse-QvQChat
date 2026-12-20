"""运维 API：定时任务与熔断。"""

from __future__ import annotations

import json

from ..host import DashboardHost
from ...shared import texts, utils
from .common import AUDIT_STORAGE_KEY


class TasksApiMixin(DashboardHost):
    async def tasks_get(self, request):
        raw_tasks = await self.main.scheduler.list()
        raw_runs = list(await self.main.scheduler.runs())
        last_status: dict[str, str] = {}
        for run in reversed(raw_runs):
            tid = str(run.get("task_id") or "")
            if tid:
                last_status.setdefault(tid, str(run.get("status") or ""))
        tasks = []
        for task in raw_tasks:
            item = dict(task)
            item["enabled"] = bool(task.get("enabled", True))
            item["jitter_minutes"] = float(task.get("jitter_minutes") or 0)
            item["next_run"] = float(task.get("next_run", 0) or 0)
            item["next_formatted"] = utils.format_ts(float(task.get("next_run", 0)))
            if task.get("last_run"):
                item["last_formatted"] = utils.format_ts(float(task.get("last_run") or 0))
            item["last_status"] = last_status.get(str(task.get("id")), "")
            tasks.append(item)
        runs = [
            {**run, "at_formatted": utils.format_ts(float(run.get("at") or 0))}
            for run in reversed(raw_runs)
        ]
        summary = {
            "total": len(tasks),
            "enabled": sum(1 for item in tasks if item["enabled"]),
            "paused": sum(1 for item in tasks if not item["enabled"]),
            "failing": sum(1 for item in tasks if item.get("last_status") == "error"),
        }
        return {"tasks": tasks, "runs": runs, "summary": summary}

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
        if "enabled" in body:
            spec["enabled"] = bool(body.get("enabled"))
        if body.get("jitter_minutes") is not None:
            try:
                spec["jitter_minutes"] = max(0.0, float(body.get("jitter_minutes") or 0))
            except (TypeError, ValueError):
                return ({"error": "jitter_minutes invalid"}, 400)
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

    async def tasks_toggle(self, request):
        """暂停/恢复任务调度；系统内置任务由配置键管理，不在此处切换。"""
        body = await request.json() or {}
        task_id = str(body.get("id") or "")
        if not task_id:
            return ({"error": "id required"}, 400)
        current = next(
            (t for t in await self.main.scheduler.list() if str(t.get("id")) == task_id),
            None,
        )
        if current is None:
            return ({"error": "task not found"}, 404)
        if str(current.get("task_kind") or "") in ("profile_consolidate", "storage_maintain"):
            return ({"error": "system task is config-managed"}, 400)
        enabled = bool(body.get("enabled", True))
        task = await self.main.scheduler.set_enabled(task_id, enabled)
        if task is None:
            return ({"error": "task not found"}, 404)
        await self.main.audit("tasks_toggle", {"id": task_id, "enabled": enabled})
        return {"ok": True, "task": task}

    async def breakers_get(self, request):
        return {"breakers": self.main.pool.breaker_state()}

    async def breakers_reset(self, request):
        body = await request.json() or {}
        cleared = self.main.pool.breaker_reset(str(body.get("model") or ""))
        return {"ok": True, "cleared": cleared}
