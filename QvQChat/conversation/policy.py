"""会话级策略存储：屏蔽（muted）/ 低token（low_token）/ 资源优先级（priority）。

键 ``QvQChat:chatcfg:{chat_key}`` 单 KV / 会话，值为
``{"muted": bool, "low_token": bool, "priority": "high"|"normal"|"low"}``。

- ``muted``：消息完全不触发回复与旁听（_on_message 最前早闸，省资源也保隐私）。
- ``low_token``：低token模式——系统提示词瘦身（跳过 kb/技能/画像等重组件）、
  历史窗口与单条长度收紧（service.prepare 消费）。
- ``priority``：并发闸门优先级偏移（engine/gate 数值越小越先拿到空位），
  high=-2（满载时先于其它直答）/ normal=0（不干预）/ low=+5（让位）。

全局侧：``chat_listen_mode``=whitelist 时仅 ``chat_whitelist`` 名单内会话响应。

存储访问全部走异步接口（aget/aset）：框架同步 get/set 在事件循环内会经
AsyncBridge 阻塞（超时返回 None），get_policy/set_policy/listen_allowed/
budget_effective 一律 async def，调用方必须 await。
priority_offset / apply_priority 为纯计算，保持同步。
"""

from __future__ import annotations

from typing import Any

POLICY_PREFIX = "QvQChat:chatcfg:"
PRIORITY_LEVELS = ("high", "normal", "low")
# gate 语义：数值越小越先拿到并发空位；0=用户直答、6=插话/子智能体、8=后台
PRIORITY_OFFSET = {"high": -2, "normal": 0, "low": 5}


async def get_policy(sdk: Any, chat_key: str) -> dict:
    """读会话策略；缺省 {muted: False, low_token: False, priority: "normal", session_budget: 0}。"""
    raw = {}
    try:
        raw = await sdk.storage.aget(POLICY_PREFIX + str(chat_key or ""), {})
    except Exception:
        raw = {}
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
    }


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
    """更新会话策略（只传要改的键），返回更新后的完整策略。非法值静默归一。

    存储只保留显式设置过的键：session_budget / turn_input_limit 传 None 删键
    （回到"跟随全局默认"），未传则不动——get_policy 规范化结果不再整包写回，
    否则默认值 0 会永久占据存储，"未设置=跟随全局默认"无法表达。
    """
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
            raw.pop("session_budget", None)  # 删键=回到"跟随全局默认"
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
    await sdk.storage.aset(POLICY_PREFIX + chat_key, raw)
    return await get_policy(sdk, chat_key)


async def migrate_legacy_policy_defaults(sdk) -> int:
    """旧版把 get_policy 的全量规范化结果整包写回，未设置的 session_budget 以 0 落库。

    0 在旧语义是"不限"，在新三态里是"显式不限"——恰好等价于旧行为，但会挡住
    全局默认（session_budget_default）生效。迁移把显式 0 删键：未单独设过的会话
    回到跟随全局默认；真想"该会话不限"的用户在面板重新设一次 0 即可。
    """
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
# 前缀匹配：填平台段（如 "onebot11:"）即可放行该平台全部会话
    return any(chat_key.startswith(entry) for entry in entries if entry)


async def budget_effective(sdk: Any, config: Any, chat_key: str) -> bool:
    """低token模式是否对该会话生效：显式开关（会话 low_token / 全局 budget_mode）
    或超限自动进入（daily_token_limit / 会话日限额命中且配置了 budget_auto_on_limit）。"""
    policy = await get_policy(sdk, chat_key)
    if policy.get("low_token") or bool(getattr(config, "budget_mode", False)):
        return True
    if not bool(getattr(config, "budget_auto_on_limit", False)):
        return False
    today_key = "QvQChat:usage:" + __import__("time").strftime("%Y-%m-%d")
    data = await sdk.storage.aget(today_key, {}) if hasattr(sdk, "storage") else {}
    if not isinstance(data, dict):
        return False
    global_limit = int(getattr(config, "daily_token_limit", 0) or 0)
    if global_limit > 0 and int(data.get("tokens", 0) or 0) >= global_limit:
        return True
    session_limit = session_limit_of(policy, config)
    if session_limit > 0:
        by_chat = data.get("by_chat")
        used = int((by_chat or {}).get(chat_key, 0) or 0) if isinstance(by_chat, dict) else 0
        if used >= session_limit:
            return True
    return False


def priority_offset(chat_key_policy: dict) -> int:
    """策略 → gate 优先级偏移量（纯计算，无存储访问，可安全同步调用）。"""
    return PRIORITY_OFFSET.get(str(chat_key_policy.get("priority") or "normal"), 0)


def apply_priority(chat_key_policy: dict, base: int) -> int:
    """在来源基准优先级上叠加会话策略偏移（钳制在 gate 合法区间；纯计算，无存储访问）。"""
    return max(-2, min(9, int(base) + priority_offset(chat_key_policy)))
