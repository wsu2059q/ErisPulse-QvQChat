from __future__ import annotations

import asyncio
import re
from collections.abc import Callable

from ..core.tools import PublishResult
from ..shared import utils
from ..agent.tools import Tool
from ..shared.utils import sanitize_name, schema_from_signature

PREFIX = "eco_"
ECO_EXTENSION_ID = "qvq.eco"
SCHEMA_SERVICE = "qvq_schemas"
PERSONAS_SERVICE = "qvq_personas"
SETTINGS_SERVICE = "qvq_settings"
ACCESS_SERVICE = "qvq_access"
EXTENSIONS_SERVICE = "qvq_extensions"
LEGACY_PROMPTS_SERVICE = "qvq_prompts"
TRIGGERS_SERVICE = "qvq_triggers"
FLOWS_SERVICE = "qvq_flows"
ROLES_SERVICE = "qvq_roles"
EXT_CALL_TIMEOUT = 15.0


def _match_service_rules(module: str, service: str, rules) -> bool:
    for entry in rules or []:
        text = str(entry or "").strip()
        if not text:
            continue
        if ":" in text:
            mod_pat, _, svc_pat = text.partition(":")
        else:
            mod_pat, svc_pat = text, "*"
        if utils.match_pattern(module, [mod_pat]) and utils.match_pattern(service, [svc_pat]):
            return True
    return False


class EcosystemBridge:
    def __init__(self, main):
        self.main = main
        self.sdk = main.sdk
        self.registry = main.registry
        self._refresh_task: asyncio.Task | None = None
        self._refresh_lock = asyncio.Lock()
        self._tools_cache: list[Tool] = []
        self._publisher: Callable[[list[Tool]], PublishResult] = self._publish_to_registry
        self.info: dict = {"modules": 0, "tools": 0, "updated": 0.0}
        self._schemas: dict[str, dict] = {}
        self._access: dict[str, dict[str, str]] = {}
        self._ext_panel: list[dict] = []
        self._ext_skills: list[dict] = []
        self._ext_knowledge: list[dict] = []
        self._ext_prompts: list[dict] = []
        self._ext_personas: dict[str, list[str]] = {}
        self._prev_ext_personas: dict[str, list[str]] = {}

    def bind(self, publisher: Callable[[list[Tool]], PublishResult]) -> None:
        """切换工具发布入口，并重新发布已构建的工具。"""
        self._publisher = publisher
        self._flush()

    def unbind(self) -> None:
        """恢复默认工具发布入口，并重新发布已构建的工具。"""
        self._publisher = self._publish_to_registry
        self._flush()

    def _publish_to_registry(self, tools: list[Tool]) -> PublishResult:
        self.registry.adopt(ECO_EXTENSION_ID, tools)
        return PublishResult(owner=ECO_EXTENSION_ID, published=tuple(tool.name for tool in tools))

    def _flush(self) -> PublishResult:
        return self._publisher(list(self._tools_cache))

    def start(self) -> None:
        try:
            self.sdk.lifecycle.register("module.load", self._on_modules_changed)
            self.sdk.lifecycle.register("module.unload", self._on_modules_changed)
        except Exception as e:
            self.main.logger.warning(f"lifecycle register failed: {e}")

    async def _on_modules_changed(self, data) -> None:
        self.schedule_refresh()

    def schedule_refresh(self) -> None:
        if self._refresh_task is not None and not self._refresh_task.done():
            return
        self._refresh_task = asyncio.ensure_future(self._delayed_refresh())

    async def _delayed_refresh(self) -> None:
        await asyncio.sleep(1.0)
        try:
            info = await self.refresh()
            self.main.logger.info(f"ecosystem bridge refreshed: {info}")
        except Exception as e:
            self.main.logger.warning(f"ecosystem bridge refresh failed: {e}")

    async def refresh(self) -> dict:
        """串行化刷新入口：并发的刷新请求排队执行，工具不会注册两遍。"""
        async with self._refresh_lock:
            return await self._refresh_locked()

    async def _refresh_locked(self) -> dict:
        try:
            catalog = self.sdk.module.services() or {}
        except Exception as e:
            self.main.logger.warning(f"services() unavailable: {e}")
            catalog = {}
        if not isinstance(catalog, dict):
            catalog = {}
        include = set(getattr(self.main.cfg, "eco_include", []) or [])
        exclude = set(getattr(self.main.cfg, "eco_exclude", []) or ["QvQChat"])
        self._tools_cache = []
        self._flush()
        self._schemas = {}
        self._access = {}
        self._ext_skills = []
        self._ext_memories = []
        self._ext_knowledge = []
        self._ext_prompts = []
        self._ext_panel = []
        self.main.plugin_settings_catalog = {}
        self._prev_ext_personas = self._ext_personas
        self._ext_personas = {}
        used: set[str] = set()
        built_tools: list[Tool] = []
        module_count = 0
        external_triggers: dict[str, list[dict]] = {}
        external_flows: dict[str, list[dict]] = {}
        external_roles: dict[str, list[dict]] = {}
        for module_name, services in catalog.items():
            if module_name in exclude:
                continue
            if include and module_name not in include:
                continue
            if not isinstance(services, list):
                continue
            module_count += 1
            await self._collect_schemas(module_name)
            await self._collect_access(module_name)
            await self._collect_extensions(module_name)
            await self._collect_legacy_prompts(module_name)
            await self._collect_settings(module_name)
            for service in services:
                tool = self._build_tool(module_name, service, used)
                if tool is None:
                    continue
                built_tools.append(tool)
                used.add(tool.name)
            await self._collect_personas(module_name)
            await self._collect_triggers(module_name, external_triggers)
            await self._collect_flows(module_name, external_flows, external_roles)
        self._tools_cache = built_tools
        published = self._flush()
        tool_count = len(published.published)
        triggers = getattr(self.main, "triggers", None)
        if triggers is not None:
            try:
                await triggers.replace_external(external_triggers)
            except Exception as e:
                self.main.logger.debug(f"trigger sync failed: {e}")
        flows = getattr(self.main, "flows", None)
        if flows is not None:
            try:
                await flows.replace_external(external_flows, external_roles)
            except Exception as e:
                self.main.logger.debug(f"flow sync failed: {e}")
        for ids in self._prev_ext_personas.values():
            await self._remove_personas(ids)
        self._prev_ext_personas = {}
        self.info = {"modules": module_count, "tools": tool_count, "updated": utils.now_ts()}
        participation = getattr(self.main, "participation", None)
        if participation is not None:
            try:
                await participation.discover()
            except Exception as e:
                self.main.logger.debug(f"participation discover failed: {e}")
        media_router = getattr(getattr(self.main, "delivery", None), "media", None)
        if media_router is not None:
            try:
                await media_router.refresh()
            except Exception as e:
                self.main.logger.debug(f"media provider refresh failed: {e}")
        return dict(self.info)

    async def _call_optional(self, module: str, service: str):
        try:
            return await self.sdk.module.call(module, service, timeout=EXT_CALL_TIMEOUT)
        except Exception:
            return None

    async def _collect_schemas(self, module: str) -> None:
        schemas = await self._call_optional(module, SCHEMA_SERVICE)
        if isinstance(schemas, dict):
            self._schemas[module] = {str(name): schema for name, schema in schemas.items() if isinstance(schema, dict)}

    async def _collect_access(self, module: str) -> None:
        data = await self._call_optional(module, ACCESS_SERVICE)
        if not isinstance(data, dict):
            return
        declared = {}
        for name, value in data.items():
            level = str(value or "").strip().lower()
            if level in ("safe", "admin"):
                declared[str(name)] = level
        if declared:
            self._access[module] = declared

    async def _collect_legacy_prompts(self, module: str) -> None:
        data = await self._call_optional(module, LEGACY_PROMPTS_SERVICE)
        if not isinstance(data, list):
            return
        existing = {item["text"] for item in self._ext_prompts if item["module"] == module}
        for index, item in enumerate(data):
            if isinstance(item, str):
                text, priority = item.strip(), 0
            elif isinstance(item, dict):
                text = str(item.get("text") or "").strip()
                priority = item.get("priority", 0)
            else:
                continue
            if not text or text in existing:
                continue
            existing.add(text)
            self._ext_prompts.append(
                {
                    "text": text,
                    "priority": priority,
                    "module": module,
                    "index": index,
                }
            )

    async def _collect_extensions(self, module: str) -> None:
        data = await self._call_optional(module, EXTENSIONS_SERVICE)
        if not isinstance(data, dict):
            return
        prompts = data.get("prompts")
        if isinstance(prompts, list):
            for index, item in enumerate(prompts):
                if isinstance(item, str):
                    text, priority = item.strip(), 0
                elif isinstance(item, dict):
                    text = str(item.get("text") or "").strip()
                    priority = item.get("priority", 0)
                else:
                    continue
                if text:
                    self._ext_prompts.append(
                        {
                            "text": text,
                            "priority": priority,
                            "module": module,
                            "index": index,
                        }
                    )
        skills = data.get("skills")
        if isinstance(skills, list):
            for index, item in enumerate(skills):
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or "").strip()
                body = str(item.get("body") or "").strip()
                if not name or not body:
                    continue
                self._ext_skills.append(
                    {
                        "name": name,
                        "description": str(item.get("description") or "").strip(),
                        "body": body,
                        "enabled": bool(item.get("enabled", True)),
                        "module": module,
                        "index": index,
                    }
                )
        knowledge = data.get("knowledge")
        if isinstance(knowledge, list):
            for index, item in enumerate(knowledge):
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or "").strip()
                content = str(item.get("content") or "").strip()
                if not title or not content:
                    continue
                self._ext_knowledge.append(
                    {
                        "title": title,
                        "content": content,
                        "source": str(item.get("source") or module).strip(),
                        "triggers": item.get("triggers") or [],
                        "priority": item.get("priority", 0),
                        "cooldown_min": item.get("cooldown_min"),
                        "module": module,
                        "index": index,
                    }
                )
        panel = data.get("panel")
        if isinstance(panel, dict):
            cards = [c for c in (panel.get("cards") or []) if isinstance(c, dict) and str(c.get("title") or "").strip()]
            actions = [
                a for a in (panel.get("actions") or []) if isinstance(a, dict) and str(a.get("label") or "").strip()
            ]
            if cards or actions:
                self._ext_panel.append({"module": module, "cards": cards, "actions": actions})
        memory = data.get("memory")
        if isinstance(memory, list):
            for item in memory:
                if not isinstance(item, dict):
                    continue
                content = str(item.get("content") or "").strip()
                if not content:
                    continue
                self._ext_memories.append(
                    {
                        "content": content,
                        "category": str(item.get("category") or "general"),
                        "importance": max(1, min(5, int(item.get("importance") or 3))),
                        "ts": float(item.get("ts") or 0),
                        "module": module,
                    }
                )

    def external_prompts(self) -> list[str]:
        """模块贡献的使用建议（按 priority 降序；注入系统提示，由 AI 自行判断）。"""
        excluded = set(self.main_eco_prompt_exclude())
        ordered = sorted(
            (p for p in self._ext_prompts if p["module"] not in excluded),
            key=lambda item: (-float(item.get("priority", 0) or 0), item["module"], item["index"]),
        )
        return [item["text"] for item in ordered]

    def external_prompt_modules(self) -> list[dict]:
        """引导面数据：有注入建议的模块清单（模块名/条数/首条摘要）。"""
        by_module: dict[str, list] = {}
        for item in self._ext_prompts:
            by_module.setdefault(item["module"], []).append(item)
        return [
            {
                "module": module,
                "count": len(items),
                "preview": str(items[0].get("text") or "")[:80],
            }
            for module, items in sorted(by_module.items())
        ]

    def main_eco_prompt_exclude(self) -> list:
        try:
            value = getattr(self.main.cfg, "eco_prompt_exclude", None)
            return value if isinstance(value, list) else []
        except Exception:
            return []

    def external_skills(self) -> list[dict]:
        """模块贡献的技能（只读，source=module:<模块名>）。"""
        return [dict(item, source=f"module:{item['module']}") for item in self._ext_skills]

    def external_panel(self) -> list[dict]:
        """模块贡献的面板卡与快捷动作（只读；概览页生态卡区 + 快捷面板动作组）。"""
        return [dict(item) for item in self._ext_panel]

    def external_memories(self) -> list[dict]:
        """模块贡献的记忆条目（只读，source=ext:<模块>；不落库不衰减）。"""
        return [dict(item, source=f"ext:{item['module']}") for item in self._ext_memories]

    def external_knowledge(self) -> list[dict]:
        """模块贡献的知识库条目（只读，owner=全局；id 形如 ext:<模块>:<序号>）。"""
        result = []
        for item in self._ext_knowledge:
            result.append(
                {
                    "id": f"ext:{item['module']}:{item['index']}",
                    "title": item["title"],
                    "content": item["content"],
                    "source": item["source"],
                    "triggers": list(item.get("triggers") or []),
                    "priority": item.get("priority", 0),
                    "cooldown_min": item.get("cooldown_min"),
                    "owner": "",
                    "external": True,
                    "module": item["module"],
                }
            )
        return result

    async def _collect_settings(self, module: str) -> None:
        raw = await self._call_optional(module, SETTINGS_SERVICE)
        if raw is None:
            return
        title = raw.get("title") if isinstance(raw, dict) else raw
        title = str(title).strip() if title is not None else ""
        self.main.plugin_settings_catalog[module] = title or module

    async def _remove_personas(self, ids: list[str]) -> None:
        for pid in ids:
            try:
                await self.main.personas.delete(pid)
            except Exception:
                pass

    async def _collect_triggers(self, module: str, out: dict[str, list[dict]]) -> None:
        data = await self._call_optional(module, TRIGGERS_SERVICE)
        if not isinstance(data, list):
            return
        defs = [item for item in data if isinstance(item, dict)]
        if defs:
            out[module] = defs

    async def _collect_flows(
        self, module: str, flows: dict[str, list[dict]], roles: dict[str, list[dict]]
    ) -> None:
        """采集模块以 qvq_roles / qvq_flows 声明的角色与流程定义（只读合并，刷新即替换）"""
        role_data = await self._call_optional(module, ROLES_SERVICE)
        if isinstance(role_data, list):
            role_defs = [item for item in role_data if isinstance(item, dict)]
            if role_defs:
                roles[module] = role_defs
        flow_data = await self._call_optional(module, FLOWS_SERVICE)
        if isinstance(flow_data, list):
            flow_defs = [item for item in flow_data if isinstance(item, dict)]
            if flow_defs:
                flows[module] = flow_defs

    async def _collect_personas(self, module: str) -> None:
        await self._remove_personas(self._prev_ext_personas.pop(module, []))
        data = await self._call_optional(module, PERSONAS_SERVICE)
        if not isinstance(data, list):
            self._ext_personas[module] = []
            return
        ids: list[str] = []
        for index, item in enumerate(data):
            if not isinstance(item, dict):
                continue
            base_id = str(item.get("id") or f"p{index}")
            pid = f"ext.{module}.{base_id}"
            payload = {
                "id": pid,
                "name": str(item.get("name") or base_id),
                "system": str(item.get("system") or ""),
                "opening": item.get("opening"),
                "tools": item.get("tools"),
            }
            for key in ("owner_title", "nickname", "avatar"):
                if item.get(key):
                    payload[key] = item.get(key)
            for key in ("style", "examples", "banned_words", "catchphrases"):
                if item.get(key) is not None:
                    payload[key] = item.get(key)
            try:
                await self.main.personas.save(payload)
            except Exception:
                continue
            ids.append(pid)
        self._ext_personas[module] = ids

    def _build_tool(self, module_name: str, service, used: set[str]) -> Tool | None:
        if not isinstance(service, dict):
            return None
        service_name = service.get("name")
        if not service_name or str(service_name).startswith("qvq_"):
            return None
        schema = (self._schemas.get(module_name) or {}).get(str(service_name))
        if not (isinstance(schema, dict) and schema.get("type") == "object"):
            try:
                schema = schema_from_signature(service.get("signature") or "()")
            except Exception:
                schema = {"type": "object", "properties": {}, "required": []}
        description = service.get("description") or f"{module_name}.{service_name}"
        base = f"{PREFIX}{sanitize_name(module_name)}_{sanitize_name(service_name)}"
        tool_name = base
        index = 2
        while tool_name in used or self.registry.get(tool_name) is not None:
            tool_name = f"{base}_{index}"
            index += 1

        async def handler(ctx, **kwargs):
            timeout = float(getattr(self.main.cfg, "eco_call_timeout", 90) or 0)
            try:
                result = await asyncio.wait_for(
                    self.sdk.module.call(module_name, service_name, **kwargs),
                    timeout=timeout if timeout > 0 else None,
                )
            except asyncio.TimeoutError:
                return utils.to_text(
                    {
                        "ok": False,
                        "error": f"service {module_name}.{service_name} timed out after {int(timeout)}s; report this honestly, do not claim the task is still progressing",
                    }
                )
            return utils.to_text(result)

        return Tool(
            name=tool_name,
            description=f"[{module_name}] {description}",
            parameters=schema,
            handler=handler,
            origin="eco",
            access=self.service_access(module_name, service_name, service),
            meta={"module": module_name, "service": service_name},
            dedupe_success=self._is_side_effect_service(service_name),
        )

    @staticmethod
    def _is_side_effect_service(service_name: str) -> bool:
        return bool(
            re.match(
                r"^(send|post|publish|create|delete|del|remove|recall|like|follow|favorite|reply|forward|kick|ban|mute)_",
                str(sanitize_name(service_name) or "").lower(),
            )
        )

    def service_access(self, module: str, service: str, service_meta: dict | None = None) -> str:
        """服务访问级别：运营方覆盖 > 模块自声明 > 条目自带 > 默认档（eco_default_access，默认 safe）。"""
        cfg = self.main.cfg
        if _match_service_rules(module, service, getattr(cfg, "eco_admin", []) or []):
            return "admin"
        if _match_service_rules(module, service, getattr(cfg, "eco_safe", []) or []):
            return "safe"
        declared = (self._access.get(module) or {}).get(service)
        if declared:
            return declared
        if isinstance(service_meta, dict):
            inline = str(service_meta.get("access") or "").strip().lower()
            if inline in ("safe", "admin"):
                return inline
        return str(getattr(cfg, "eco_default_access", "safe") or "safe").strip().lower()

    def is_safe_service(self, module: str, service: str) -> bool:
        """兼容旧调用名：判定服务是否对所有人开放。"""
        return self.service_access(module, service) == "safe"

    def safe_tool_hint(self, limit: int = 12) -> str:
        """给系统提示的生态能力清单：仅列出非管理员也能用的 eco 工具（一行一个）。"""
        lines: list[str] = []
        for tool in self.registry.list(origin="eco"):
            if getattr(tool, "access", "admin") != "safe":
                continue
            desc = str(getattr(tool, "description", "") or "").split("\n")[0]
            lines.append(f"- {tool.name}: {desc}")
            if len(lines) >= limit:
                break
        return "\n".join(lines)

    def extensions_status(self) -> list[dict]:
        names = set(self._ext_personas) | set(self._schemas)
        names |= {s["module"] for s in self._ext_skills}
        names |= {k["module"] for k in self._ext_knowledge}
        names |= {p["module"] for p in self._ext_prompts}
        result = []
        for module in sorted(names):
            skills = [s for s in self._ext_skills if s["module"] == module]
            knowledge = [k for k in self._ext_knowledge if k["module"] == module]
            prompts = [p for p in self._ext_prompts if p["module"] == module]
            result.append(
                {
                    "module": module,
                    "personas": len(self._ext_personas.get(module, [])),
                    "schemas": len(self._schemas.get(module, {})),
                    "skills": len(skills),
                    "knowledge": len(knowledge),
                    "prompts": len(prompts),
                    "details": {
                        "personas": list(self._ext_personas.get(module, [])),
                        "schemas": sorted(self._schemas.get(module, {}).keys()),
                        "skills": [
                            {"name": s.get("name"), "description": str(s.get("description") or "")} for s in skills
                        ],
                        "knowledge": [
                            {"title": k.get("title"), "triggers": k.get("triggers") or []} for k in knowledge
                        ],
                        "prompts": [
                            {"text": str(p.get("text") or "")[:120], "priority": p.get("priority", 0)} for p in prompts
                        ],
                    },
                }
            )
        return result
