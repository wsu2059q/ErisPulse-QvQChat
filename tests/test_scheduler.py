import asyncio
import time
from types import SimpleNamespace
from typing import ClassVar

from QvQChat.runtime.scheduler import TASK_FIRE_CONCURRENCY, Scheduler
from QvQChat.shared.constants import TASK_INVALID_SCHEDULE_WARN_COOLDOWN_SECS
from QvQChat.shared.utils import parse_schedule

from fakes import FakeMain


def make_scheduler(catalog=None):
    main = FakeMain(catalog=catalog)
    main.registry = None
    return main, Scheduler(main)


async def settle(main):
    """等待后台触发的任务收敛完成。"""
    pending = [task for task in getattr(main, "spawned", []) if not task.done()]
    if pending:
        await asyncio.gather(*pending, return_exceptions=True)


async def test_add_task_computes_next_run():
    _main, scheduler = make_scheduler()
    task = await scheduler.add(
        {
            "name": "demo",
            "schedule": parse_schedule("in:30m"),
            "schedule_raw": "in:30m",
            "platform": "test",
            "target_type": "user",
            "target_id": "1",
            "prompt": "say hi",
        }
    )
    assert task["next_run"] > time.time() + 29 * 60
    assert len(await scheduler.list()) == 1


async def test_cancel_task():
    _main, scheduler = make_scheduler()
    task = await scheduler.add({"name": "x", "schedule": parse_schedule("every:1h"), "schedule_raw": "every:1h"})
    assert await scheduler.cancel(task["id"]) is True
    assert await scheduler.list() == []
    assert await scheduler.cancel("missing") is False


async def test_tick_fires_due_once_task():
    main, scheduler = make_scheduler()
    await scheduler.add(
        {
            "name": "once",
            "schedule": {"type": "once", "delay": -10},
            "schedule_raw": "in:0s",
            "platform": "test",
            "target_type": "user",
            "target_id": "7",
            "prompt": "fire me",
        }
    )
    await scheduler._tick()
    await settle(main)
    assert len(main.tasks_fired) == 1
    assert await scheduler.list() == []


async def test_tick_reschedules_interval_task():
    _main, scheduler = make_scheduler()
    await scheduler.add(
        {
            "name": "loop",
            "schedule": {"type": "interval", "seconds": 600},
            "schedule_raw": "every:10m",
        }
    )
    before = (await scheduler.list())[0]["next_run"]
    await scheduler._tick()
    after = (await scheduler.list())[0]["next_run"]
    assert after > before - 1
    assert after > time.time()


async def test_delegation_to_cron_module():
    registered = {}

    class FakeCron:
        def cron(self, expression, **kwargs):
            registered["expr"] = expression
            registered.update(kwargs)
            return "cron-1"

        def interval(self, **kwargs):
            return "iv-1"

        def once(self, **kwargs):
            return "once-1"

    main, scheduler = make_scheduler(catalog={"Cron": []})
    main.sdk.Cron = FakeCron()

    task = await scheduler.add(
        {
            "name": "cronned",
            "schedule": parse_schedule("cron:0 9 * * 1-5"),
            "schedule_raw": "cron:0 9 * * 1-5",
        }
    )
    assert task["managed_by"] == "Cron"
    assert task["cron_ref"] == "cron-1"
    assert registered["expr"] == "0 9 * * 1-5"
    assert registered["callback_data"] == {"qvq_task_id": task["id"]}


async def test_no_delegation_when_module_missing():
    _main, scheduler = make_scheduler(catalog={})
    task = await scheduler.add(
        {"name": "x", "schedule": parse_schedule("cron:0 9 * * *"), "schedule_raw": "cron:0 9 * * *"}
    )
    assert task["managed_by"] == ""


async def test_no_delegation_when_disabled():
    main, scheduler = make_scheduler(catalog={"Cron": []})
    main.cfg.task_use_cron_module = False
    task = await scheduler.add(
        {"name": "x", "schedule": parse_schedule("cron:0 9 * * *"), "schedule_raw": "cron:0 9 * * *"}
    )
    assert task["managed_by"] == ""


async def test_cron_trigger_dispatches_fire():
    main, scheduler = make_scheduler(catalog={})
    task = await scheduler.add(
        {
            "name": "t",
            "schedule": parse_schedule("in:1h"),
            "schedule_raw": "in:1h",
            "platform": "test",
            "target_type": "user",
            "target_id": "1",
            "prompt": "p",
        }
    )
    main.spawned = []

    def spawn(coro):
        main.spawned.append(coro)
        coro.close()

    main.spawn = spawn
    await scheduler._on_cron_trigger({"callback_data": {"qvq_task_id": task["id"]}})
    assert len(main.spawned) == 1
    assert await scheduler.list() == []


async def test_jitter_randomizes_next_run_within_window():
    """jitter_minutes>0：下次触发落在 [计划, 计划+N 分钟) 内且每次重算重新掷点。"""
    _main, scheduler = make_scheduler()
    task = await scheduler.add(
        {
            "name": "jittered",
            "schedule": parse_schedule("every:1h"),
            "schedule_raw": "every:1h",
            "jitter_minutes": 10,
        }
    )
    seen = []
    for _ in range(30):
        seen.append(scheduler._next_with_jitter(task, 1000.0))
    base = 1000.0 + 3600.0
    assert all(base <= t < base + 600 for t in seen), (min(seen), max(seen))
# 随机性：30 次至少出现两个不同值（防实现退化为恒定偏移）
    assert len(set(seen)) > 1


async def test_no_jitter_is_exact():
    _main, scheduler = make_scheduler()
    task = await scheduler.add({"name": "x", "schedule": parse_schedule("every:1h"), "schedule_raw": "every:1h"})
    assert scheduler._next_with_jitter(task, 1000.0) == 1000.0 + 3600.0


async def test_run_now_fires_without_reschedule():
    """手动触发：立即执行一次，不改 next_run 计划。"""
    main, scheduler = make_scheduler()
    task = await scheduler.add(
        {
            "name": "manual",
            "schedule": parse_schedule("every:1h"),
            "schedule_raw": "every:1h",
            "platform": "test",
            "target_type": "user",
            "target_id": "7",
            "prompt": "run me now",
        }
    )
    planned = task["next_run"]
    name = await scheduler.run_now(task["id"])
    assert name == "manual"
    await asyncio.sleep(0.05)
    assert len(main.tasks_fired) == 1
    assert main.tasks_fired[0]["prompt"] == "run me now"
# 计划不变
    after = [t for t in await scheduler.list() if t["id"] == task["id"]]
    assert after and after[0]["next_run"] == planned
    assert await scheduler.run_now("missing") == ""


class TrackingCron:
    """记录 on_trigger 注册与 off_trigger 注销的假 Cron 模块。"""

    def __init__(self):
        self.handlers = []

    def on_trigger(self, handler):
        if handler not in self.handlers:
            self.handlers.append(handler)
        return handler

    def off_trigger(self, handler):
        self.handlers = [h for h in self.handlers if h is not handler]

    def cron(self, expression, **kwargs):
        return "cron-1"

    def interval(self, **kwargs):
        return "iv-1"

    def once(self, **kwargs):
        return "once-1"


async def test_cron_handler_dedupes_across_instances_and_stop_unregisters():
    main = FakeMain(catalog={"Cron": []})
    cron = TrackingCron()
    main.sdk.Cron = cron
    first = Scheduler(main)
    await first.start()
    second = Scheduler(main)
    await second.start()
    assert len(cron.handlers) == 1
    await second.stop()
    assert cron.handlers == []
    await first.stop()
    assert cron.handlers == []


async def test_stop_cancels_the_internal_loop():
    _main, scheduler = make_scheduler()
    await scheduler.start()
    loop_task = scheduler._loop_task
    assert loop_task is not None and not loop_task.done()
    await scheduler.stop()
    assert loop_task.done()


async def test_fire_skips_while_the_same_task_is_already_running():
    main, scheduler = make_scheduler()
    gate = asyncio.Event()
    started = asyncio.Event()
    runs: list[str] = []

    async def slow_run_task(task):
        runs.append(task["id"])
        started.set()
        await gate.wait()

    main.run_task = slow_run_task
    task = await scheduler.add(
        {"name": "slow", "schedule": {"type": "interval", "seconds": 3600}, "schedule_raw": "every:1h"}
    )
    first = asyncio.ensure_future(scheduler._fire(task))
    await started.wait()
    await asyncio.wait_for(scheduler._fire(task), 2.0)
    gate.set()
    await asyncio.wait_for(first, 2.0)
    assert runs == [task["id"]]


BROKEN_TASK = {
    "id": "broken-1",
    "name": "broken",
    "schedule": {"type": "cron", "expr": "not a cron"},
    "schedule_raw": "cron:not a cron",
    "next_run": 0.0,
}


def invalid_schedule_warnings(main) -> int:
    return sum(1 for _, args in main.logger.records if "invalid schedule" in " ".join(map(str, args)))


def pin_monotonic(monkeypatch, value_fn) -> None:
    """把 scheduler 模块看到的 monotonic 时钟固定为 value_fn()，不影响事件循环。"""
    from QvQChat.runtime import scheduler as scheduler_module

    stub = SimpleNamespace(monotonic=value_fn, strftime=time.strftime)
    monkeypatch.setattr(scheduler_module, "time", stub)


async def test_tick_keeps_tasks_with_an_invalid_schedule():
    main, scheduler = make_scheduler()
    await main.sdk.storage.aset("QvQChat:tasks", [dict(BROKEN_TASK)])
    await scheduler._tick()
    ids = [t["id"] for t in await scheduler.list()]
    assert ids == ["broken-1"]
    assert invalid_schedule_warnings(main) == 1


async def test_invalid_schedule_warns_right_after_boot(monkeypatch):
    """monotonic 时钟距开机不足一个冷却期时，首个 tick 同样输出告警。"""
    pin_monotonic(monkeypatch, lambda: 5.0)
    main, scheduler = make_scheduler()
    await main.sdk.storage.aset("QvQChat:tasks", [dict(BROKEN_TASK)])
    await scheduler._tick()
    assert invalid_schedule_warnings(main) == 1


async def test_invalid_schedule_warning_is_cooled_down(monkeypatch):
    clock = {"now": 1000.0}
    pin_monotonic(monkeypatch, lambda: clock["now"])
    main, scheduler = make_scheduler()
    await main.sdk.storage.aset("QvQChat:tasks", [dict(BROKEN_TASK)])
    await scheduler._tick()
    await scheduler._tick()
    assert invalid_schedule_warnings(main) == 1
    clock["now"] += TASK_INVALID_SCHEDULE_WARN_COOLDOWN_SECS + 1
    await scheduler._tick()
    assert invalid_schedule_warnings(main) == 2


async def test_unload_stops_the_scheduler():
    from QvQChat.runtime.lifecycle import LifecycleMixin

    main = FakeMain(catalog={"Cron": []})
    cron = TrackingCron()
    main.sdk.Cron = cron

    async def close_all():
        return None

    class Host:
        _singleton: ClassVar[object] = None

        def __init__(self):
            self.triggers = None
            self.mcp = SimpleNamespace(close_all=close_all)
            self.rt = SimpleNamespace(pending={})
            self.takeover = {}
            self.extensions = None
            self.logger = main.logger

    host = Host()
    host.scheduler = Scheduler(main)
    await host.scheduler.start()
    loop_task = host.scheduler._loop_task
    assert len(cron.handlers) == 1
    assert await LifecycleMixin.on_unload(host, None) is True
    assert cron.handlers == []
    assert loop_task.done()


class DelegationCron:
    """记录创建与取消的假 Cron 模块，用于验证暂停/恢复时的委托生命周期。"""

    def __init__(self):
        self.created = []
        self.cancelled = []

    def cron(self, expression, **kwargs):
        ref = f"cron-{len(self.created) + 1}"
        self.created.append(ref)
        return ref

    def interval(self, **kwargs):
        ref = f"iv-{len(self.created) + 1}"
        self.created.append(ref)
        return ref

    def once(self, **kwargs):
        ref = f"once-{len(self.created) + 1}"
        self.created.append(ref)
        return ref

    def cancel(self, ref):
        self.cancelled.append(ref)


async def test_add_without_enabled_keeps_existing_state_and_jitter():
    _main, scheduler = make_scheduler()
    task = await scheduler.add(
        {
            "name": "jittered",
            "schedule": parse_schedule("every:1h"),
            "schedule_raw": "every:1h",
            "enabled": False,
            "jitter_minutes": 5,
        }
    )
    assert task["enabled"] is False and task["jitter_minutes"] == 5.0
    updated = await scheduler.add(
        {
            "id": task["id"],
            "name": "renamed",
            "schedule": parse_schedule("every:2h"),
            "schedule_raw": "every:2h",
        }
    )
    assert updated["enabled"] is False
    assert updated["jitter_minutes"] == 5.0
    assert updated["name"] == "renamed"


async def test_disabled_task_is_skipped_by_tick_and_cron_trigger():
    main, scheduler = make_scheduler()
    task = await scheduler.add(
        {
            "name": "paused",
            "schedule": parse_schedule("every:1h"),
            "schedule_raw": "every:1h",
            "enabled": False,
        }
    )
    await main.sdk.storage.aset("QvQChat:tasks", [dict(task, next_run=0.0)])
    await scheduler._tick()
    await settle(main)
    assert main.tasks_fired == []
    assert (await scheduler.list())[0]["enabled"] is False

    spawned = []

    def spawn(coro):
        spawned.append(coro)
        coro.close()

    main.spawn = spawn
    await scheduler._on_cron_trigger({"callback_data": {"qvq_task_id": task["id"]}})
    assert spawned == []


async def test_set_enabled_pauses_and_resumes_with_cron_delegation():
    main, scheduler = make_scheduler(catalog={"Cron": []})
    cron = DelegationCron()
    main.sdk.Cron = cron
    task = await scheduler.add(
        {"name": "cronned", "schedule": parse_schedule("cron:0 9 * * *"), "schedule_raw": "cron:0 9 * * *"}
    )
    assert task["managed_by"] == "Cron" and len(cron.created) == 1

    paused = await scheduler.set_enabled(task["id"], False)
    assert paused is not None and paused["enabled"] is False
    assert paused["managed_by"] == "" and paused["cron_ref"] == ""
    assert cron.cancelled == ["cron-1"]

    resumed = await scheduler.set_enabled(task["id"], True)
    assert resumed is not None and resumed["enabled"] is True
    assert resumed["managed_by"] == "Cron" and resumed["cron_ref"] == "cron-2"
    assert resumed["next_run"] > time.time()
    assert await scheduler.set_enabled("missing", True) is None


async def test_disabled_task_is_not_delegated_until_resumed():
    main, scheduler = make_scheduler(catalog={"Cron": []})
    cron = DelegationCron()
    main.sdk.Cron = cron
    task = await scheduler.add(
        {
            "name": "paused-cron",
            "schedule": parse_schedule("cron:0 9 * * *"),
            "schedule_raw": "cron:0 9 * * *",
            "enabled": False,
        }
    )
    assert task["managed_by"] == "" and cron.created == []
    resumed = await scheduler.set_enabled(task["id"], True)
    assert resumed is not None and resumed["managed_by"] == "Cron" and len(cron.created) == 1


async def test_tick_runs_due_tasks_in_background_with_bounded_concurrency():
    """同一批到期任务不串行阻塞 tick，同时并发受上限约束。"""
    main, scheduler = make_scheduler()
    started: list[str] = []
    release = asyncio.Event()

    async def slow(task):
        started.append(task["name"])
        await release.wait()

    main.run_task = slow
    total = TASK_FIRE_CONCURRENCY + 2
    for index in range(total):
        await scheduler.add(
            {
                "name": f"t{index}",
                "schedule": {"type": "interval", "seconds": 3600},
                "schedule_raw": "every:1h",
            }
        )
    tasks = await scheduler.list()
    for task in tasks:
        task["next_run"] = 0
    await main.sdk.storage.aset("QvQChat:tasks", tasks)

    await asyncio.wait_for(scheduler._tick(), 1.0)
    await asyncio.sleep(0.05)
    assert len(started) == TASK_FIRE_CONCURRENCY
    release.set()
    await asyncio.gather(*[task for task in main.spawned if not task.done()], return_exceptions=True)
    assert len(started) == total
