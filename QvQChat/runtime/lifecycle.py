"""进程生命周期与运行装配：加载、健康探针、后台子智能体、Dashboard 注册。"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Mapping
from typing import Any

from ErisPulse.Core.Event import command, message, notice, request

from ..shared.constants import BUILTIN_TASK_CONFIG_KEYS
from .host import RuntimeHost

try:
    from ErisPulse.Core.Bases import ModuleMeta
except ImportError:
    ModuleMeta = None

from ..agent.persona import PersonaManager
from ..agent.runner import AgentRunner
from ..agent.tools import ToolRegistry
from ..bridge.ecosystem import EcosystemBridge
from ..bridge.mcp import MCPManager
from ..conversation.delivery import Delivery
from ..conversation.memory import MemoryStore
from ..conversation.service import (
    ConversationService,
)
from ..engine.base import (
    ChatRequest,
)
from ..engine.pool import ModelPool
from ..extensions.host import ExtensionHost
from ..shared import texts, utils
from .live import bind as live_bind  # noqa: F401
from .scheduler import Scheduler
from .skills import SkillManager


class LifecycleMixin(RuntimeHost):
    _load_lock: Any = None
    _singleton: Any = None

    async def on_load(self, event) -> bool:
        """装载入口：并发/重复 load 串行化，保证只初始化一次。"""
        lock = type(self)._load_lock
        if lock is None:
            lock = type(self)._load_lock = asyncio.Lock()
        async with lock:
            return await self._on_load_locked(event)

    async def _on_load_locked(self, event) -> bool:
        if getattr(self, "sessions", None) is not None:
            self.logger.debug("on_load skipped: module already initialized (duplicate load)")
            return True
        texts.register_texts()
        from ..engine import tokens

        tokens.configure(self.cfg)
        self.pool = ModelPool(self.sdk, self.cfg)
        try:
            await self.pool.catalog.amigrate_and_refresh()
        except Exception as e:
            self.logger.debug(f"model catalog warmup failed: {e}")
        self.registry = ToolRegistry()
        self.personas = PersonaManager(self.sdk)
        try:
            await self.personas.arefresh()
        except Exception as e:
            self.logger.debug(f"persona cache warmup failed: {e}")
        self.conversations = ConversationService(self)
        self.sessions = self.conversations
        try:
            report = await self.run_data_migrations("startup")
            changed = [step for step in report.get("steps", []) if step.get("changed")]
            if changed:
                summary = ", ".join(f"{step['id']}={step['changed']}" for step in changed)
                self.logger.info(f"legacy migrations ({report.get('trigger')}): {summary}")
        except Exception as e:
            self.logger.warning(f"legacy migrations failed: {e}")
        self.memory = MemoryStore(self.sdk, self.cfg)
        from ..conversation.knowledge import KnowledgeBase

        self.knowledge = KnowledgeBase(self.sdk, self.cfg)
        self.skills = SkillManager(self.sdk, self.cfg)
        self.runner = AgentRunner(self.pool, self.registry, self.cfg)
        self.eco = EcosystemBridge(self)
        self.mcp = MCPManager(self)
        if self.skills is not None:
            self.skills.set_external_provider(self.eco.external_skills)
        if self.knowledge is not None:
            self.knowledge.set_external_provider(self.eco.external_knowledge)
        if self.memory is not None:
            self.memory.set_external_provider(self.eco.external_memories)
        from ..bridge.docs import ErisPulseDocs

        self.docs = ErisPulseDocs(self)
        from ..participation import ParticipationManager

        self.participation = ParticipationManager(self)
        self.participation.start()
        self.scheduler = Scheduler(self)
        from .triggers import TriggerManager

        self.triggers = TriggerManager(self)
        await self.triggers.start()
        from .flows import FlowRuntime

        self.flows = FlowRuntime(self)
        self.delivery = Delivery(self)
        await self._register_builtin_tools()
        self._register_handlers()
        self._register_subagent_listener()
        self._start_health_probe()
        self._register_dashboard()
        self._register_home_entry()
        self.eco.start()
        try:
            await self.delivery.media.refresh()
            if bool(getattr(self.cfg, "media_markers", True)):
                found = self.delivery.media.providers()
                if not found:
                    try:
                        catalog = sorted(self.sdk.module.services()) if hasattr(self.sdk.module, "services") else []
                    except Exception:
                        catalog = []
                    self.logger.warning(
                        "media markers enabled but no provider found; "
                        f"sticker/voice markers will fall back to text (modules with services: {catalog})"
                    )
        except Exception as e:
            self.logger.debug(f"media provider refresh failed: {e}")
        self.spawn(self._startup())
        self.logger.info(f"QvQChat initialized (pid={os.getpid()})")
        return True

    async def on_unload(self, event) -> bool:
        cls = type(self)
        if cls._singleton is self:
            cls._singleton = None
        if getattr(self, "triggers", None) is not None:
            try:
                await self.triggers.shutdown()
            except Exception as e:
                self.logger.debug(f"trigger shutdown failed: {e}")
        scheduler = getattr(self, "scheduler", None)
        if scheduler is not None:
            try:
                await scheduler.stop()
            except Exception as e:
                self.logger.debug(f"scheduler stop failed: {e}")
        try:
            await self.mcp.close_all()
        except Exception as e:
            self.logger.debug(f"mcp close_all failed: {e}")
        for entry in self.rt.pending.values():
            timer = entry.get("timer")
            if timer is not None:
                timer.cancel()
        self.rt.pending.clear()
        for entry in list(self.takeover.values()):
            lease = entry.get("lease")
            if lease is not None:
                try:
                    lease.release()
                except Exception as e:
                    self.logger.debug(f"takeover lease release failed: {e}")
        self.takeover.clear()
        if self.extensions is not None:
            try:
                await self.extensions.shutdown()
            except Exception as e:
                self.logger.warning(f"extension shutdown failed: {type(e).__name__}: {e}")
            self.extensions = None
        return True

    def on_config_update(self, old_config, new_config) -> None:
        """配置热更新回调：画像固化与存储维护两个内置任务的开关或周期变化时，按新配置对齐这两个任务

        框架以同步方式调用本回调且不等待对齐完成，对齐在后台任务中执行；两者的 ensure 均为幂等操作，
        周期未变时不重建任务。

        :param old_config: [Any] 变更前的配置实例；通知未携带快照时为 None，此时总是对齐
        :param new_config: [Any] 变更后的配置实例；为 None 时不做任何处理
        """
        scheduler = getattr(self, "scheduler", None)
        if scheduler is None or new_config is None:
            return

        def value(source: Any, key: str) -> Any:
            return source.get(key) if isinstance(source, Mapping) else getattr(source, key, None)

        if old_config is not None and not any(
            value(old_config, key) != value(new_config, key) for key in BUILTIN_TASK_CONFIG_KEYS
        ):
            return

        async def reconcile() -> None:
            try:
                await scheduler.ensure_profile_task()
                await scheduler.ensure_storage_maintain_task()
            except Exception as e:
                self.logger.warning(f"builtin task reconcile failed: {type(e).__name__}: {e}")

        self.spawn(reconcile())

    async def _startup(self) -> None:
        try:
            info = await self.eco.refresh()
            self.logger.info(f"ecosystem bridge: {info}")
        except Exception as e:
            self.logger.warning(f"ecosystem refresh failed: {e}")
        try:
            for info in await self.mcp.connect_all():
                self.logger.info(f"mcp: {info}")
        except Exception as e:
            self.logger.warning(f"mcp connect failed: {e}")
        try:
            docs_info = await self.docs.ensure_synced()
            self.logger.info(f"docs: {docs_info}")
        except Exception as e:
            self.logger.warning(f"docs sync failed: {e}")
        try:
            await self.scheduler.start()
        except Exception as e:
            self.logger.warning(f"scheduler start failed: {e}")

    async def _register_builtin_tools(self) -> None:
        self.extensions = ExtensionHost(self)
        await self.extensions.start()

    def _register_handlers(self) -> None:
        message.on_message(priority=99999)(self._on_message)
        notice.on_notice(priority=99998)(self._on_notice)
        request.on_request(priority=99998)(self._on_request)
        command("qvq", help="QvQChat")(self._cmd_agent)
        registered = getattr(command, "commands", {})
        if "qvq" not in registered:
            self.logger.warning("command not registered: qvq")

    def _start_health_probe(self) -> None:
        self.spawn(self._health_probe_loop())

    async def _health_probe_loop(self) -> None:
        import asyncio as _asyncio

        await _asyncio.sleep(30)
        while True:
            try:
                await self._health_probe_once()
            except Exception as e:
                self.logger.debug(f"health probe failed: {type(e).__name__}: {e}")
            await _asyncio.sleep(6 * 3600)

    async def _health_probe_once(self) -> None:
        problems: list[str] = []
        try:
            async def invoke():
                return await self.pool.chat(ChatRequest(messages=[{"role": "user", "content": "ping"}], max_tokens=1))

            execution = getattr(self, "execution", None)
            if execution is not None:
                await execution.run_auxiliary(invoke, origin="task", kind="health_probe", text="模型健康探测")
            else:
                await invoke()
        except Exception as e:
            problems.append(texts.t("probe_models_down", error=utils.truncate(str(e), 120)))
        try:
            for name in self.sdk.adapter.list_registered():
                try:
                    bots = self.sdk.adapter.list_bots(str(name)) or {}
                    per = bots.get(name, bots) if isinstance(bots, dict) else {}
                    if isinstance(per, dict) and not per:
                        problems.append(texts.t("probe_adapter_offline", platform=str(name)))
                except Exception as e:
                    self.logger.debug(f"health probe adapter check failed ({name}): {e}")
        except Exception as e:
            self.logger.debug(f"health probe adapter scan failed: {e}")
        if not problems:
            self.logger.debug("health probe: all good")
            return
        notified = 0
        for platform in list(dict.fromkeys(str(p.get("platform") or "") for p in await self.scheduler.list()))[:3] or [
            ""
        ]:
            try:
                admin_ids = self.sessions._admin_ids_for(platform)
            except Exception:
                admin_ids = []
            if not admin_ids:
                continue
            suffix = ""
            chat = f"{platform}:private:{admin_ids[0]}" if platform else ""
            if not chat:
                continue
            try:
                await self.run_prompt(
                    chat + suffix,
                    texts.t("probe_report", problems="\n".join(f"- {p}" for p in problems)),
                    origin="task",
                    send=True,
                    user_id=admin_ids[0],
                    scene=texts.t("scene_proactive", reason=texts.t("scene_proactive_noreason")),
                )
                notified += 1
            except Exception as e:
                self.logger.debug(f"probe notify failed ({platform}): {e}")
            if notified >= 2:
                break

    def _register_subagent_listener(self) -> None:
        lifecycle = getattr(self.sdk, "lifecycle", None)
        if lifecycle is None:
            return
        lifecycle.register("qvq.subagent_done", self._on_subagent_done)

    async def _on_subagent_done(self, data) -> None:
        if not isinstance(data, dict):
            return
        parent = str(data.get("parent_chat_key") or "")
        if not parent:
            return
        self.spawn(self._digest_subagent(parent, data))

    async def _digest_subagent(self, parent_chat_key: str, data: dict) -> None:
        task = str(data.get("task") or "")
        answer = str(data.get("answer") or "")
        sub_key = str(data.get("sub_key") or "")
        status = str(data.get("status") or "done")
        short_task = utils.truncate(task, 80)
        if status == "cancelled":
            notice = texts.t("subagent_head_cancelled", task=short_task)
            prompt = texts.t("subagent_cancelled_prompt", task=utils.truncate(task, 200), session=sub_key)
        elif status == "error":
            err = utils.truncate(str(data.get("error") or ""), 120)
            notice = texts.t("subagent_head_failed", task=short_task, error=err)
            prompt = texts.t(
                "subagent_failed_prompt",
                task=utils.truncate(task, 200),
                error=utils.truncate(str(data.get("error") or ""), 300),
                session=sub_key,
            )
        else:
            notice = texts.t("subagent_head_done", task=short_task)
            prompt = texts.t(
                "subagent_report_prompt",
                task=utils.truncate(task, 200),
                answer=utils.truncate(answer, 3500),
                session=sub_key,
            )
        try:
            await self.run_prompt(
                parent_chat_key,
                prompt,
                origin="proactive",
                persist=True,
                scene=texts.t("scene_subagent_report"),
                notice=notice,
                cause_run_id=str(data.get("run_id") or ""),
                root_run_id=str(data.get("root_run_id") or ""),
            )
        except Exception as e:
            self.logger.warning(f"subagent digest failed: {type(e).__name__}: {e}")
