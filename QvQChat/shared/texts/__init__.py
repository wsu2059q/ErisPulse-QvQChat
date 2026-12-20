"""界面文案
QvQChat 域的五语文案表与取值接口；文案按使用它的子包拆在同包各模块，此处合并为 STRINGS。
"""

from __future__ import annotations

import contextlib
from typing import Any

from ErisPulse.Core import i18n

from .agent import STRINGS as _agent
from .bridge import STRINGS as _bridge
from .cards import STRINGS as _cards
from .chat import STRINGS as _chat
from .commands import STRINGS as _commands
from .common import STRINGS as _common
from .conversation import STRINGS as _conversation
from .dashboard import STRINGS as _dashboard
from .engine import STRINGS as _engine
from .participation import STRINGS as _participation
from .runtime import STRINGS as _runtime
from .tool_catalog import STRINGS as _tool_catalog
from .tools_builtin import STRINGS as _tools_builtin

__all__ = ["DOMAIN", "STRINGS", "register_texts", "t"]

DOMAIN = "QvQChat"

STRINGS: dict[str, dict[str, str]] = {
    **_common,
    **_agent,
    **_bridge,
    **_chat,
    **_commands,
    **_cards,
    **_tool_catalog,
    **_conversation,
    **_dashboard,
    **_engine,
    **_participation,
    **_runtime,
    **_tools_builtin,
}


def register_texts() -> None:
    """把全部文案注册到框架 i18n，键路径为 QvQChat.<文案键>；重复注册覆盖旧值"""
    by_lang: dict[str, dict[str, str]] = {}
    for key, translations in STRINGS.items():
        for lang, text in translations.items():
            by_lang.setdefault(lang, {})[key] = text
    for lang, table in by_lang.items():
        i18n.register(lang, {f"{DOMAIN}.{key}": text for key, text in table.items()}, domain=DOMAIN)


def t(key: str, default: str | None = None, **kwargs: Any) -> str:
    """按当前语言取一条文案，并用关键字参数填充其中的占位符

    :param key: [str] 文案键
    :param default: [str | None] 文案缺失时的兜底文本，None 表示依次回退到英文文案与键名 (默认: None)
    :param kwargs: [Any] 填充 {name} 占位符的参数，按 str 规则代入
    :return: str 当前语言的文案；占位符填充失败时返回未填充的原文
    """
    if default is None:
        default = STRINGS.get(key, {}).get("en", key)
    text = i18n.t(f"{DOMAIN}.{key}", default=default, **kwargs)
    if kwargs and "{" in text:
        with contextlib.suppress(KeyError, IndexError, ValueError):
            text = text.format(**kwargs)
    return text
