"""Dashboard 定时任务接口。"""
import asyncio

from QvQChat.dashboard.manager import DashboardManager

from fakes import FakeMain


class _Request:
    def __init__(self, body):
        self._body = body

    async def json(self):
        return self._body


async def test_tasks_run_fires_the_saved_task():
    main = FakeMain()
    manager = DashboardManager(main)
    saved = await manager.tasks_save(_Request({
        "name": "manual", "schedule": "every:1h", "prompt": "run me now",
        "platform": "test", "target_type": "user", "target_id": "7",
    }))
    assert saved["ok"] is True

    resp = await manager.tasks_run(_Request({"id": saved["task"]["id"]}))
    assert resp == {"ok": True, "name": "manual"}
    await asyncio.sleep(0.05)
    assert [task["prompt"] for task in main.tasks_fired] == ["run me now"]


async def test_tasks_run_unknown_task():
    manager = DashboardManager(FakeMain())
    assert await manager.tasks_run(_Request({"id": "missing"})) == ({"error": "task not found"}, 404)
