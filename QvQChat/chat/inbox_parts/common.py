"""消息入口公共件：触发判定、限频、聚合、排队与冷启动回填。"""

from __future__ import annotations

import asyncio
import base64
import json
import mimetypes
import random
import re
import time
import traceback
from pathlib import Path

from ...shared import texts, utils
from ...agent.tools import ToolContext
from ...core.constants import CONFIRM_NO_WORDS
from ...core.errors import QvQChatError
from ...conversation import handover
from ...conversation import media as media_mod
from ...conversation.policy import apply_priority, get_policy, listen_allowed, session_limit_of, turn_input_limit_of
from ...conversation.service import DASHBOARD_PLATFORM, make_chat_key, parse_chat_key, strip_isolation
from ...runtime.live import bind as live_bind
from ...shared.utils import strip_stray_tags
from ...conversation.delivery import strip_output_tag
from ...engine import tokens
from ...engine.base import ChatRequest, TaskSpec
from ..recovery import INFLIGHT_KEY_PREFIX, RecoveryMixin

CONFIRM_WORDS = {"确认", "確認", "确定", "確定", "是", "confirm", "yes", "y", "ok"}

_THINK_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)

_STOP_PHRASE_RE = re.compile(
    r"^[\s，,。！!？?~～*@·]*(?:"
    r"停+|停止|停下|住手|住口|住嘴|闭嘴|打住|"
    r"别说了|别发了|别弄了|别做了|别搞了|"
    r"取消|算了|算了算了|够了|"
    r"stop|cancel|quit"
    r")[\s，,。！!？?~～*·吧啊呀啦嘛哦]*$",
    re.IGNORECASE,
)

_HANDOVER_EXIT_RE = re.compile(
    r"\[{1,2}\s*(?:交還|交还|handover[\s_-]?end|hand[\s_-]?back)\s*\]{1,2}",
    re.IGNORECASE,
)

_HANDOVER_EXIT_PHRASE_RE = re.compile(
    r"^[\s，,。！!？?~～*@·]*(?:"
    r"(?:退出|结束)(?:会话让渡|让渡|扮演|角色扮演|扮演游戏|游戏)|"
    r"(?:会话让渡|让渡|扮演|游戏)(?:结束|退出)|停止扮演|不玩了"
    r")[\s，,。！!？?~～*·吧啊呀啦嘛哦]*$",
)

_HANDOVER_ABORT_DROOL = "drool"
_HANDOVER_ABORT_TIMEOUT = "timeout"


class _HandoverAbort(QvQChatError):
    """让渡回合中止信号：reason 为 drool（思考外泄）或 timeout（超时）"""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = str(reason)


def _is_stop_phrase(text: str) -> bool:
    return bool(_STOP_PHRASE_RE.match(str(text or "").strip()))


def _noop(*_args, **_kwargs) -> None:
    pass


def _json_line_of(raw: str) -> str:
    cleaned = _THINK_RE.sub("", str(raw or ""))
    m = re.search(r"\{[\s\S]*\}", cleaned)
    if not m:
        return ""
    try:
        data = json.loads(m.group(0))
    except Exception:
        return ""
    if not isinstance(data, dict):
        return ""
    return str(data.get("line") or "").strip()


TRIGGER_RANK = {"all": 0, "at_only": 1, "lurk": 2, "off": 3}


def _num_or_none(value) -> float | None:
    try:
        parsed = float(value)
        return parsed if parsed > 0 else None
    except (TypeError, ValueError):
        return None


def _int_or_none(value) -> int | None:
    parsed = _num_or_none(value)
    return int(parsed) if parsed else None


DUP_DELIVERY_WINDOW = 6.0

RATE_WINDOW_CAP = 512


def is_self_event(cfg, sdk, event) -> bool:
    """H2 自身出站回环判定：sender 等于当前接收账户的稳定 id 或适配器 bot id 即视为回声。"""
    if not bool(getattr(cfg, "humanize_echo_filter", True)):
        return False
    sender = str(event.get_user_id() or "")
    if not sender:
        return False
    for probe in (
        lambda: event.get_self_user_id(),
        lambda: event.get_self_account_id(),
        lambda: event.get("self_id"),
        lambda: (event.get("self") or {}).get("user_id"),
        lambda: (event.get("self") or {}).get("account_id"),
    ):
        try:
            value = probe()
        except Exception:
            value = None
        if value and str(value) == sender:
            return True
    try:
        info_getter = getattr(event, "get_self_info", None)
        info = info_getter() if callable(info_getter) else {}
        if isinstance(info, dict):
            for key in ("user_id", "account_id"):
                value = info.get(key)
                if value and str(value) == sender:
                    return True
    except Exception:
        pass
    try:
        adapter = sdk.adapter.get(event.get_platform() or "")
    except Exception:
        adapter = None
    for attr in ("self_id", "bot_id", "get_self_id"):
        value = getattr(adapter, attr, None)
        if callable(value):
            try:
                value = value()
            except Exception:
                value = None
        if value and str(value) == sender:
            return True
    return False


INTERRUPT_URGE_WORDS = ("？", "?", "在吗", "在么", "说话", "理我", "回我", "等等")
RECALL_WORDS = ("撤回", "说错", "发错", "不是这个", "删掉")


def detect_interrupt(
    text: str, is_at: bool, is_reply: bool, sender_gap: float | None, signals: list
) -> tuple[bool, bool]:
    """H3 硬打断判定：返回 (是否打断, 是否纠错需撤回)。"""
    enabled = set(str(x) for x in (signals or []) if str(x))
    if not enabled:
        return False, False
    text = str(text or "").strip()
    if "mention" in enabled and is_at:
        return True, False
    if "reply" in enabled and is_reply:
        return True, False
    if "burst" in enabled and sender_gap is not None and 0 < sender_gap <= 10:
        return True, False
    if "urge" in enabled and text and len(text) <= 12:
        if any(w in text for w in INTERRUPT_URGE_WORDS) or any(w in text for w in RECALL_WORDS):
            return True, any(w in text for w in RECALL_WORDS)
    return False, False


def debounce_window(cfg, is_group: bool, is_at: bool) -> float:
    """H2 防抖分级：私聊沿用 aggregate_window；群聊普通消息用群窗口，@ 触发压短。"""
    base = float(getattr(cfg, "aggregate_window", 5.0) or 0)
    if not is_group:
        return base
    group = float(getattr(cfg, "debounce_group_seconds", 2.0) or 0)
    if group <= 0:
        group = base
    if is_at:
        mention = float(getattr(cfg, "debounce_mention_seconds", 1.0) or 0)
        if mention > 0:
            return mention
    return group


_RECENT_MSGS: dict[str, list] = {}


def _dup_recent(chat_key: str, sender_id: str, text: str, window: float = 2.0) -> bool:
    import hashlib

    key = str(chat_key or "")
    fp = hashlib.sha1(f"{sender_id}\n{text}".encode("utf-8", "replace")).hexdigest()[:16]
    now = time.time()
    recent = _RECENT_MSGS.get(key)
    if recent is None:
        recent = []
        _RECENT_MSGS[key] = recent
    recent[:] = [item for item in recent if now - item[1] < window]
    if any(item[0] == fp for item in recent):
        return True
    recent.append((fp, now))
    if len(_RECENT_MSGS) > 512:
        for k in list(_RECENT_MSGS)[: len(_RECENT_MSGS) - 512]:
            _RECENT_MSGS.pop(k, None)
    return False


_BOTS_CACHE: dict[tuple, tuple] = {}


def _cached_platform_bots(sdk, platform: str) -> set[str]:
    now = time.time()
    key = (id(sdk), str(platform or ""))
    hit = _BOTS_CACHE.get(key)
    if hit and hit[1] is sdk and now - hit[0] < 60:
        return hit[2]
    ids: set[str] = set()
    started = time.perf_counter()
    try:
        bots = sdk.adapter.list_bots(platform) or {}
        per = bots.get(platform, bots) if isinstance(bots, dict) else {}
        if isinstance(per, dict):
            for key, item in per.items():
                if key:
                    ids.add(str(key))
                if isinstance(item, dict):
                    info = item.get("info") if isinstance(item.get("info"), dict) else {}
                    for value in (item.get("user_id"), item.get("account_id"), info.get("user_id"), info.get("account_id")):
                        if value:
                            ids.add(str(value))
    except Exception as e:
        ids = set()
        try:
            sdk.logger.debug(f"list_bots({platform}) failed: {e}")
        except Exception:
            pass
    try:
        adapter = sdk.adapter.get(platform)
        bot_ids = getattr(adapter, "_bot_ids", None)
        if isinstance(bot_ids, dict):
            for name, bot_id in bot_ids.items():
                if name:
                    ids.add(str(name))
                if bot_id:
                    ids.add(str(bot_id))
        accounts = getattr(adapter, "accounts", None)
        if isinstance(accounts, dict):
            getter = getattr(adapter, "_get_bot_id", None)
            for name, cfg in accounts.items():
                if name:
                    ids.add(str(name))
                bot_id = ""
                if callable(getter):
                    try:
                        bot_id = str(getter(name) or "")
                    except Exception:
                        bot_id = ""
                if not bot_id:
                    bot_id = str(getattr(cfg, "bot_id", "") or getattr(cfg, "user_id", "") or "")
                if bot_id:
                    ids.add(bot_id)
    except Exception:
        pass
    cost = (time.perf_counter() - started) * 1000
    if cost >= 50:
        try:
            sdk.logger.debug(f"list_bots({platform}) took {cost:.0f}ms bots={len(ids)}")
        except Exception:
            pass
    if len(_BOTS_CACHE) > 64:
        _BOTS_CACHE.clear()
    _BOTS_CACHE[key] = (now, sdk, ids)
    return ids


def _account_suffix_for(cfg, sdk, event) -> str:
    if not getattr(cfg, "account_isolation", True):
        return ""
    platform = ""
    try:
        platform = str(event.get_platform() or "")
        if len(_cached_platform_bots(sdk, platform)) < 2:
            return ""
        account = ""
        try:
            getter = getattr(event, "get_self_user_id", None)
            if callable(getter):
                account = str(getter() or "")
        except Exception:
            account = ""
        if not account:
            account = str(event.get_self_account_id() or "")
    except Exception:
        return ""
    return f"@{account}" if account else ""


def _seed_text_fingerprint(text: str) -> str:
    s = str(text or "").strip()
    s = re.sub(r"^\[[^\]]*\]\s*", "", s)
    s = re.sub(r"^[^\[\n]{1,40}\(\d{5,}\):\s*", "", s)
    s = re.sub(r"^\(\d{5,}\):\s*", "", s)
    return s[-200:]


def _seed_dedupe(rows, contexts) -> list:
    if not rows:
        return rows
    known = set()
    for message in contexts or []:
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, list):
                content = " ".join(str(part.get("text") or "") for part in content if isinstance(part, dict))
            text = str(content or "").strip()
            if text:
                known.add(_seed_text_fingerprint(text))
    out = []
    for row in rows:
        text = str((row or {}).get("text") or "").strip()
        if text and _seed_text_fingerprint(text) in known:
            continue
        known.add(_seed_text_fingerprint(text))
        out.append(row)
    return out
