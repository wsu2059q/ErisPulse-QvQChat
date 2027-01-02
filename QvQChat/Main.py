"""QvQChat
ErisPulse 通用智能体模块入口与组合根：组合消息入口、非消息事件、用量、命令、生命周期、服务与管理各 mixin，
声明配置类、翻译类与模块元信息，并注册控制台视图与首页入口。
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

from ErisPulse import sdk
from ErisPulse.Core.Bases import BaseModule
from ErisPulse.loaders import ModuleLoadStrategy

try:
    from ErisPulse.Core.Bases import ModuleMeta
except ImportError:
    ModuleMeta = None

from .chat.cli import CliMixin
from .chat.events import EventsMixin
from .chat.inbox import InboxMixin
from .chat.usage import UsageMixin
from .runtime.admin import AdminMixin
from .runtime.config import QvQConfig
from .runtime.i18n import QvQI18n
from .runtime.lifecycle import LifecycleMixin
from .runtime.services import ServiceMixin
from .runtime.state import RuntimeState
from .shared.constants import (
    DASHBOARD_REGISTER_RETRY_ATTEMPTS,
    DASHBOARD_REGISTER_RETRY_INTERVAL_SECS,
    MODULE_LOAD_PRIORITY,
)
from .shared.version import __version__

__all__ = ["Main"]


class Main(
    InboxMixin, EventsMixin, UsageMixin, CliMixin, LifecycleMixin, ServiceMixin, AdminMixin, BaseModule
):
    """ErisPulse 通用智能体模块

    {!--< tips >!--}
    业务服务在 on_load 中构造，装载完成前不存在；模块级单例由 __new__ 与 _constructed 标记共同保证。
    {!--< /tips >!--}

    :attribute ConfigClass: [type] 声明式配置类
    :attribute I18nClass: [type] 配置项说明的翻译键集合
    :attribute min_sdk_version: [str] 加载本模块所需的最低 ErisPulse 版本
    """

    min_sdk_version = "2.12.1"
    ConfigClass = QvQConfig
    I18nClass = QvQI18n
    _singleton: Main | None = None
    _load_lock: asyncio.Lock | None = None

    def __new__(cls, *args: Any, **kwargs: Any) -> Main:
        """{!--< internal-use >!--} 返回进程内唯一的模块实例

        :return: Main 模块实例
        """
        if cls._singleton is not None:
            return cls._singleton
        instance = super().__new__(cls)
        cls._singleton = instance
        return instance

    def __init__(self) -> None:
        """{!--< internal-use >!--} 登记框架对象、日志与瞬态状态；重复构造不重复初始化"""
        if getattr(self, "_constructed", False):
            return
        self.sdk: Any = sdk
        self.logger: Any = sdk.logger.get_child("QvQChat")
        self.started_at: float = time.time()
        self.rt = RuntimeState()
        self.dashboard: Any = None
        self.participation: Any = None
        self.extensions: Any = None
        self._constructed = True

    @property
    def takeover(self) -> dict[str, dict[str, Any]]:
        """会话接管租约表，键为 chat_key

        :return: dict[str, dict[str, Any]] 每项含 lease（框架交互租约）与 until（到期时间戳）
        """
        return self.rt.takeover

    @property
    def plugin_settings_catalog(self) -> dict[str, Any]:
        """插件设置目录：模块名到界面标题的映射

        :return: dict[str, Any] 模块名到标题的映射
        """
        return self.rt.plugin_settings_catalog

    @plugin_settings_catalog.setter
    def plugin_settings_catalog(self, value: dict[str, Any]) -> None:
        self.rt.plugin_settings_catalog = value or {}

    @staticmethod
    def get_load_strategy() -> ModuleLoadStrategy:
        """模块装载策略：非懒加载，优先级取 MODULE_LOAD_PRIORITY

        :return: ModuleLoadStrategy 装载策略
        """
        return ModuleLoadStrategy(lazy_load=False, priority=MODULE_LOAD_PRIORITY)

    @staticmethod
    def get_meta() -> Any:
        """模块元信息：名称、描述、版本、分组、标签与对外服务清单

        :return: [ModuleMeta | dict[str, Any]] 框架提供 ModuleMeta 时返回其实例，否则返回等价的字典
        """
        info: dict[str, Any] = dict(
            name="QvQChat",
            description="ErisPulse 通用智能体：消息收发、生态服务、代码执行、电脑操作、定时任务",
            version=__version__,
            group="智能",
            tags=["agent", "ai", "llm"],
            services=[
                {
                    "name": "chat",
                    "description": "与智能体对话（只返回文本），session_id 为 platform:detail_type:target_id",
                    "signature": "(session_id: str, prompt: str, persona: str = '', model: str = '') -> str",
                },
                {"name": "run_prompt", "description": "运行一段提示词并可将结果发送到目标会话"},
                {
                    "name": "run_flow",
                    "description": "运行一个流程（含生态模块通过 qvq_flows 贡献的流程）并返回逐步结果",
                    "signature": "(flow_id: str, input: dict | None = None, chat_key: str = '', user_id: str = '') -> dict",
                },
                {
                    "name": "handover_start",
                    "description": (
                        "会话让渡：把该会话的对话窗口让渡给全新上下文的智能体"
                        "（设定角色直接回复用户，主会话不沾内容），返回状态 dict"
                    ),
                    "signature": (
                        "(chat_key: str, setup: str, model: str = '', listen: str = 'inherit', "
                        "max_turns: int = 0, scene: str = '') -> dict"
                    ),
                },
                {
                    "name": "handover_stop",
                    "description": "结束会话让渡并给主会话写注记，返回是否有进行中的让渡",
                    "signature": "(chat_key: str) -> bool",
                },
                {
                    "name": "handover_status",
                    "description": "查询会话让渡状态，无让渡返回 {active: False}",
                    "signature": "(chat_key: str) -> dict",
                },
                {"name": "get_status", "description": "获取运行状态摘要"},
                {
                    "name": "speak",
                    "description": "主动向会话发言（插件主动开口唯一出口，先过输出预算护栏），返回发送文本或拒绝原因",
                    "signature": "(chat_key: str, reason: str = '', prompt: str = '', persona_id: str = '') -> str",
                },
                {
                    "name": "describe_image",
                    "description": "用视觉模型描述一张图片（表情包收录打标签等场景），返回描述文本",
                    "signature": "(url: str, prompt: str = '') -> str",
                },
                {
                    "name": "plugin_config",
                    "description": (
                        "读取插件设置（框架 config 中各模块当前存储值，{module: {key: value}}；"
                        "module 过滤，空返回全部）"
                    ),
                    "signature": "(module: str = '') -> dict",
                },
                {
                    "name": "participation_status",
                    "description": "获取群聊参与决策状态：提供者目录、输出预算现状、最近决策日志",
                    "signature": "() -> dict",
                },
            ],
        )
        if ModuleMeta is None:
            return info
        return ModuleMeta(**info)

    def _register_dashboard(self) -> None:
        """{!--< internal-use >!--} 登记控制台视图；Dashboard 模块未就绪时改为后台重试"""
        from .runtime.live import LiveRegistry

        self.live_registry = LiveRegistry()
        try:
            if "Dashboard" not in self.sdk.module:
                self.logger.info("Dashboard module not present, view skipped")
                return
            if not getattr(self.sdk.module, "is_loaded", lambda name: True)("Dashboard"):
                self.logger.info("Dashboard module not loaded yet, dashboard entry will register on retry")
                self.spawn(self._retry_dashboard_register())
                return
            from .dashboard.manager import DashboardManager

            self.dashboard = DashboardManager(self)
            self.dashboard.register()
        except Exception as e:
            self.logger.warning(f"dashboard register failed: {e}")

    async def _retry_dashboard_register(self) -> None:
        """{!--< internal-use >!--} 等待 Dashboard 模块就绪后登记一次控制台视图

        最多尝试 DASHBOARD_REGISTER_RETRY_ATTEMPTS 次，每次间隔 DASHBOARD_REGISTER_RETRY_INTERVAL_SECS 秒；
        就绪后的首次登记无论成败都结束重试。
        """
        for _ in range(DASHBOARD_REGISTER_RETRY_ATTEMPTS):
            await asyncio.sleep(DASHBOARD_REGISTER_RETRY_INTERVAL_SECS)
            if not getattr(self.sdk.module, "is_loaded", lambda name: True)("Dashboard"):
                continue
            try:
                from .dashboard.manager import DashboardManager

                self.dashboard = DashboardManager(self)
                self.dashboard.register()
                self.logger.info("dashboard registered (Dashboard module became ready)")
            except Exception as e:
                self.logger.warning(f"dashboard register retry failed: {e}")
            return

    def _register_home_entry(self) -> None:
        """{!--< internal-use >!--} 在框架首页登记控制台入口"""
        try:
            from .dashboard.manager import ICON_SVG

            try:
                self.sdk.router.unregister_home_entries_by_owner("QvQChat")
            except Exception as e:
                self.logger.debug(f"unregister home entries failed: {e}")
            self.sdk.router.register_home_entry(
                name={"i18n": "QvQChat.home.entry", "default": "QvQChat"},
                url="/QvQChat/view",
                icon_svg=ICON_SVG,
            )
        except Exception as e:
            self.logger.warning(f"home entry register failed: {e}")
