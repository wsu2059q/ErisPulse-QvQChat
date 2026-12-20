from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..shared import texts


FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.DOTALL)

BUILTIN_SKILLS: list[dict] = [
    {
        "name": "erispulse-dev",
        "description": texts.t("skill.erispulse_dev.desc"),
        "body": """Develop or modify an ErisPulse module, then hot-reload it. Always verify APIs with
search_erispulse_docs / read_erispulse_doc instead of guessing — the docs are synced to the installed framework version.

## 0. Locate the target
- Find the module package (e.g. `Module/ErisPulse-Foo/Foo/Main.py`) and read `pyproject.toml` + the entry module before editing.
- Check how the module currently registers handlers/services: `get_meta()`, `get_load_strategy()`, `on_load`, `on_unload`.

## 1. Package skeleton (new module)
- `pyproject.toml` needs the entry point:
  ```toml
  [project.entry-points."erispulse.module"]
  Foo = "Foo:Main"
  ```
- `Foo/__init__.py` exports `Main`; `Foo/Main.py` defines `class Main(BaseModule)` with `ConfigClass` / `I18nClass`.
- Declare services in `get_meta(services=[{"name","description","signature"}, ...])` — `sdk.module.call` rejects undeclared services.
- Use `get_load_strategy()` priority to control load order (higher priority loads earlier).

## 2. Config & i18n conventions (this repo's style)
- Config is a dataclass (`BaseConfig`) where every field carries `_desc(key, text, group, order, widget...)` metadata for the settings UI.
- Text goes through a `texts.py` dict (zh-CN/zh-TW/en/ja/ru) or `I18nClass`; never hardcode user-facing strings.
- Storage: `sdk.storage.get/set` with a namespaced key like `Foo:state`; don't create your own DB.

## 3. Interop with QvQChat (optional)
- Register `qvq_settings` to appear in the QvQChat settings page.
- Register `qvq_schemas` to give QvQChat's eco bridge parameter-level schemas (otherwise only a weak signature-derived schema is used).
- Register `qvq_personas` to contribute personas; `qvq.observe` / `qvq.replied` lifecycle events to observe chat.
- To let members (not just admins) use your service through QvQChat, the operator must list it in `eco_safe` (`Module:service`).

## 4. Verify
- Syntax: `python -m compileall Foo` (or import the package).
- Unit tests: add `tests/` with pytest; run `python -m pytest tests/ -q`.
- Hot reload: call `reload_module` with the module name, then re-run the failing scenario.
- Check logs for `module reload` / lifecycle events; if reload fails, fix the import error and reload again.

## 5. Common pitfalls
- Service not declared in `get_meta` → call rejected even though the method exists.
- Forgetting `await` on async sdk calls; blocking I/O inside handlers (use `asyncio.to_thread`).
- Catching `Exception` and returning silently — log at least at debug level.
- Holding state on the class instead of the instance → survives reload incorrectly.""",
    },
    {
        "name": "self-config",
        "description": texts.t("skill.self_config.desc"),
        "body": """The manage_* tools are your configuration interface (admin/master only). Use them when the user asks in natural language — no dashboard needed.

## Personas — manage_personas
- action="list": personas, the global default and per-chat bindings (current chat included).
- action="save" with name and/or system (id optional): creates or updates a persona; built-in ids (assistant/concise/detailed) can be overridden.
- action="bind" with persona and optional chat_key (default = current chat); action="unbind" clears it.
- action="set_global" with persona_id makes it the default for unbound chats; action="clear_global" resets.

## Models — manage_models
- action="list": providers with masked keys, enabled models, current default.
- action="presets": preset base URLs (openai, deepseek, zhipu, ollama, custom, ...).
- action="save" with provider={id?, name, base_url, api_key, models:[{id, enabled, temperature?, max_tokens?}]}.
  - An empty api_key keeps the stored key of an existing provider.
  - Pass the FULL list of enabled models — it replaces the provider's list. If unsure which ids exist, fetch_models first.
- action="fetch_models" with provider={base_url, api_key?} (or provider_id to reuse stored credentials): lists the remote /models the user can pick from.
- action="set_default" with model_id="provider:model" (empty clears back to pool order).
- action="delete" with provider_id. Confirm before deleting.

## MCP servers — manage_mcp
- action="list" / "status": configured servers and live clients with their tool names.
- action="save": name plus either stdio (command, args, env) or http (url, headers). Saves and connects immediately; the result reports the tool count or the connection error.
- action="connect" / "disconnect" / "remove" with name. Confirm before removing.
- Newly connected tools register as mcp_<server>_<tool> and follow the normal permission rules.

## Module settings — manage_config
- action="get": all QvQChat settings, or one key.
- action="set" with updates={key: value}: valid QvQChat config keys only (unknown keys are rejected, values are type-checked). Covers every section: triggers, aggregate_window, forward behaviour (forward_external_reply / forward_args_chars / forward_output_chars), reply_quote, tool_select*, tool_inject*, tool_search*, web_*, docs_*, eco_*, context_compress_tokens, participation_*, plus the token/effort knobs: budget_mode, budget_auto_on_limit, daily_token_limit, user_daily_budget, reasoning_effort, aux_model, max_context_turns, turn_timeout.
- Examples: turn off auto-forwarding outside the card (`forward_external_reply=false`), widen the process summary (`forward_output_chars=800`), disable quoting (`reply_quote="off"`), let members use a module's service (`eco_safe=["Mod:service"]`) or veto a module's safe self-declaration (`eco_admin=["Mod:*"]`).
- Eco access is normally self-declared by the module via its `qvq_access` service; `eco_safe`/`eco_admin` are operator overrides only.
- Context-size knobs (when the user says "上下文太长/记不住旧事"): `context_compress_tokens` (compaction threshold; 0=auto from model window, smaller number = compact sooner, -1=off), `compact_every_turns` (proactive compaction every N turns, 10 default), `max_context_turns` (only carry the last N turns per request). Compact summaries also sink key facts into long-term memory (`compact_to_memory`), which the forgetting curve ages out gradually (`memory_forget`; user-created memories and importance-5 never expire).

## Session policy & usage — session_settings
- action="get" (chat_key optional, default = current chat): trigger_mode, listen_off, ui overrides (model/effort/density), muted, low_token, priority, session_budget, plus `low_token_active` (whether low-token mode is really in effect, including auto-on-limit) and `usage_today` (session tokens vs session_budget; global tokens vs daily_token_limit).
- action="set" with settings={...}: trigger_mode, listen_off, model, effort, density, muted (true = that chat goes FULLY silent — confirm before self-muting), low_token (lean prompt + tightened history for token saving), priority (high/normal/low — concurrency slot preference), session_budget (daily token cap for that chat, 0 = unlimited).
- Scope: ONE chat per key; the global equivalents live in manage_config (budget_mode, daily_token_limit).

## External plugin settings — manage_plugin_config
- action="list": modules that declared `qvq_settings` plus their ConfigClass fields (descriptions, types, secret flags).
- action="get" with module (and optional key): current values; secret fields are masked as "***".
- action="set" with module and values={key: value}: same declarative schema validation as the console plugin settings page; the target module receives its config update.
- Use this for TTS, QvQMemes, QvQStalker, MyServer and any other module exposing declarative settings. Never ask for or echo secret values in chat—point the operator to the console for keys/tokens.

Rules: never read back or repeat api keys in your replies; sanity-check a changed model pool with a quick ping if the user asks; settings that affect safety (security_level, trust_agent, owner_only, admin lists, eco_admin) deserve an explicit confirmation even from an admin.""",
    },
    {
        "name": "qvq-setup",
        "description": texts.t("skill.qvq_setup.desc"),
        "body": """Guide the operator through a complete QvQChat setup, one decision at a time. This is a conversation, not a dump of every setting.

## Working style
- Inspect before asking: use manage_models(list), manage_personas(list), manage_config(get), manage_triggers(list), list_scheduled_tasks and list_skills to see what already exists.
- Ask ONE question per turn, with a recommended default. Skip steps that are already configured; summarize what you found.
- Make one change, report the result, then move on. Never echo API keys or tokens.
- Confirm before destructive changes (delete provider/persona/MCP/trigger, owner_only, security_level, eco_admin).
- When a setting is better edited visually, say exactly where: Models / Personas / Skills / MCP / Tasks in the console, or the chat header menu.

## Step 1 — model access (required)
- Ask which provider the operator uses (OpenAI-compatible / DeepSeek / Ollama / other).
- manage_models action="fetch_models" to list remote ids, then action="save" with the full model list, then action="set_default" if needed.
- After adding a model in the console, the console probes maximum concurrency and configures automatic transfer; do not duplicate that probe manually.
- Verify with manage_models action="list".

## Step 2 — identity and voice
- manage_personas action="list"; offer a default persona and per-chat binding.
- Ask for name, tone, boundaries; save with action="save", bind with action="bind".
- Configure reply_quote, forward_* only if the operator cares about message formatting.

## Step 3 — reply policy and safety
- owner_only, group listen mode / whitelist, user_rate_limit, daily_token_limit, session mute.
- Ask how the bot should behave in groups: only when mentioned, participate by trigger, or stay silent.
- manage_triggers action="list"/save for keyword or command triggers.

## Step 4 — memory and context
- Ask whether the bot should remember users long-term; set context_compress_tokens / compact_every_turns / compact_to_memory / max_context_turns.
- Use list_memory / remember only when the operator explicitly wants a fact stored.

## Step 5 — capabilities
- Web access, code/runtime tools, MCP servers, skills, ecosystem services (eco_safe).
- Enable only what the operator needs; explain the risk of full_access per session.
- External plugin settings: manage_plugin_config action="list" shows modules that declared a ConfigClass. For each relevant module use action="get" to read its declared fields and action="set" to apply values. These are the same declarative settings shown in the console's plugin settings.

## Step 6 — schedules and operations
- Create reminders or recurring tasks with create_scheduled_task (platform/target from the current chat).
- Recommend storage_auto_maintain, backups and usage limits.
- At the end, offer the qvq-tune skill to tune reply style, group behavior, memory and budgets interactively.
- End with a short checklist of what changed and what is still optional.

## Rules
- Never make up config keys; only use keys accepted by manage_config.
- If a tool fails, report the exact error and fall back to the console path.
- Do not ask for secrets in chat; ask the operator to enter API keys or plugin secrets in the console.""",
    },
    {
        "name": "qvq-tune",
        "description": texts.t("skill.qvq_tune.desc"),
        "body": """Turn QvQChat into the assistant the operator actually wants. This is an interactive settings session: ask one preference at a time, then apply it with the management tools.

## Start
- Read the current values with manage_config action="get" (relevant keys only) and session_settings action="get" for this chat. Summarize current choices in one line; skip questions already answered.
- Offer 2-3 concrete choices with a recommended default, not an open-ended schema dump.
- Apply one section at a time and report what changed. End with a compact diff and how to revert.

## Preferences to cover (skip what does not matter)
1. Persona and voice: persona binding, language, formality, emoji level, verbosity. Persona tools: manage_personas; per-chat bind with action="bind".
2. Reply shape: quote replies (reply_quote), message splitting (reply_split, split_min_length, sentence_split, sentence_max), typing rhythm (rhythm_humanize, min_delay, max_delay, total_delay_cap).
3. Process visibility: forward cards (forward_platforms, forward_threshold, forward_reply_chars, forward_args_chars, forward_output_chars, forward_external_reply), tool notices (tool_notice_mode), thinking persistence (persist_thinking).
4. Group behavior: chat_listen_mode, chat_whitelist, trigger_mode, manage_triggers for keyword/command triggers, user_rate_limit, user_mute_ai, owner_only.
5. Memory: compact_to_memory, context_compress_tokens, compact_every_turns, max_context_turns, facts_extract; remember/list_memory only when the operator asks.
6. Budget: budget_mode, daily_token_limit, user_daily_budget, session_budget (per chat via session_settings), low_token mode.
7. External plugin settings: manage_plugin_config action="list" returns modules with declarative ConfigClass fields. Ask about one module at a time, action="get" for current values, action="set" for changes. Secrets are masked; never echo them and never ask for them in chat—direct the operator to the plugin settings page.
8. Per-chat overrides: session_settings action="set" for model, effort, density, muted, low_token, priority, session_budget. These affect only the current chat; global equivalents live in manage_config.

## Mapping rules
- Only use keys accepted by manage_config; if unsure, read them first instead of guessing.
- Settings that affect safety or money (owner_only, user_rate_limit, daily_token_limit, full_access, eco_admin, plugin secrets) require explicit confirmation and a short consequence summary.
- Do not enable tools, MCP servers or ecosystem services the operator does not ask for.
- After applying, state the final values and one sentence on how to change them later.""",
    },
    {
        "name": "qvq-health",
        "description": texts.t("skill.qvq_troubleshoot.desc"),
        "body": """Diagnose QvQChat problems by symptom, in this order: observe → isolate → fix → verify. Use tools for facts; do not guess.

## No reply at all
1. get_current_event: platform, account, target, message text.
2. list_platforms / list_services: is the adapter loaded and is QvQChat connected?
3. session_settings action="get": listen_off, muted, trigger_mode, budget/usage.
4. manage_config action="get": owner_only, chat_whitelist, user_rate_limit, daily_token_limit.
5. manage_models action="list": is the pool non-empty and enabled?

## Wrong bot account sends
- Check account isolation / @account suffix and the task's account field; scheduled tasks send with the account that created them.
- list_scheduled_tasks and inspect the target/account columns.

## Empty or truncated replies
- manage_models list + a quick model test; empty content is treated as failure and may fall through the chain.
- Check max_tokens / max_output_tokens and reasoning_effort; reasoning models may spend the budget on thinking.

## Context too long / forgets old turns
- Check context_compress_tokens, compact_every_turns, max_context_turns, tool_output_keep.
- Reduce context or enable compaction; do not silently delete user data.

## Tools or MCP failures
- list_skills / manage_mcp status; verify the server connects and the tool is registered.
- Check permissions (safe vs admin) and the tool's schema; report the exact error text.

## Scheduled tasks not firing
- list_scheduled_tasks: next_run, enabled state, target/account.
- Check whether the Cron module is available and whether the task is delegated; use run_scheduled_task to test once.

## Attachments unreadable
- list_files("uploads") and read_file("uploads/<name>").
- PDF/DOCX/XLSX/PPTX are text-extracted automatically; legacy .doc/.xls/.ppt must be converted.
- Old global upload paths are migrated to the session sandbox on startup; if missing, ask for a re-upload.

## Verification
- After each fix, verify with the smallest possible action (a ping, one message, one task run) and report what changed. Never claim success without evidence.""",
    },
]


def parse_skill_md(text: str) -> tuple[dict, str]:
    meta: dict = {}
    body = text.strip()
    match = FRONTMATTER_RE.match(body)
    if match:
        for line in match.group(1).splitlines():
            if ":" in line:
                key, _, value = line.partition(":")
                meta[key.strip().lower()] = value.strip()
        body = body[match.end() :]
    if not meta.get("name"):
        first = body.strip().splitlines()[0].lstrip("# ").strip() if body.strip() else ""
        if first:
            meta["name"] = first[:40]
    return meta, body.strip()


class SkillManager:
    _NAME_STOPWORDS = {
        "the",
        "and",
        "for",
        "with",
        "this",
        "that",
        "then",
        "from",
        "please",
        "help",
        "me",
        "you",
        "your",
        "use",
        "using",
        "used",
        "how",
        "what",
        "when",
        "where",
        "why",
        "can",
        "could",
        "would",
    }

    def __init__(self, sdk: Any, config: Any):
        self.sdk = sdk
        self.config = config
        self._store_key = "QvQChat:skills"
        self._external_provider = None

    def set_external_provider(self, provider) -> None:
        """注入外部技能来源（返回 [{name, description, body, enabled, source}]）。"""
        self._external_provider = provider

    def _external_skills(self) -> list[dict]:
        if self._external_provider is None:
            return []
        try:
            items = self._external_provider() or []
        except Exception:
            return []
        result = []
        for item in items:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            result.append(
                {
                    "name": name,
                    "description": str(item.get("description") or ""),
                    "body": str(item.get("body") or ""),
                    "source": str(item.get("source") or "module"),
                    "enabled": bool(item.get("enabled", True)) and name not in self._disabled(),
                }
            )
        return result

    def skills_dir(self) -> Path:
        raw = str(getattr(self.config, "skills_dir", "") or "data/QvQChat/skills")
        return Path(raw).expanduser()

    def _disabled(self) -> list[str]:
        return [str(s) for s in (getattr(self.config, "skills_disabled", []) or [])]

    def _file_skills(self) -> list[dict]:
        result: list[dict] = []
        directory = self.skills_dir()
        if not directory.is_dir():
            return result
        for path in sorted(directory.glob("*.md")):
            try:
                meta, body = parse_skill_md(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            name = str(meta.get("name") or path.stem)
            result.append(
                {
                    "name": name,
                    "description": str(meta.get("description") or ""),
                    "body": body,
                    "source": "file",
                    "path": str(path),
                    "enabled": name not in self._disabled(),
                }
            )
        return result

    async def _stored_skills(self) -> list[dict]:
        stored = await self.sdk.storage.aget(self._store_key, {})
        result: list[dict] = []
        if isinstance(stored, dict):
            for name, data in stored.items():
                if not isinstance(data, dict):
                    continue
                result.append(
                    {
                        "name": name,
                        "description": str(data.get("description") or ""),
                        "body": str(data.get("body") or ""),
                        "source": "dashboard",
                        "enabled": name not in self._disabled(),
                    }
                )
        return sorted(result, key=lambda s: s["name"])

    def _builtin_skills(self) -> list[dict]:
        gates = {
            "self-config": bool(getattr(self.config, "self_config", True)),
            "qvq-setup": bool(getattr(self.config, "self_config", True)),
            "qvq-tune": bool(getattr(self.config, "self_config", True)),
            "qvq-health": bool(getattr(self.config, "self_config", True)),
            "erispulse-dev": bool(getattr(self.config, "skill_dev", True)),
        }
        disabled = set(self._disabled())
        return [
            {
                "name": s["name"],
                "description": s["description"],
                "body": s["body"],
                "source": "builtin",
                "enabled": s["name"] not in disabled,
            }
            for s in BUILTIN_SKILLS
            if gates.get(s["name"], True)
        ]

    async def list_skills(self) -> list[dict]:
        merged = {s["name"]: s for s in self._builtin_skills()}
        for s in self._external_skills():
            merged.setdefault(s["name"], s)
        for s in self._file_skills():
            merged.setdefault(s["name"], s)
        for s in await self._stored_skills():
            merged[s["name"]] = s
        return sorted(merged.values(), key=lambda s: s["name"])

    async def get_skill(self, name: str) -> dict | None:
        for skill in await self.list_skills():
            if skill["name"] == name:
                return skill
        return None

    async def save_skill(self, name: str, description: str, body: str) -> dict:
        name = str(name).strip()
        if not name:
            raise ValueError(texts.t("skills_name_required"))
        stored = await self.sdk.storage.aget(self._store_key, {})
        if not isinstance(stored, dict):
            stored = {}
        stored[name] = {"description": description, "body": body}
        await self.sdk.storage.aset(self._store_key, stored)
        return {"name": name, "description": description, "body": body, "source": "dashboard"}

    async def delete_skill(self, name: str) -> bool:
        stored = await self.sdk.storage.aget(self._store_key, {})
        if isinstance(stored, dict) and name in stored:
            del stored[name]
            await self.sdk.storage.aset(self._store_key, stored)
            return True
        path = self.skills_dir() / f"{name}.md"
        if path.is_file():
            path.unlink()
            return True
        return False

    def set_enabled(self, name: str, enabled: bool) -> None:
        """启用/禁用开关走框架配置 API（sdk.config.setConfig，非 KV 存储）："""
        disabled = self._disabled()
        if enabled and name in disabled:
            disabled.remove(name)
        elif not enabled and name not in disabled:
            disabled.append(name)
        self.sdk.config.setConfig("QvQChat.skills_disabled", disabled)

    async def propose_from_run(self, user_text: str, result: Any) -> dict | None:
        """从一次完成的运行中提炼技能草稿，返回 {name, description, steps} 或 None。"""
        user_text = str(user_text or "").strip()
        trace = list(getattr(result, "tool_trace", None) or [])
        if not user_text or not trace:
            return None
        sequence: list[str] = []
        for entry in trace:
            name = str(entry.get("tool") or "") if isinstance(entry, dict) else ""
            if name and (not sequence or sequence[-1] != name):
                sequence.append(name)
        if not sequence:
            return None
        words = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", user_text)]
        candidates = [w for w in words if w not in self._NAME_STOPWORDS]
        name = (candidates[0] if candidates else "task-" + sequence[0])[:32]
        if await self.get_skill(name) is not None:
            return None
        reply_lines = str(getattr(result, "text", "") or "").strip().splitlines()
        description = (reply_lines[0].strip() if reply_lines and reply_lines[0].strip() else user_text)[:120]
        steps: list[str] = []
        for index, entry in enumerate(trace[:12]):
            if not isinstance(entry, dict):
                continue
            tool = str(entry.get("tool") or "")
            if not tool:
                continue
            arguments = str(entry.get("arguments") or "").strip()
            steps.append(f"{len(steps) + 1}. 调用 {tool}" + (f"（参数: {arguments[:80]}）" if arguments else ""))
        if not steps:
            return None
        return {"name": name, "description": description, "steps": steps}
