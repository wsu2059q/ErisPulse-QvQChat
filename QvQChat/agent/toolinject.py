"""智能工具注入：按模型能力、工具规模与 token 预算选择全量注入或检索式注入。"""

from __future__ import annotations

import fnmatch
import re
import time
from dataclasses import dataclass, field
from typing import Any

from ..shared import utils
from .toolcatalog import (
    TOOL_SEARCH_NAME,
    ToolSearchIndex,
    schema_name,
    schema_tokens,
    schemas_tokens,
)

# 真正每轮都可能用到的核心工具（其余靠系统提示点名、最近使用或检索保留）
CORE_TOOLS = ("send_message", "recall", "a2ui", "load_skill")

# 小参数 / 轻量模型启发式：这类模型对工具查找元工具不敏感，需要一次性注入全部工具
_WEAK_MODEL_RE = re.compile(
    r"(?:^|[/:_\-.\s])(?:mini|nano|tiny|small|lite|micro)(?:$|[/:_\-.\s])"
    r"|(?<![a-z0-9])(?:(?:[1-9]|1[0-4])(?:\.[0-9])?b)(?![a-z0-9])",
    re.IGNORECASE,
)


def model_texts(model: str | None, info: dict[str, Any]) -> list[str]:
    values: list[str] = []
    for raw in (model, info.get("id"), info.get("model")):
        text = str(raw or "").strip().lower()
        if text and text not in values:
            values.append(text)
    return values


def model_matches_patterns(model: str | None, info: dict[str, Any], patterns: list[str]) -> bool:
    texts = model_texts(model, info)
    for raw in patterns or []:
        pattern = str(raw or "").strip().lower()
        if not pattern:
            continue
        for text in texts:
            if fnmatch.fnmatchcase(text, pattern):
                return True
            if pattern.endswith("*") and text.startswith(pattern[:-1]):
                return True
            if text == pattern or text.startswith(pattern + ":"):
                return True
    return False


def model_looks_small(model: str | None, info: dict[str, Any]) -> bool:
    joined = " ".join(model_texts(model, info))
    return bool(_WEAK_MODEL_RE.search(joined))


def _pattern_matches_name(name: str, patterns: list[str]) -> bool:
    for raw in patterns or []:
        rule = str(raw or "").strip()
        if not rule:
            continue
        if utils.match_pattern(name, [rule]):
            return True
        if fnmatch.fnmatchcase(name.lower(), rule.lower()):
            return True
    return False


def _mentioned_in_system(name: str, system: str) -> bool:
    if not system or not name:
        return False
    return re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", system) is not None


@dataclass
class InjectionPlan:
    """一次工具注入的决策结果。"""

    mode: str = "full"
    reason: str = ""
    active: list[dict] = field(default_factory=list)
    catalog: list[dict] = field(default_factory=list)
    meta_schema: dict | None = None
    injected_tokens: int = 0
    pinned: list[str] = field(default_factory=list)
    selected: list[str] = field(default_factory=list)
    hidden: list[str] = field(default_factory=list)
    restored: list[str] = field(default_factory=list)
    model: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "reason": self.reason,
            "model": self.model,
            "active_count": len([item for item in self.active if schema_name(item) != TOOL_SEARCH_NAME]),
            "catalog_count": len(self.catalog),
            "hidden_count": len(self.hidden),
            "injected_tokens": int(self.injected_tokens),
            "pinned": list(self.pinned),
            "selected": list(self.selected),
            "restored": list(self.restored),
            "tool_search": bool(self.meta_schema is not None),
        }


class ToolInjector:
    """智能注入决策：小集合/适配模型全量，大集合用检索 + tool_search 渐进披露。"""

    def __init__(self, runner: Any):
        self.runner = runner
        self.config = getattr(runner, "config", None)
        self.pool = getattr(runner, "pool", None)
        self._session_active: dict[str, dict[str, float]] = {}

    def _activate_ttl(self) -> float:
        try:
            return max(0.0, float(getattr(self.config, "tool_activate_ttl", 300) or 0))
        except (TypeError, ValueError):
            return 300.0

    def remember_activated(self, chat_key: str, names: list[str]) -> None:
        """记录本会话通过 tool_search 或直接调用激活过的工具，供后续回合复用。"""
        ttl = self._activate_ttl()
        key = str(chat_key or "")
        if not key or ttl <= 0 or not names:
            return
        now = time.time()
        bucket = {
            name: ts for name, ts in (self._session_active.get(key) or {}).items() if now - ts <= ttl
        }
        for raw in names:
            name = str(raw or "")
            if name:
                bucket[name] = now
        if len(bucket) > 32:
            bucket = dict(sorted(bucket.items(), key=lambda item: item[1], reverse=True)[:32])
        if len(self._session_active) > 256:
            self._session_active = {
                chat: values
                for chat, values in self._session_active.items()
                if any(now - ts <= ttl for ts in values.values())
            }
        self._session_active[key] = bucket

    def _restored_tools(self, chat_key: str, by_name: dict[str, dict]) -> list[str]:
        ttl = self._activate_ttl()
        key = str(chat_key or "")
        if not key or ttl <= 0:
            return []
        bucket = self._session_active.get(key)
        if not bucket:
            return []
        now = time.time()
        fresh = {name: ts for name, ts in bucket.items() if name in by_name and now - ts <= ttl}
        if fresh:
            self._session_active[key] = fresh
        else:
            self._session_active.pop(key, None)
        ordered = sorted(fresh.items(), key=lambda item: item[1], reverse=True)
        return [name for name, _ in ordered[:8]]

    def mode(self) -> str:
        raw = str(getattr(self.config, "tool_inject_mode", "intelligent") or "intelligent").strip().lower()
        if raw not in ("intelligent", "retrieval", "full", "legacy"):
            return "intelligent"
        return raw

    def resolve_model_info(self, model: str | None) -> dict[str, Any]:
        resolver = getattr(self.pool, "resolve_model", None)
        if callable(resolver):
            try:
                info = resolver(model or None)
                if isinstance(info, dict):
                    return dict(info)
            except Exception:
                pass
        if model:
            return {"id": str(model), "model": str(model).split(":")[-1]}
        return {}

    def _schema_budget(self, cfg: Any, model_info: dict[str, Any]) -> int:
        try:
            budget = max(0, int(getattr(cfg, "tool_inject_budget_tokens", 4000) or 0))
        except (TypeError, ValueError):
            budget = 4000
        if budget <= 0:
            return 0
        try:
            context_length = int(model_info.get("context_length") or 0)
        except (TypeError, ValueError):
            context_length = 0
        if context_length > 0:
            budget = min(budget, max(800, int(context_length * 0.25)))
        return budget

    def _meta_schema(self, ctx: Any) -> dict | None:
        cfg = self.config
        if not bool(getattr(cfg, "tool_search_enabled", True)):
            return None
        disabled = list(getattr(cfg, "disabled_tools", []) or [])
        if utils.match_pattern(TOOL_SEARCH_NAME, disabled):
            return None
        allowed = getattr(ctx, "allowed_tools", None)
        if allowed is not None and TOOL_SEARCH_NAME not in allowed:
            return None
        registry = getattr(self.runner, "registry", None)
        getter = getattr(registry, "get", None)
        if registry is None or not callable(getter) or getter(TOOL_SEARCH_NAME) is None:
            return None
        is_admin = getattr(self.runner, "_ctx_is_admin", None)
        visible = getattr(self.runner, "_tool_visible_nonadmin", None)
        try:
            admin = bool(is_admin(ctx)) if callable(is_admin) else True
        except Exception:
            admin = True
        if not admin and callable(visible):
            try:
                if not visible(TOOL_SEARCH_NAME):
                    return None
            except Exception:
                return None
        try:
            for schema in registry.llm_schemas(disabled=disabled):
                if schema_name(schema) == TOOL_SEARCH_NAME:
                    return schema
        except Exception:
            return None
        return None

    @staticmethod
    def _recent_tools(contexts: list, by_name: dict[str, dict]) -> list[str]:
        found: list[str] = []
        for message in reversed(contexts or []):
            if not isinstance(message, dict):
                continue
            for call in message.get("tool_calls") or []:
                if not isinstance(call, dict):
                    continue
                function = call.get("function") if isinstance(call.get("function"), dict) else {}
                name = str(function.get("name") or call.get("name") or "")
                if name in by_name and name not in found:
                    found.append(name)
            if len(found) >= 6:
                break
        return found

    async def plan(
        self,
        schemas: list[dict],
        *,
        system: str,
        contexts: list,
        ctx: Any,
        model: str | None = None,
        query: str = "",
    ) -> InjectionPlan:
        cfg = self.config
        catalog = [
            schema
            for schema in schemas
            if schema_name(schema) and schema_name(schema) != TOOL_SEARCH_NAME
        ]
        names = [schema_name(schema) for schema in catalog]
        by_name = {schema_name(schema): schema for schema in catalog}
        mode = self.mode()
        meta_schema = self._meta_schema(ctx)
        model_info = self.resolve_model_info(model)
        texts = model_texts(model, model_info)
        model_label = texts[0] if texts else ""
        patterns = list(getattr(cfg, "tool_full_inject_models", []) or [])
        forced_by_list = model_matches_patterns(model, model_info, patterns)
        weak_model = model_looks_small(model, model_info)
        try:
            threshold = max(0, int(getattr(cfg, "tool_inject_threshold", 12) or 0))
        except (TypeError, ValueError):
            threshold = 12
        budget = self._schema_budget(cfg, model_info)
        total_tokens = schemas_tokens(catalog)

        is_full = False
        reason = ""
        if mode == "full":
            is_full, reason = True, "mode-full"
        elif not names:
            is_full, reason = True, "empty"
        elif forced_by_list:
            is_full, reason = True, "model-list"
        elif mode == "retrieval":
            is_full, reason = False, ""
        elif len(names) <= threshold:
            is_full, reason = True, "under-threshold"
        elif mode == "intelligent" and weak_model:
            is_full, reason = True, "weak-model"
        elif mode == "intelligent" and budget > 0 and total_tokens <= budget:
            is_full, reason = True, "within-budget"

        if is_full:
            return InjectionPlan(
                mode=mode,
                reason=reason,
                active=list(catalog),
                catalog=list(catalog),
                meta_schema=None,
                injected_tokens=total_tokens,
                pinned=list(names),
                selected=[],
                hidden=[],
                model=model_label,
            )

        pinned: list[str] = []

        def pin(name: str) -> None:
            if name in by_name and name not in pinned:
                pinned.append(name)

        for name in CORE_TOOLS:
            pin(name)
        always_include = list(getattr(cfg, "tool_select_always_include", []) or [])
        for name in names:
            if _pattern_matches_name(name, always_include):
                pin(name)
        for name in names:
            if _mentioned_in_system(name, system):
                pin(name)
        for name in self._recent_tools(contexts, by_name):
            pin(name)
        restored: list[str] = []
        for name in self._restored_tools(str(getattr(ctx, "chat_key", "") or ""), by_name):
            if name not in pinned:
                restored.append(name)
                pin(name)

        try:
            top_k = max(1, int(getattr(cfg, "tool_inject_top_k", 10) or 10))
        except (TypeError, ValueError):
            top_k = 10
        active_schemas = [by_name[name] for name in pinned]
        active_names = set(pinned)
        used_tokens = sum(schema_tokens(schema) for schema in active_schemas)
        selected: list[str] = []
        candidates = [schema for schema in catalog if schema_name(schema) not in active_names]
        if candidates and top_k > 0 and query.strip():
            ranked = ToolSearchIndex(candidates).search(query, limit=min(top_k, len(candidates)))
            for schema in ranked:
                name = schema_name(schema)
                if name in active_names:
                    continue
                cost = schema_tokens(schema)
                if budget > 0 and active_schemas and used_tokens + cost > budget:
                    continue
                active_schemas.append(schema)
                active_names.add(name)
                selected.append(name)
                used_tokens += cost
                if len(selected) >= top_k:
                    break

        hidden = [name for name in names if name not in active_names]
        injected_tokens = used_tokens
        if hidden and meta_schema is not None:
            active_schemas.append(meta_schema)
            injected_tokens += schema_tokens(meta_schema)
        else:
            meta_schema = None
        return InjectionPlan(
            mode=mode,
            reason="retrieval",
            active=active_schemas,
            catalog=list(catalog),
            meta_schema=meta_schema,
            injected_tokens=injected_tokens,
            pinned=pinned,
            selected=selected,
            hidden=hidden,
            restored=restored,
            model=model_label,
        )


def parse_search_matches(output: str) -> list[str]:
    """从 tool_search 的 JSON 文本输出里解析匹配到的工具名。"""
    import json

    try:
        data = json.loads(str(output or ""))
    except (json.JSONDecodeError, TypeError, ValueError):
        return []
    if not isinstance(data, dict):
        return []
    matches = data.get("matches")
    if not isinstance(matches, list):
        return []
    names: list[str] = []
    for item in matches:
        if isinstance(item, dict):
            name = str(item.get("name") or "")
        else:
            name = str(item or "")
        if name and name not in names:
            names.append(name)
    return names
