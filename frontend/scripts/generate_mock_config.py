"""Generate the demo mock's full config schema from the runtime config declaration.

Run with the project environment: `uv run python frontend/scripts/generate_mock_config.py`.
"""

from __future__ import annotations

import json
from dataclasses import fields as dc_fields
from pathlib import Path
from typing import Any

from QvQChat.runtime.config import QvQConfig
from QvQChat.runtime.i18n import QvQI18n

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "frontend" / "public" / "mock-config.js"
LANGS = ("zh-CN", "zh-TW", "en", "ja", "ru")

MODEL_CHOICES = [
    "deepseek:deepseek-chat",
    "deepseek:deepseek-reasoner",
    "siliconflow:Qwen/Qwen2.5-72B-Instruct",
    "siliconflow:deepseek-ai/DeepSeek-V3",
]
TOOL_NAMES = [
    "send_message",
    "run_command",
    "run_python",
    "web_search",
    "web_fetch",
    "knowledge_search",
    "memory_write",
    "todo_write",
    "spawn_agent",
    "handover_session",
    "schedule_create",
    "search_erispulse_docs",
    "eco_QvQMemes_send_sticker",
    "eco_QvQStalker_check_source",
    "mcp_docs_search",
    "mcp_repo_list",
]
SKILL_NAMES = ["weekly", "rename", "stalker"]
CHAT_KEYS = [
    "onebot11:group:1049",
    "onebot11:private:643319481",
    "dashboard:private:web",
    "onebot11:group:8871",
    "onebot11:group:2210",
    "onebot11:group:3301@SnowOvO",
    "yunhu:private:740318@小喵",
]
PLATFORMS = ["onebot11", "yunhu", "dashboard", "oopz"]
SERVICE_NAMES = [
    "QvQMemes:send_sticker",
    "QvQMemes:recall",
    "QvQStalker:check_source",
    "QvQStalker:status",
    "MyServer:status",
]
MASTER_CHOICES = ["10001", "643319481"]

DEMO_VALUES: dict[str, Any] = {
    "default_model": "deepseek:deepseek-chat",
    "temperature": 0.7,
    "trigger_mode": "all",
    "reply_private": True,
    "reply_at": True,
    "context_limit": 30,
    "max_tool_rounds": 50,
    "multi_agent": True,
    "spawn_agent_enabled": True,
    "tool_select": "auto",
    "tool_select_threshold": 50,
    "tool_timeout": 120,
    "subjob_timeout": 300,
    "handover_enabled": True,
    "memory_enabled": True,
    "kb_enabled": True,
    "trust_agent": False,
    "security_level": "standard",
    "audit_limit": 5000,
    "daily_token_limit": 10000000,
    "ui_auto_translate": True,
    "ui_page_size": 100,
    "language": "zh-CN",
    "bot_name": "小喵",
    "wake_prefixes": ["小喵", "喵"],
    "admins": ["10001", "643319481"],
    "humanize_enabled": True,
    "humanize_filter_enabled": True,
    "participation_enabled": True,
    "participation_strategy": "first_speak",
    "eco_panel_enabled": True,
    "mcp_enabled": True,
}


def choices_for(key: str, items: Any) -> Any:
    if key in ("admins", "notify_admins"):
        return MASTER_CHOICES
    mapping = {
        "admin_tools": TOOL_NAMES,
        "safe_tools": TOOL_NAMES,
        "disabled_tools": TOOL_NAMES,
        "chat_whitelist": CHAT_KEYS,
        "context_sources": CHAT_KEYS,
        "participation_groups": CHAT_KEYS,
        "participation_groups_exclude": CHAT_KEYS,
        "skills_disabled": SKILL_NAMES,
        "forward_platforms": PLATFORMS,
        "no_forward_platforms": PLATFORMS,
        "eco_safe": SERVICE_NAMES,
        "eco_admin": SERVICE_NAMES,
        "default_model": MODEL_CHOICES,
        "aux_model": MODEL_CHOICES,
        "handover_model": MODEL_CHOICES,
        "compact_model": MODEL_CHOICES,
        "tool_select_model": MODEL_CHOICES,
    }
    if key in mapping:
        return mapping[key]
    if items == "tools":
        return TOOL_NAMES
    if items == "skills":
        return SKILL_NAMES
    return None


def json_value(value: Any) -> Any:
    try:
        json.dumps(value)
        return value
    except TypeError:
        return str(value)


def build_fields(lang: str) -> list[dict[str, Any]]:
    defaults = QvQConfig()
    result: list[dict[str, Any]] = []
    for f in dc_fields(QvQConfig):
        meta = f.metadata or {}
        ui = dict(meta.get("ui") or {})
        key = f.name
        raw_desc = meta.get("description")
        fallback = str(raw_desc.get("default") or "") if isinstance(raw_desc, dict) else str(raw_desc or "")
        translated = getattr(QvQI18n, key, None)
        description = fallback
        if translated is not None:
            translations = getattr(translated, "translations", {}) or {}
            description = str(translations.get(lang) or getattr(translated, "default", "") or fallback)
        value = DEMO_VALUES.get(key, getattr(defaults, key, None))
        value = json_value(value)
        secret = bool(ui.get("secret"))
        if secret and value not in (None, ""):
            value = "******"
        widget = str(ui.get("widget") or "text")
        items = ui.get("items")
        if key == "task_models":
            widget = "model_map"
            items = ["chat", "chat_group", "chat_private", "compact", "title", "vision", "toolselect", "announce"]
        result.append(
            {
                "key": key,
                "value": value,
                "description": description,
                "group": str(ui.get("group") or "other"),
                "order": ui.get("order", 99),
                "widget": widget,
                "options": ui.get("options"),
                "type": QvQConfig.type_of(key),
                "min": ui.get("min"),
                "max": ui.get("max"),
                "step": ui.get("step"),
                "placeholder": ui.get("placeholder"),
                "secret": secret,
                "dangerous": bool(ui.get("dangerous")),
                "items": items,
                "choices": choices_for(key, items),
            }
        )
    return result


def main() -> None:
    groups = QvQConfig.groups()
    payload = {lang: {"fields": build_fields(lang), "groups": groups} for lang in LANGS}
    text = (
        "/* Generated by frontend/scripts/generate_mock_config.py from QvQConfig. */\n"
        "window.GENERATED_CONFIG_BY_LANG = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
        "window.GENERATED_CONFIG = window.GENERATED_CONFIG_BY_LANG['zh-CN'];\n"
    )
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT} ({len(payload['zh-CN']['fields'])} fields × {len(LANGS)} languages, {len(text.encode('utf-8'))} bytes)")


if __name__ == "__main__":
    main()
