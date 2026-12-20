"""会话 API：会话、消息、分享、记忆与设置。"""

from __future__ import annotations

from pathlib import Path

from ..engine.base import ChatRequest

from ..shared import texts, utils
from ..shared.constants import UI_DEFAULTS_KEY
from ..chat.events import EVENT_INBOX_KEY
from ..shared.constants import COMPACT_STRATEGY_CHOICES
from ..conversation import handover
from ..conversation.policy import get_policy, set_policy
from ..conversation.service import parse_chat_key, strip_account, strip_isolation
from ..tools_builtin import agent as agent_tools
from .api_common import ApiError, api_handler, read_json, sget
from .sessions_api.accounts import AccountsApiMixin
from .sessions_api.memory import MemoryApiMixin
from .sessions_api.messages import MessagesApiMixin
from .sessions_api.settings import SettingsApiMixin
from .sessions_api.shares import SharesApiMixin
from .sessions_api.todo import TodoApiMixin
from .sessions_api.common import _sub_decoration

TEMPLATES = Path(__file__).parent / "templates"
SHARES_KEY = "QvQChat:shares"


class SessionsApiMixin(
    AccountsApiMixin,
    MessagesApiMixin,
    MemoryApiMixin,
    SharesApiMixin,
    SettingsApiMixin,
    TodoApiMixin,
):
    """会话域 API 组合；依赖宿主提供 self.main / self.sdk / self._query / self._live。"""
