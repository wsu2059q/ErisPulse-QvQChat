from __future__ import annotations

import asyncio
import contextlib
import random
import time
from typing import Any

from ..shared import texts, utils
from ..shared.constants import STORAGE_MAINTAIN_SLIM_DONE_KEY, TASK_INVALID_SCHEDULE_WARN_COOLDOWN_SECS
from ..shared.utils import schedule_next

TASKS_KEY = "QvQChat:tasks"
TASK_RUNS_KEY = "QvQChat:task_runs"
TASK_RUN_STATE_PREFIX = "QvQChat:task_runs:"
TASK_RUNS_KEEP = 50

PROFILE_TASK_KIND = "profile_consolidate"
PROFILE_TASK_NAME = "qvq:profile_consolidate"

MAINTAIN_TASK_KIND = "storage_maintain"
MAINTAIN_TASK_NAME = "qvq:storage_maintain"

# 到期任务的后台并发上限：避免一批同刻任务串行互相阻塞，也避免同时打满模型调用
TASK_FIRE_CONCURRENCY = 3


class Scheduler:
    """定时任务服务：任务的存储、Cron 模块托管与到期触发"""

    # 当前活动实例，Cron 触发回调经它分派。
    _active: Scheduler | None = None

    def __init__(self, main):
        self.main = main
        self.sdk = main.sdk
        self._loop_task: asyncio.Task | None = None
        self._inflight: set[str] = set()
        self._invalid_warned: dict[str, float] = {}
        self._fire_slots: asyncio.Semaphore | None = None

    @staticmethod
    async def _cron_pump(info: dict) -> None:
        """Cron 触发回调入口：分派到当前活动实例的 _on_cron_trigger

        :param info: Cron 模块的触发信息，callback_data 内带 qvq_task_id
        """
        active = Scheduler._active
        if active is not None:
            await active._on_cron_trigger(info)

    def _cron_module(self):
        try:
            if "Cron" in self.sdk.module:
                return getattr(self.sdk, "Cron", None)
        except Exception:
            return None
        return None

    async def _load(self) -> list[dict]:
        data = await self.sdk.storage.aget(TASKS_KEY, [])
        return data if isinstance(data, list) else []

    async def _save(self, tasks: list[dict]) -> None:
        await self.sdk.storage.aset(TASKS_KEY, tasks)
        execution = getattr(self.main, "execution", None)
        if execution is not None:
            await execution.emit("task.changed", "", {})

    async def list(self) -> list[dict]:
        return await self._load()

    async def runs(self, limit: int = TASK_RUNS_KEEP) -> list[dict]:
        data = await self.sdk.storage.aget(TASK_RUNS_KEY, [])
        runs = [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []
        return runs[-limit:]

    async def _record_run(self, task: dict, status: str, error: str = "") -> None:
        try:
            runs = await self.runs(TASK_RUNS_KEEP - 1)
            runs.append(
                {
                    "task_id": str(task.get("id") or ""),
                    "name": str(task.get("name") or ""),
                    "at": utils.now_ts(),
                    "status": status,
                    "error": utils.truncate(error, 160),
                }
            )
            await self.sdk.storage.aset(TASK_RUNS_KEY, runs)
            if status == "error":
                await self._alert_if_persistent(task, error)
        except Exception as e:
            self.main.logger.debug(f"task run record failed: {e}")

    async def _mark_run_state(self, task_id: str, status: str) -> None:
        if not task_id:
            return
        try:
            await self.sdk.storage.aset(TASK_RUN_STATE_PREFIX + task_id, {"status": status, "ts": utils.now_ts()})
        except Exception as e:
            self.main.logger.debug(f"task state persist failed ({task_id}): {e}")

    def _cancel_delegation(self, task: dict) -> None:
        """撤销任务的 Cron 委托并清空托管标记（不写存储，由调用方保存）。"""
        if task.get("managed_by") == "Cron" and task.get("cron_ref"):
            cron = self._cron_module()
            if cron is not None:
                try:
                    cron.cancel(task["cron_ref"])
                except Exception as e:
                    self.main.logger.debug(f"cron cancel failed for task: {e}")
        task["managed_by"] = ""
        task["cron_ref"] = ""

    async def add(self, spec: dict) -> dict:
        schedule = spec["schedule"]
        now = utils.now_ts()
        update_id = str(spec.get("id") or "")
        tasks = await self._load()
        old: dict | None = None
        old_index = -1
        if update_id:
            for i, item in enumerate(tasks):
                if item.get("id") == update_id:
                    old, old_index = item, i
                    break
        enabled = bool(spec.get("enabled")) if "enabled" in spec else bool(old.get("enabled", True)) if old else True
        raw_jitter = spec.get("jitter_minutes")
        jitter = float(raw_jitter) if raw_jitter is not None else float((old or {}).get("jitter_minutes") or 0)
        task = {
            "id": update_id or utils.new_id(),
            "name": str(spec.get("name") or "task"),
            "schedule": schedule,
            "schedule_raw": str(spec.get("schedule_raw") or ""),
            "platform": str(spec.get("platform") or ""),
            "target_type": str(spec.get("target_type") or "user"),
            "target_id": str(spec.get("target_id") or ""),
            "prompt": str(spec.get("prompt") or ""),
            "persona": str(spec.get("persona") or ""),
            "chat_key": str(spec.get("chat_key") or ""),
            "account": str(spec.get("account") or ""),
            "task_kind": str(spec.get("task_kind") or (old or {}).get("task_kind") or "chat"),
            "model": str(spec.get("model") or ""),
            "jitter_minutes": max(0.0, jitter),
            "enabled": enabled,
            "created_by": str(spec.get("created_by") or ""),
            "created": now,
            "next_run": 0,
            "managed_by": "",
            "cron_ref": "",
        }
        task["next_run"] = self._next_with_jitter(task, now)
        if old is not None:
            task["created"] = old.get("created") or now
            task["created_by"] = str(old.get("created_by") or "")
            self._cancel_delegation(old)
            tasks[old_index] = task
        else:
            tasks.append(task)
        await self._save(tasks)
        if task["enabled"]:
            await self._maybe_delegate(task, tasks)
        return task

    async def set_enabled(self, task_id: str, enabled: bool) -> dict | None:
        """暂停/恢复任务：暂停时撤销 Cron 委托；恢复时重算下次触发并重新委托。"""
        tasks = await self._load()
        target = next((t for t in tasks if str(t.get("id")) == str(task_id)), None)
        if target is None:
            return None
        target["enabled"] = bool(enabled)
        if not enabled:
            self._cancel_delegation(target)
        else:
            now = utils.now_ts()
            try:
                target["next_run"] = self._next_with_jitter(target, now)
            except ValueError:
                pass
            await self._maybe_delegate(target, tasks)
        await self._save(tasks)
        return target

    def _delegate_enabled(self) -> bool:
        return bool(getattr(self.main.cfg, "task_use_cron_module", True))

    async def _maybe_delegate(self, task: dict, tasks: list[dict] | None = None) -> None:
        cron = self._cron_module() if self._delegate_enabled() else None
        if cron is None:
            return
        schedule = task.get("schedule", {})
        callback = {"qvq_task_id": task["id"]}
        try:
            if schedule.get("type") == "cron":
                ref = cron.cron(
                    expression=schedule.get("expr", "* * * * *"),
                    callback_data=callback,
                    label=f"QvQChat:{task['name']}",
                    source="QvQChat",
                )
            elif schedule.get("type") == "interval":
                ref = cron.interval(
                    interval_seconds=float(schedule.get("seconds", 60)),
                    callback_data=callback,
                    label=f"QvQChat:{task['name']}",
                    source="QvQChat",
                )
            else:
                ref = cron.once(
                    trigger_at=float(task.get("next_run", 0)),
                    callback_data=callback,
                    label=f"QvQChat:{task['name']}",
                    source="QvQChat",
                )
        except Exception as e:
            self.main.logger.warning(f"Cron delegation failed for {task['id']}: {e}")
            return
        task["managed_by"] = "Cron"
        task["cron_ref"] = str(ref)
        await self._save(tasks if tasks is not None else await self._load())

    async def ensure_delegations(self) -> None:
        tasks = await self._load()
        changed = False
        for task in tasks:
            if not bool(task.get("enabled", True)):
                if task.get("managed_by") or task.get("cron_ref"):
                    self._cancel_delegation(task)
                    changed = True
                continue
            if not task.get("managed_by"):
                await self._maybe_delegate(task, tasks)
                if task.get("managed_by"):
                    changed = True
        if changed:
            await self._save(tasks)

    def register_cron_handler(self) -> None:
        """向 Cron 模块注册触发回调（纯内存操作，不读存储）：仅同步上下文调用安全

        注册对象是类属性函数 Scheduler._cron_pump，同一进程内重复注册只登记一次；由 stop 撤销。
        """
        cron = self._cron_module()
        if cron is None:
            return
        try:
            cron.on_trigger(Scheduler._cron_pump)
        except Exception as e:
            self.main.logger.warning(f"Cron on_trigger register failed: {e}")

    async def stop(self) -> None:
        """停止调度：取消内部轮询；本实例是活动实例时清除活动登记并从 Cron 模块撤销触发回调

        :return: None
        """
        if Scheduler._active is self:
            Scheduler._active = None
            cron = self._cron_module()
            if cron is not None:
                try:
                    cron.off_trigger(Scheduler._cron_pump)
                except Exception as e:
                    self.main.logger.debug(f"Cron off_trigger failed: {e}")
        loop_task = self._loop_task
        self._loop_task = None
        if loop_task is not None and not loop_task.done():
            loop_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await loop_task

    async def _on_cron_trigger(self, info: dict) -> None:
        data = info.get("callback_data") if isinstance(info, dict) else None
        task_id = (data or {}).get("qvq_task_id") if isinstance(data, dict) else None
        if not task_id:
            return
        for task in await self._load():
            if task.get("id") != task_id:
                continue
            if not bool(task.get("enabled", True)):
                return
            if (task.get("schedule") or {}).get("type") == "once":
                await self.cancel(task_id)
            self.main.spawn(self._fire(task))
            return

    def _next_with_jitter(self, task: dict, now: float) -> float:
        nxt = schedule_next(task.get("schedule") or {}, now)
        jitter = float(task.get("jitter_minutes") or 0)
        if jitter > 0:
            nxt += random.uniform(0.0, jitter * 60.0)
        return nxt

    async def run_now(self, task_id: str) -> str:
        """手动触发一次：立即执行，不改 next_run 计划。返回任务名；未找到返回空串。"""
        for task in await self._load():
            if str(task.get("id")) == str(task_id):
                try:
                    self.main.spawn(self._fire(dict(task)))
                    return str(task.get("name") or task_id)
                except RuntimeError:
                    return ""
        return ""

    async def cancel(self, task_id: str) -> bool:
        tasks = await self._load()
        remaining = []
        target = None
        for task in tasks:
            if task.get("id") == task_id:
                target = task
                continue
            remaining.append(task)
        if target is None:
            return False
        self._cancel_delegation(target)
        await self._save(remaining)
        return True

    async def start(self) -> None:
        """启动调度：对齐 Cron 委托、注册触发回调、登记内置任务并开启内部轮询

        :return: None
        """
        Scheduler._active = self
        await self.ensure_delegations()
        self.register_cron_handler()
        await self.ensure_profile_task()
        await self.ensure_storage_maintain_task()
        self._loop_task = self.main.spawn(self._loop())
        recover = getattr(self.main, "recover_inflight_routine", None)
        if callable(recover):
            self.main.spawn(recover())

    async def ensure_profile_task(self) -> dict | None:
        """注册画像固化内置任务（幂等），按 profile_consolidate_hours 配置设定周期。

        :return: dict | None 新建/更新的任务；无需变更返回 None
        """
        if not bool(getattr(self.main.cfg, "profile_enabled", True)):
            return None
        hours = float(getattr(self.main.cfg, "profile_consolidate_hours", 6) or 0)
        if hours <= 0:
            return None
        raw = f"every:{int(hours) if hours.is_integer() else hours}h"
        for task in await self._load():
            if task.get("task_kind") != PROFILE_TASK_KIND:
                continue
            if task.get("schedule_raw") == raw:
                return None
            return await self.add(
                {
                    "id": task["id"],
                    "name": PROFILE_TASK_NAME,
                    "schedule": {"type": "interval", "seconds": max(60, int(hours * 3600))},
                    "schedule_raw": raw,
                    "prompt": "",
                    "task_kind": PROFILE_TASK_KIND,
                }
            )
        return await self.add(
            {
                "name": PROFILE_TASK_NAME,
                "schedule": {"type": "interval", "seconds": max(60, int(hours * 3600))},
                "schedule_raw": raw,
                "prompt": "",
                "task_kind": PROFILE_TASK_KIND,
            }
        )

    async def ensure_storage_maintain_task(self) -> dict | None:
        """注册存储自动维护内置任务（幂等），按 storage_maintain_hours 配置设定周期。

        :return: dict | None 新建/更新的任务；无需变更返回 None
        """
        if not bool(getattr(self.main.cfg, "storage_auto_maintain", True)):
            return None
        hours = float(getattr(self.main.cfg, "storage_maintain_hours", 24) or 0)
        if hours <= 0:
            return None
        raw = f"every:{int(hours) if hours.is_integer() else hours}h"
        seconds = max(600, int(hours * 3600))
        for task in await self._load():
            if task.get("task_kind") != MAINTAIN_TASK_KIND:
                continue
            if task.get("schedule_raw") == raw:
                return None
            return await self.add(
                {
                    "id": task["id"],
                    "name": MAINTAIN_TASK_NAME,
                    "schedule": {"type": "interval", "seconds": seconds},
                    "schedule_raw": raw,
                    "prompt": "",
                    "task_kind": MAINTAIN_TASK_KIND,
                }
            )
        return await self.add(
            {
                "name": MAINTAIN_TASK_NAME,
                "schedule": {"type": "interval", "seconds": seconds},
                "schedule_raw": raw,
                "prompt": "",
                "task_kind": MAINTAIN_TASK_KIND,
            }
        )

    @staticmethod
    def _maintain_workdirs_sync(workdir: str, work_days: int) -> dict:
        """清理过期工作目录与遗留上传文件（阻塞文件系统操作，worker 线程执行）。

        :param workdir: [str] 工作目录根路径
        :param work_days: [int] 保留天数；0 表示跳过
        :return: [dict] {"work": 删除目录数, "legacy_uploads": 删除文件数}
        """
        import shutil
        import time as _time
        from pathlib import Path as _Path

        counts = {"work": 0, "legacy_uploads": 0}
        if work_days <= 0:
            return counts
        cutoff = _time.time() - work_days * 86400
        root = _Path(str(workdir))
        if root.exists():
            for d in root.iterdir():
                try:
                    if d.is_dir() and d.stat().st_mtime < cutoff:
                        shutil.rmtree(d, ignore_errors=True)
                        counts["work"] += 1
                except OSError:
                    continue
        legacy = _Path("data/QvQChat/uploads")
        if legacy.is_dir():
            for f in legacy.iterdir():
                try:
                    if f.is_file() and f.stat().st_mtime < cutoff:
                        f.unlink()
                        counts["legacy_uploads"] += 1
                except OSError:
                    continue
        return counts

    async def _fire_storage_maintain(self) -> dict:
        import time as _time

        sdk = self.sdk
        report = {"trash": 0, "work": 0, "slimmed": 0}
        trash_days = int(getattr(self.main.cfg, "trash_retention_days", 14) or 0)
        if trash_days > 0:
            cutoff = _time.time() - trash_days * 86400
            trash_keys = [
                k for k in await sdk.storage.aget_all_keys() if isinstance(k, str) and k.startswith("QvQChat:trash:")
            ]
            entries = await sdk.storage.aget_multi(trash_keys) if trash_keys else {}
            expired = []
            for key, entry in entries.items():
                ts = float(entry.get("ts") or 0) if isinstance(entry, dict) else 0
                if ts and ts < cutoff:
                    expired.append(key)
            if expired:
                await sdk.storage.adelete_multi(expired)
                report["trash"] = len(expired)
        work_days = int(getattr(self.main.cfg, "work_retention_days", 30) or 0)
        if work_days > 0:
            workdir = str(getattr(self.main.cfg, "file_workdir", "") or "data/QvQChat/work")
            counts = await asyncio.to_thread(self._maintain_workdirs_sync, workdir, work_days)
            report["work"] = counts.get("work", 0)
            if counts.get("legacy_uploads"):
                report["legacy_uploads"] = counts["legacy_uploads"]
        if await sdk.storage.aget(STORAGE_MAINTAIN_SLIM_DONE_KEY, "") == "1":
            logger = getattr(self.main, "logger", None)
            if logger is not None:
                logger.info(f"storage maintain: {report}")
            return report
        conv_prefix = "QvQChat:conv:"
        conv_keys = [k for k in await sdk.storage.aget_all_keys() if isinstance(k, str) and k.startswith(conv_prefix)]
        states = await sdk.storage.aget_multi(conv_keys) if conv_keys else {}
        slimmed: dict = {}
        for key, state in states.items():
            if not (isinstance(state, dict) and isinstance(state.get("contexts"), list)):
                continue
            dirty = False
            for entry in state["contexts"]:
                if isinstance(entry, dict) and entry.get("rounds") and entry.get("trace"):
                    del entry["trace"]
                    dirty = True
            if dirty:
                slimmed[key] = state
        if slimmed:
            await sdk.storage.aset_multi(slimmed)
            report["slimmed"] = len(slimmed)
        await sdk.storage.aset(STORAGE_MAINTAIN_SLIM_DONE_KEY, "1")
        logger = getattr(self.main, "logger", None)
        if logger is not None:
            logger.info(f"storage maintain: {report}")
        return report

    async def _fire_profile_consolidate(self) -> int:
        pool = getattr(self.main, "pool", None)
        if pool is not None and callable(getattr(pool, "background_blocked", None)) and pool.background_blocked():
            return 0
        service = getattr(self.main, "conversations", None) or getattr(self.main, "sessions", None)
        profile = getattr(service, "profile", None) if service is not None else None
        if profile is None:
            return 0
        users = await profile.active_user_keys(within_hours=24)
        done = 0
        for user_key in users:
            try:
                await profile.consolidate(user_key)
                done += 1
            except Exception as e:
                self.main.logger.warning(f"profile consolidate failed for {user_key}: {e}")
        if users:
            self.main.logger.info(f"profile consolidated: {done}/{len(users)} active users")
        return done

    async def _loop(self) -> None:
        while True:
            await asyncio.sleep(max(5, int(getattr(self.main.cfg, "task_check_interval", 20))))
            try:
                await self._tick()
            except Exception as e:
                self.main.logger.warning(f"scheduler tick failed: {e}")

    async def _tick(self) -> None:
        now = utils.now_ts()
        docs = getattr(self.main, "docs", None)
        if docs is not None:
            try:
                await docs.maybe_sync_daily()
            except Exception as e:
                self.main.logger.debug(f"docs daily check failed: {e}")
        tasks = await self._load()
        remaining: list[dict] = []
        to_fire: list[dict] = []
        changed = False
        cron_alive = self._cron_module() is not None
        for task in tasks:
            if not bool(task.get("enabled", True)):
                if task.get("managed_by") or task.get("cron_ref"):
                    self._cancel_delegation(task)
                    changed = True
                remaining.append(task)
                continue
            if task.get("managed_by") == "Cron" and not cron_alive:
                task["managed_by"] = ""
                task["cron_ref"] = ""
                changed = True
            if task.get("managed_by") == "Cron":
                remaining.append(task)
                continue
            if float(task.get("next_run", 0)) > now:
                remaining.append(task)
                continue
            schedule = task.get("schedule") or {}
            if schedule.get("type") == "once":
                changed = True
                to_fire.append(task)
                continue
            try:
                task["next_run"] = self._next_with_jitter(task, now)
            except ValueError as e:
                await self._warn_invalid_schedule(task, e)
                remaining.append(task)
                continue
            changed = True
            remaining.append(task)
            to_fire.append(task)
        if changed:
            await self._save(remaining)
        for task in to_fire:
            self._spawn_fire(task)

    def _spawn_fire(self, task: dict) -> None:
        """到期任务转后台执行：tick 不被长任务阻塞，并发受 TASK_FIRE_CONCURRENCY 限制。"""
        coro = self._fire_background(task)
        spawn = getattr(self.main, "spawn", None)
        if callable(spawn):
            try:
                spawn(coro)
                return
            except Exception:
                pass
        asyncio.ensure_future(coro)

    async def _fire_background(self, task: dict) -> None:
        if self._fire_slots is None:
            self._fire_slots = asyncio.Semaphore(TASK_FIRE_CONCURRENCY)
        async with self._fire_slots:
            await self._fire(task)

    async def _warn_invalid_schedule(self, task: dict, error: Exception) -> None:
        """对 schedule 无法计算的任务按冷却期输出告警；任务保留在列表中等待修正。"""
        task_id = str(task.get("id") or "")
        now = time.monotonic()
        last = self._invalid_warned.get(task_id)
        if last is not None and now - last < TASK_INVALID_SCHEDULE_WARN_COOLDOWN_SECS:
            return
        self._invalid_warned[task_id] = now
        name = task.get("name")
        self.main.logger.warning(f"task {task_id} ({name}) has an invalid schedule, kept unscheduled: {error}")

    async def _alert_if_persistent(self, task: dict, error: str) -> None:
        try:
            task_id = str(task.get("id") or "")
            marker_day = f"QvQChat:tasks:alerted:{time.strftime('%Y-%m-%d')}"
            recent = [r for r in await self.runs(30) if r.get("task_id") == task_id]
            streak = 0
            for r in reversed(recent):
                if r.get("status") != "error":
                    break
                streak += 1
            if streak < 3:
                return
            if await self.sdk.storage.aget(marker_day, "") == "1":
                return
            await self.sdk.storage.aset(marker_day, "1")
            admins = [str(a) for a in (getattr(self.main.cfg, "admins", []) or []) if str(a).strip()]
            if not admins:
                return
            admin_id = admins[0]
            from ..conversation.service import make_chat_key

            speak: Any = getattr(self.main, "speak", None)
            if not callable(speak):
                return
            message = texts.t(
                "task_fail_alert", name=str(task.get("name") or task_id), n=streak, error=utils.truncate(error, 120)
            )
            coro: Any = speak(
                make_chat_key("dashboard", "private", admin_id), reason=f"任务连续失败 ×{streak}", prompt=message
            )
            self.main.spawn(coro)
        except Exception as e:
            logger = getattr(self.main, "logger", None)
            if logger is not None:
                logger.debug(f"task alert failed: {e}")

    async def _fire(self, task: dict) -> None:
        task_id = str(task.get("id") or "")
        if task_id in self._inflight:
            name = task.get("name")
            self.main.logger.warning(f"task {task_id} ({name}) trigger skipped: previous run still in flight")
            return
        self._inflight.add(task_id)
        try:
            await self._mark_run_state(task_id, "running")
            try:
                if task.get("task_kind") == PROFILE_TASK_KIND:
                    await self._fire_profile_consolidate()
                elif task.get("task_kind") == MAINTAIN_TASK_KIND:
                    await self._fire_storage_maintain()
                else:
                    await self.main.run_task(task)
                await self._record_run(task, "ok")
                await self._mark_run_state(task_id, "done")
                self.main.logger.info(f"task fired: {task.get('id')} {task.get('name')}")
            except Exception as e:
                await self._record_run(task, "error", str(e))
                await self._mark_run_state(task_id, "failed")
                self.main.logger.warning(f"task {task_id} failed: {e}")
        finally:
            self._inflight.discard(task_id)
