"""管理员判定、权限检查与审计写入。"""

from __future__ import annotations

from .host import RuntimeHost
import asyncio
import os
import time

from ErisPulse import sdk
from ErisPulse.Core.Bases import BaseModule
from ErisPulse.Core.Event import command, message, notice, request
from ErisPulse.loaders import ModuleLoadStrategy

try:
    from ErisPulse.Core.Bases import ModuleMeta
except ImportError:
    ModuleMeta = None

from ..shared import texts, utils
from ..chat.cli import CliMixin
from ..chat.events import EVENT_INBOX_KEY, EventsMixin
from ..chat.inbox import InboxMixin, _int_or_none, _num_or_none
from ..chat.usage import UsageMixin
from ..conversation.delivery import Delivery
from ..conversation import handover
from ..conversation.memory import MemoryStore
from ..conversation.service import (
    ConversationService,
    account_of as _account_of,
    make_chat_key,
    parse_chat_key,
    strip_isolation,
)
from .live import bind as live_bind  # noqa: F401
from ..agent.prompts import CAPABILITY_PROMPT
from .state import RuntimeState
from .config import QvQConfig
from .i18n import QvQI18n
from ..agent.persona import PersonaManager
from ..agent.runner import AgentRunner
from ..agent.tools import ToolContext, ToolRegistry
from ..bridge.ecosystem import EcosystemBridge
from ..bridge.mcp import MCPManager
from ..engine.base import ChatRequest  # noqa: F401
from ..engine.base import TaskSpec
from ..engine.pool import ModelPool
from ..extensions.host import ExtensionHost
from .scheduler import Scheduler
from .skills import SkillManager
from ..shared.version import __version__
from .authorization import (
    AUDIT_KEY,
    _master_config_users,
    framework_masters,
    is_admin_user,
    is_framework_master,
    tool_allowed,
)


class AdminMixin(RuntimeHost):
    def is_admin(self, user_id: str, origin: str = "chat", platform: str = "") -> bool:
        return is_admin_user(self.cfg, user_id, origin, platform, self._master_checker(), self.logger)

    def diagnose_admin(self, user_id: str, origin: str = "chat", platform: str = "") -> dict:
        """管理员判定诊断：框架版本/主人配置形态/各判定分支结果（whoami 命令与排障用）。"""
        framework_version = ""
        try:
            from importlib.metadata import version as _pkg_version

            framework_version = _pkg_version("ErisPulse")
        except Exception:
            try:
                import ErisPulse as _ep

                framework_version = str(getattr(_ep, "__version__", "") or "")
            except Exception:
                framework_version = "unknown"
        users = _master_config_users()
        global_ids, platform_ids = framework_masters()
        master_call = None
        master_error = ""
        try:
            master_call = bool(self._master_checker()(platform, str(user_id)))
        except Exception as e:
            master_error = str(e)
        admins = [str(a) for a in (getattr(self.cfg, "admins", []) or [])]
        uid = str(user_id)
        return {
            "framework_version": framework_version,
            "user_id": uid,
            "platform": str(platform or ""),
            "origin": str(origin or ""),
            "is_admin": self.is_admin(user_id, origin, platform),
            "master_is_master": master_call,
            "master_error": master_error,
            "master_users_shape": "list(global)"
            if isinstance(users, list)
            else ("dict(per-platform)" if isinstance(users, dict) else "missing"),
            "master_users": users if isinstance(users, (list, dict)) else None,
            "framework_global_masters": sorted(global_ids),
            "framework_platform_masters": {k: sorted(v) for k, v in platform_ids.items()},
            "framework_master_matched": is_framework_master(uid, platform),
            "admins": admins,
            "admins_matched": bool(admins) and uid in admins,
        }

    def check_tool_permission(self, tool, ctx) -> tuple[bool, str]:
        if bool(getattr(ctx, "_full_access_override", False)):
            return True, ""
        return tool_allowed(self.cfg, tool, ctx.user_id, ctx.origin, ctx.platform, self._master_checker())

    def _master_checker(self):
        def checker(platform: str, user_id: str) -> bool:
            from ErisPulse.Core import master

            return bool(master.is_master(platform or "", str(user_id)))

        return checker

    async def audit(self, tool: str, detail: dict, ctx=None) -> None:
        try:
            limit = int(getattr(self.cfg, "audit_limit", 5000) or 0)
            entry = {
                "ts": utils.now_ts(),
                "tool": tool,
                "detail": detail,
                "chat_key": getattr(ctx, "chat_key", "") if ctx is not None else "",
                "origin": getattr(ctx, "origin", "") if ctx is not None else "",
                "user_id": str(getattr(ctx, "user_id", "") or ""),
            }

            def _append(entries):
                if not isinstance(entries, list):
                    entries = []
                entries.append(entry)
                if limit > 0:
                    entries = entries[-limit:]
                return entries

            await utils.storage_aupdate(self.sdk, AUDIT_KEY, _append, [])
        except Exception as e:
            self.logger.debug(f"audit persist failed: {e}")

    async def _inbox_notice(self, chat_key: str, summary: str) -> None:
        try:
            key = EVENT_INBOX_KEY + "default"
            notice = {
                "id": f"notice-synthetic-{int(time.time() * 1000)}",
                "ts": round(time.time(), 3),
                "kind": "notice",
                "account": "default",
                "chat_key": str(chat_key or ""),
                "summary": utils.truncate(str(summary or ""), 300),
                "read": False,
            }

            def _append(entries):
                if not isinstance(entries, list):
                    entries = []
                entries.append(notice)
                return entries[-200:]

            await utils.storage_aupdate(self.sdk, key, _append, [])
        except Exception as e:
            self.logger.debug(f"inbox notice failed: {e}")
