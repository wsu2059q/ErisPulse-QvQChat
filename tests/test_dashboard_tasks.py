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


async def test_tasks_toggle_pauses_and_resumes_task():
    main = FakeMain()
    manager = DashboardManager(main)
    saved = await manager.tasks_save(_Request({"name": "manual", "schedule": "every:1h", "prompt": "p"}))
    task_id = saved["task"]["id"]

    off = await manager.tasks_toggle(_Request({"id": task_id, "enabled": False}))
    assert off["ok"] is True and off["task"]["enabled"] is False
    listed = await manager.tasks_get(_Request(None))
    assert listed["summary"]["paused"] == 1 and listed["tasks"][0]["enabled"] is False

    on = await manager.tasks_toggle(_Request({"id": task_id, "enabled": True}))
    assert on["ok"] is True and on["task"]["enabled"] is True
    assert await manager.tasks_toggle(_Request({"id": "missing", "enabled": True})) == ({"error": "task not found"}, 404)
    assert (await manager.tasks_toggle(_Request({"enabled": True})))[1] == 400


async def test_tasks_toggle_rejects_system_tasks():
    main = FakeMain()
    manager = DashboardManager(main)
    task = await main.scheduler.add(
        {
            "name": "qvq:profile_consolidate",
            "schedule": {"type": "interval", "seconds": 3600},
            "schedule_raw": "every:1h",
            "task_kind": "profile_consolidate",
        }
    )
    result = await manager.tasks_toggle(_Request({"id": task["id"], "enabled": False}))
    assert isinstance(result, tuple) and result[1] == 400


async def test_tasks_save_accepts_jitter_and_enabled():
    main = FakeMain()
    manager = DashboardManager(main)
    saved = await manager.tasks_save(
        _Request({"name": "staggered", "schedule": "every:1h", "jitter_minutes": 15, "enabled": False})
    )
    assert saved["ok"] is True
    assert saved["task"]["jitter_minutes"] == 15.0
    assert saved["task"]["enabled"] is False
    bad = await manager.tasks_save(_Request({"name": "bad", "schedule": "every:1h", "jitter_minutes": "oops"}))
    assert isinstance(bad, tuple) and bad[1] == 400
