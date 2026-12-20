"""内置定时任务管理：ensure 幂等；配置热更新按变更前后快照判断是否对齐，对齐在后台任务中完成。"""

import asyncio
import types

from fakes import FakeMain
from QvQChat.Main import Main
from QvQChat.shared.constants import BUILTIN_TASK_CONFIG_KEYS


def make_main(**overrides):
    main = FakeMain(**overrides)
    return main


def _builtin_config(main):
    return types.SimpleNamespace(**{key: getattr(main.cfg, key) for key in BUILTIN_TASK_CONFIG_KEYS})


async def _profile_tasks(main):
    return [t for t in await main.scheduler.list() if t.get("task_kind") == "profile_consolidate"]


async def _settle(main):
    await asyncio.gather(*main.spawned)
    main.spawned.clear()


async def test_ensure_profile_task_idempotent():
    main = make_main()
    t1 = await main.scheduler.ensure_profile_task()
    assert t1 is not None
    t2 = await main.scheduler.ensure_profile_task()
    assert t2 is None
    tasks = await main.scheduler.list()
    assert len([t for t in tasks if t.get("task_kind") == "profile_consolidate"]) == 1
    assert tasks[0]["id"] == t1["id"]


async def test_ensure_updates_period_keeping_id():
    main = make_main()
    t1 = await main.scheduler.ensure_storage_maintain_task()
    main.cfg.storage_maintain_hours = 12
    t2 = await main.scheduler.ensure_storage_maintain_task()
    assert t2 is not None and t2["id"] == t1["id"]
    assert t2["schedule_raw"] == "every:12h"
    assert len(await main.scheduler.list()) == 1


async def test_ensure_disabled_or_zero_keeps_absent():
    main = make_main(storage_auto_maintain=False)
    assert await main.scheduler.ensure_storage_maintain_task() is None
    main2 = make_main(storage_maintain_hours=0)
    assert await main2.scheduler.ensure_storage_maintain_task() is None
    main3 = make_main(profile_enabled=False)
    assert await main3.scheduler.ensure_profile_task() is None


async def test_on_config_update_is_synchronous_and_returns_none():
    """框架同步调用回调且不等待结果：回调返回 None，任务对齐在 spawn 的后台任务中完成。"""
    main = make_main()
    await main.scheduler.ensure_profile_task()
    main.cfg.profile_consolidate_hours = 12
    result = Main.on_config_update(main, None, _builtin_config(main))
    assert result is None
    assert len(main.spawned) == 1
    await _settle(main)
    tasks = await _profile_tasks(main)
    assert tasks[0]["schedule_raw"] == "every:12h"


async def test_on_config_update_without_snapshot_is_idempotent():
    """通知未携带变更前快照（old=None）：总是对齐，周期未变时不重建任务。"""
    main = make_main()
    t1 = await main.scheduler.ensure_profile_task()
    Main.on_config_update(main, None, _builtin_config(main))
    await _settle(main)
    tasks = await _profile_tasks(main)
    assert len(tasks) == 1 and tasks[0]["id"] == t1["id"]
    assert tasks[0]["schedule_raw"] == "every:6h"


async def test_on_config_update_reconciles_on_real_change():
    """相关配置项实际变化：生效配置已是新值（cfg 实时读取）时仍按新周期更新，且保持任务 id。"""
    main = make_main()
    t1 = await main.scheduler.ensure_profile_task()
    old = _builtin_config(main)
    main.cfg.profile_consolidate_hours = 12
    Main.on_config_update(main, old, _builtin_config(main))
    await _settle(main)
    tasks = await _profile_tasks(main)
    assert len(tasks) == 1 and tasks[0]["id"] == t1["id"]
    assert tasks[0]["schedule_raw"] == "every:12h"


async def test_on_config_update_skips_when_builtin_keys_unchanged():
    """有变更前快照且相关配置项都没变：不触发对齐。"""
    main = make_main()
    await main.scheduler.ensure_profile_task()
    Main.on_config_update(main, _builtin_config(main), _builtin_config(main))
    assert main.spawned == []


async def test_on_config_update_accepts_mapping_snapshots():
    """变更前后配置以字典形态传入：按字典读取配置项。"""
    main = make_main()
    await main.scheduler.ensure_profile_task()
    main.cfg.storage_maintain_hours = 12
    Main.on_config_update(main, {"storage_maintain_hours": 24}, {"storage_maintain_hours": 12})
    await _settle(main)
    storage = [t for t in await main.scheduler.list() if t.get("task_kind") == "storage_maintain"]
    assert len(storage) == 1 and storage[0]["schedule_raw"] == "every:12h"
    assert (await _profile_tasks(main))[0]["schedule_raw"] == "every:6h"


async def test_on_config_update_tolerates_none_new():
    """变更后配置缺失：不做任何处理。"""
    main = make_main()
    await main.scheduler.ensure_profile_task()
    before = await main.scheduler.list()
    assert Main.on_config_update(main, None, None) is None
    assert main.spawned == []
    assert await main.scheduler.list() == before


def test_on_config_update_before_load_is_a_noop():
    """模块尚未装载（定时任务管理器不存在）：不做任何处理。"""
    bare = types.SimpleNamespace()
    assert Main.on_config_update(bare, None, types.SimpleNamespace()) is None


async def test_storage_maintain_cleans_expired_legacy_uploads(tmp_path, monkeypatch):
    import os
    import time

    monkeypatch.chdir(tmp_path)
    legacy = tmp_path / "data" / "QvQChat" / "uploads"
    legacy.mkdir(parents=True)
    old = legacy / "old.bin"
    new = legacy / "new.bin"
    old.write_bytes(b"old")
    new.write_bytes(b"new")
    stale = time.time() - 31 * 86400
    os.utime(old, (stale, stale))
    main = make_main(file_workdir=str(tmp_path / "work"), work_retention_days=30, trash_retention_days=14)
    report = await main.scheduler._fire_storage_maintain()
    assert report["legacy_uploads"] == 1
    assert not old.exists() and new.exists()
