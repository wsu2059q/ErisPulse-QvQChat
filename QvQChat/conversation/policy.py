"""会话级策略存储：屏蔽（muted）/ 低token（low_token）/ 资源优先级（priority）。"""

from __future__ import annotations

from typing import Any
from dataclasses import dataclass
from ..shared.constants import CONTEXT_HISTORY_TOKENS, CONTEXT_SOURCES_MAX, BUDGET_BEHAVIORS, BUDGET_HISTORY_TOKENS, BUDGET_HISTORY_TURNS, BUDGET_OUTPUT_TOKENS, BUDGET_PRESETS

__all__ = ["BudgetPolicy", "ContextPolicy", "get_policy", "get_policies", "set_policy", "budget_effective", "session_limit_of", "turn_input_limit_of", "migrate_legacy_policy_defaults", "listen_allowed", "priority_offset", "apply_priority"]

POLICY_PREFIX = "QvQChat:chatcfg:"
POLICY_MULTI_CHUNK = 128
PRIORITY_LEVELS = ("high", "normal", "low")
PRIORITY_OFFSET = {"high": -2, "normal": 0, "low": 5}


def _policy_from_raw(raw: Any) -> dict:
    if not isinstance(raw, dict):
        raw = {}
    priority = str(raw.get("priority") or "normal")
    if priority not in PRIORITY_LEVELS:
        priority = "normal"
    try:
        session_budget = max(0, int(raw.get("session_budget") or 0))
    except (TypeError, ValueError):
        session_budget = 0
    try:
        turn_input_limit = max(0, int(raw.get("turn_input_limit") or 0))
    except (TypeError, ValueError):
        turn_input_limit = 0
    return {
        "muted": bool(raw.get("muted", False)),
        "low_token": bool(raw.get("low_token", False)),
        "priority": priority,
        "session_budget": session_budget,
        "session_budget_set": "session_budget" in raw,
        "turn_input_limit": turn_input_limit,
        "turn_input_limit_set": "turn_input_limit" in raw,
        "full_access": bool(raw.get("full_access", False)),
        "prompt_parts": [str(item) for item in (raw.get("prompt_parts") or []) if str(item)],
        "prompt_parts_set": "prompt_parts" in raw,
        "budget_profile": str(raw.get("budget_profile") or ""),
        "budget_override": str(raw.get("budget_override") or ""),
        "group_greeting_mode": str(raw.get("group_greeting_mode") or ""),
        "group_greeting_prompt": str(raw.get("group_greeting_prompt") or ""),
        "welcome_members": raw.get("welcome_members"),
        "context_mode": str(raw.get("context_mode") or ""),
        "context_sources": raw.get("context_sources"),
        "context_share_accounts": raw.get("context_share_accounts"),
        "context_share_private_in_groups": raw.get("context_share_private_in_groups"),
        "context_memory_write": raw.get("context_memory_write"),
        "context_history_tokens": raw.get("context_history_tokens"),
        "budget_behaviors": list(raw.get("budget_behaviors") or []),
        "budget_behaviors_set": "budget_behaviors" in raw,
        **{key: raw[key] for key in ("budget_history_turns", "budget_history_tokens", "budget_output_tokens") if key in raw},
        **{key + "_set": key in raw for key in ("budget_history_turns", "budget_history_tokens", "budget_output_tokens")},
    }


async def get_policy(sdk: Any, chat_key: str) -> dict:
    """读会话策略；缺省 {muted: False, low_token: False, priority: "normal", session_budget: 0}。"""
    raw: Any = {}
    try:
        raw = await sdk.storage.aget(POLICY_PREFIX + str(chat_key or ""), {})
    except Exception:
        raw = {}
    return _policy_from_raw(raw)


async def get_policies(sdk: Any, chat_keys: list[str]) -> dict[str, dict]:
    """批量读取多个会话策略，一次存储查询取回存在的策略键。

    :param sdk: [Any] 框架 SDK
    :param chat_keys: [list[str]] 会话键列表
    :return: dict[str, dict] 会话键到策略字典的映射，每个键都有完整缺省值
    """
    keys = [str(key or "") for key in chat_keys]
    raw_map: dict[str, Any] = {}
    storage_keys = [POLICY_PREFIX + key for key in keys]
    try:
        for start in range(0, len(storage_keys), POLICY_MULTI_CHUNK):
            chunk = storage_keys[start : start + POLICY_MULTI_CHUNK]
            data = await sdk.storage.aget_multi(chunk)
            if isinstance(data, dict):
                raw_map.update(data)
    except Exception:
        raw_map = {}
    return {key: _policy_from_raw(raw_map.get(POLICY_PREFIX + key)) for key in keys}


def session_limit_of(policy: dict, config: Any) -> int:
    """会话日限额的三态合成：显式设置用显式值（0=本会话不限）；未设置跟随全局默认。"""
    if policy.get("session_budget_set"):
        return int(policy.get("session_budget") or 0)
    try:
        return max(0, int(getattr(config, "session_budget_default", 0) or 0))
    except (TypeError, ValueError):
        return 0


def turn_input_limit_of(policy: dict, config: Any) -> int:
    """单回合输入 token 上限的三态合成：会话显式值（0=不限）优先，未设置跟随全局。"""
    if policy.get("turn_input_limit_set"):
        return int(policy.get("turn_input_limit") or 0)
    try:
        return max(0, int(getattr(config, "turn_input_token_limit", 0) or 0))
    except (TypeError, ValueError):
        return 0


async def set_policy(sdk: Any, chat_key: str, **updates) -> dict:
    """更新会话策略（只传要改的键），返回更新后的完整策略。非法值静默归一。"""
    chat_key = str(chat_key or "")
    raw = {}
    try:
        raw = await sdk.storage.aget(POLICY_PREFIX + chat_key, {})
    except Exception:
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    if "muted" in updates:
        raw["muted"] = bool(updates["muted"])
    if "low_token" in updates:
        raw["low_token"] = bool(updates["low_token"])
    if "priority" in updates:
        priority = str(updates["priority"] or "normal").lower()
        raw["priority"] = priority if priority in PRIORITY_LEVELS else "normal"
    if "session_budget" in updates:
        value = updates["session_budget"]
        if value is None:
            raw.pop("session_budget", None)
        else:
            try:
                raw["session_budget"] = max(0, int(value or 0))
            except (TypeError, ValueError):
                raw["session_budget"] = 0
    if "turn_input_limit" in updates:
        value = updates["turn_input_limit"]
        if value is None:
            raw.pop("turn_input_limit", None)
        else:
            try:
                raw["turn_input_limit"] = max(0, int(value or 0))
            except (TypeError, ValueError):
                raw["turn_input_limit"] = 0
    if "full_access" in updates:
        raw["full_access"] = bool(updates["full_access"])
    if "prompt_parts" in updates:
        value = updates["prompt_parts"]
        if value is None:
            raw.pop("prompt_parts", None)
        else:
            cleaned = [str(item).strip() for item in (value if isinstance(value, list) else []) if str(item).strip()]
            if cleaned:
                raw["prompt_parts"] = cleaned
            else:
                raw.pop("prompt_parts", None)
    for name in ("context_mode", "context_sources", "context_share_accounts", "context_share_private_in_groups", "context_memory_write", "context_history_tokens"):
        if name not in updates:
            continue
        value = updates[name]
        if value is None or value == "":
            raw.pop(name, None)
        elif name == "context_mode":
            if value not in ("independent", "personal", "linked"):
                raise ValueError("invalid context mode")
            raw[name] = value
        elif name == "context_sources":
            if not isinstance(value, list) or len(value) > CONTEXT_SOURCES_MAX or any(not isinstance(item, str) for item in value):
                raise ValueError("invalid context sources")
            raw[name] = list(dict.fromkeys(value))
        elif name == "context_history_tokens":
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError("invalid context budget")
            raw[name] = value
        else:
            if not isinstance(value, bool):
                raise ValueError(name + " must be a boolean")
            raw[name] = value
    for name in ("group_greeting_mode", "group_greeting_prompt", "welcome_members"):
        if name not in updates:
            continue
        value = updates[name]
        if value is None or value == "":
            raw.pop(name, None)
        elif name == "group_greeting_mode" and value not in ("ai", "plain", "off"):
            raise ValueError("invalid greeting mode")
        elif name == "welcome_members" and not isinstance(value, bool):
            raise ValueError("welcome_members must be a boolean")
        else:
            raw[name] = value
    if "budget_override" in updates:
        value = str(updates["budget_override"] or "")
        if value not in ("", "on", "off"):
            raise ValueError("invalid budget override")
        if value:
            raw["budget_override"] = value
        else:
            raw.pop("budget_override", None)
    elif "low_token" in updates:
        raw.pop("budget_override", None)
    if "budget_profile" in updates:
        value = str(updates["budget_profile"] or "")
        if value and value not in BUDGET_PRESETS:
            raise ValueError("invalid budget profile")
        if value:
            raw["budget_profile"] = value
        else:
            raw.pop("budget_profile", None)
    if "budget_behaviors" in updates:
        value = updates["budget_behaviors"]
        if value is None:
            raw.pop("budget_behaviors", None)
        elif not isinstance(value, list) or any(item not in BUDGET_BEHAVIORS for item in value):
            raise ValueError("invalid budget behaviors")
        else:
            raw["budget_behaviors"] = list(dict.fromkeys(value))
    for name in ("budget_history_turns", "budget_history_tokens", "budget_output_tokens"):
        if name not in updates:
            continue
        value = updates[name]
        if value is None:
            raw.pop(name, None)
        elif not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError("invalid " + name)
        else:
            raw[name] = value
    await sdk.storage.aset(POLICY_PREFIX + chat_key, raw)
    return await get_policy(sdk, chat_key)


async def migrate_legacy_policy_defaults(sdk) -> int:
    """旧版把 get_policy 的全量规范化结果整包写回，未设置的 session_budget 以 0 落库。"""
    removed = 0
    try:
        keys = [k for k in await sdk.storage.aget_all_keys() if isinstance(k, str) and k.startswith(POLICY_PREFIX)]
    except Exception:
        return 0
    for key in keys:
        try:
            raw = await sdk.storage.aget(key, None)
            if not isinstance(raw, dict):
                continue
            if raw.get("session_budget") == 0 and raw.get("turn_input_limit", "absent") == "absent":
                raw.pop("session_budget", None)
                await sdk.storage.aset(key, raw)
                removed += 1
        except Exception:
            continue
    return removed


async def listen_allowed(config: Any, sdk: Any, chat_key: str) -> bool:
    """消息入口早闸：muted 或白名单模式未命中名单 → 不响应（含旁听）。"""
    chat_key = str(chat_key or "")
    if (await get_policy(sdk, chat_key)).get("muted"):
        return False
    if str(getattr(config, "chat_listen_mode", "all") or "all") != "whitelist":
        return True
    entries = [str(item or "").strip() for item in (getattr(config, "chat_whitelist", None) or [])]
    if not entries:
        return False
    return any(chat_key.startswith(entry) for entry in entries if entry)


@dataclass(frozen=True)
class ContextPolicy:
    """跨会话资料的引用与长期记忆写入策略。"""

    mode: str
    sources: tuple[str, ...]
    share_accounts: bool
    share_private_in_groups: bool
    memory_write: bool
    history_tokens: int

    @classmethod
    async def resolve(cls, sdk: Any, config: Any, chat_key: str, origin: str = "chat") -> ContextPolicy:
        """合成全局与会话策略；分享访客不读取其它会话资料。"""
        if origin == "share":
            return cls("independent", (), False, False, False, CONTEXT_HISTORY_TOKENS)
        policy = await get_policy(sdk, chat_key)
        mode = str(policy.get("context_mode") or getattr(config, "context_mode", "personal") or "personal")
        if mode not in ("independent", "personal", "linked"):
            mode = "personal"
        def value(name: str, default: Any) -> Any:
            return policy[name] if policy.get(name) is not None else getattr(config, name, default)
        return cls(mode, tuple(str(item) for item in value("context_sources", []))[:CONTEXT_SOURCES_MAX],
                   bool(value("context_share_accounts", False)), bool(value("context_share_private_in_groups", False)),
                   bool(value("context_memory_write", True)), max(0, int(value("context_history_tokens", CONTEXT_HISTORY_TOKENS))))

    def profile_allowed(self, chat_key: str) -> bool:
        """判断个人资料是否可自动注入当前会话。"""
        from .repository import account_of, parse_chat_key, strip_account, strip_isolation
        _, kind, _ = parse_chat_key(strip_account(strip_isolation(chat_key)))
        return self.mode != "independent" and (kind != "group" or self.share_private_in_groups) and (not account_of(chat_key) or self.share_accounts)

    def memory_visible(self, entry: dict, chat_key: str) -> bool:
        """按来源过滤个人记忆，不默认把私聊资料带入群聊。"""
        from .repository import account_of, parse_chat_key, strip_account, strip_isolation
        _, viewer_kind, _ = parse_chat_key(strip_account(strip_isolation(chat_key)))
        source = str(entry.get("source_chat_key") or "")
        _, source_kind, _ = parse_chat_key(strip_account(strip_isolation(source)))
        if self.mode == "independent":
            return False
        if account_of(chat_key) and not self.share_accounts and (not source or account_of(source) != account_of(chat_key)):
            return False
        if viewer_kind == "group" and not self.share_private_in_groups:
            return source_kind == "group" and (self.mode == "personal" or strip_isolation(source) == strip_isolation(chat_key) or source in self.sources)
        return True

    def to_dict(self) -> dict[str, Any]:
        """返回面板可解释的生效策略。"""
        return {"mode": self.mode, "sources": list(self.sources), "share_accounts": self.share_accounts,
                "share_private_in_groups": self.share_private_in_groups, "memory_write": self.memory_write, "history_tokens": self.history_tokens}


@dataclass(frozen=True)
class BudgetPolicy:
    """当前会话实际生效的低 token 行为。"""

    enabled: bool
    source: str
    preset: str
    behaviors: frozenset[str]
    history_turns: int
    history_tokens: int
    output_tokens: int

    def has(self, behavior: str) -> bool:
        """判断一个行为是否生效。"""
        return self.enabled and behavior in self.behaviors

    def trim_history(self, contexts: list) -> list:
        """按完整回合应用历史预算，不裁断工具调用和结果。"""
        if not self.has("trim_history"):
            return contexts
        import json
        from .compactor import split_turns, merge_turns
        from ..engine.tokens import count_tokens

        turns = split_turns(contexts)
        if self.history_turns:
            turns = turns[-self.history_turns:]
        kept, used = [], 0
        for turn in reversed(turns):
            messages = [{key: value for key, value in row.items() if key in {"role", "content", "tool_calls", "tool_call_id", "name"}} for row in turn if isinstance(row, dict)]
            cost = count_tokens(json.dumps(messages, ensure_ascii=False))
            if self.history_tokens and used + cost > self.history_tokens:
                break
            kept.append(turn)
            used += cost
        return merge_turns(list(reversed(kept)))

    def to_dict(self) -> dict[str, Any]:
        """返回可用于配置面板与运行观测的策略。"""
        return {"enabled": self.enabled, "source": self.source, "preset": self.preset,
                "behaviors": sorted(self.behaviors) if self.enabled else [], "history_turns": self.history_turns,
                "history_tokens": self.history_tokens, "output_tokens": self.output_tokens}

    @classmethod
    async def resolve(cls, sdk: Any, config: Any, chat_key: str) -> BudgetPolicy:
        """合成全局、会话及自动超限策略。"""
        policy = await get_policy(sdk, chat_key)
        enabled = bool(policy.get("low_token") or getattr(config, "budget_mode", False))
        source = "session" if policy.get("low_token") else "global" if enabled else "off"
        override = policy.get("budget_override")
        if override == "on":
            enabled, source = True, "session"
        elif override == "off":
            enabled, source = False, "session_off"
        if not enabled and override != "off" and bool(getattr(config, "budget_auto_on_limit", False)):
            import time
            data = await sdk.storage.aget("QvQChat:usage:" + time.strftime("%Y-%m-%d"), {})
            data = data if isinstance(data, dict) else {}
            global_limit = int(getattr(config, "daily_token_limit", 0) or 0)
            session_limit = session_limit_of(policy, config)
            by_chat = data.get("by_chat") or {}
            if (global_limit > 0 and int(data.get("tokens", 0) or 0) >= global_limit) or (session_limit > 0 and isinstance(by_chat, dict) and int(by_chat.get(chat_key, 0) or 0) >= session_limit):
                enabled, source = True, "auto_limit"
        preset = str(policy.get("budget_profile") or getattr(config, "budget_profile", "economy") or "economy")
        if preset not in BUDGET_PRESETS:
            preset = "economy"
        selected = policy.get("budget_behaviors") if policy.get("budget_behaviors_set") else getattr(config, "budget_behaviors", [])
        behaviors = frozenset(str(item) for item in (selected or []) if item in BUDGET_BEHAVIORS) if preset == "custom" else frozenset(BUDGET_PRESETS[preset])
        def limit(name: str, default: int) -> int:
            return max(0, int(policy[name] if policy.get(name + "_set") else getattr(config, name, default)))
        return cls(enabled, source, preset, behaviors, limit("budget_history_turns", BUDGET_HISTORY_TURNS),
                   limit("budget_history_tokens", BUDGET_HISTORY_TOKENS), limit("budget_output_tokens", BUDGET_OUTPUT_TOKENS))


async def budget_effective(sdk: Any, config: Any, chat_key: str) -> bool:
    """低token模式是否对该会话生效：显式开关（会话 low_token / 全局 budget_mode）"""
    return (await BudgetPolicy.resolve(sdk, config, chat_key)).enabled


def priority_offset(chat_key_policy: dict) -> int:
    """策略 → gate 优先级偏移量（纯计算，无存储访问，可安全同步调用）。"""
    return PRIORITY_OFFSET.get(str(chat_key_policy.get("priority") or "normal"), 0)


def apply_priority(chat_key_policy: dict, base: int) -> int:
    """在来源基准优先级上叠加会话策略偏移（钳制在 gate 合法区间；纯计算，无存储访问）。"""
    return max(-2, min(9, int(base) + priority_offset(chat_key_policy)))
