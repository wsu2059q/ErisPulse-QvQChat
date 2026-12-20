"""配置 API：配置字段与运行时设置。"""

from __future__ import annotations

import contextlib
from dataclasses import fields as dc_fields

from ...extensions.host import POLICY_CONFIG_KEYS
from ...runtime.config import QvQConfig
from ..host import DashboardHost


class ConfigFieldsApiMixin(DashboardHost):
    def _config_snapshot(self) -> dict:
        return {f.name: getattr(self.main.cfg, f.name, None) for f in dc_fields(QvQConfig)}

    async def config_get(self, request):
        from ErisPulse.Core import i18n

        model_choices = [str(m.get("id") or "") for m in self.main.pool.list_models()]
        model_choices = [m for m in model_choices if m]
        model_keys = {
            "default_model",
            "aux_model",
            "handover_model",
            "compact_model",
            "tool_select_model",
        }
        tool_names = [t.name for t in self.main.registry.list()]
        chat_keys = list(dict.fromkeys(await self.main.sessions.repository.a_session_keys()))[:200]
        chat_keys = [k for k in chat_keys if k]
        platforms = sorted({k.split(":", 1)[0] for k in chat_keys if ":" in k})
        skill_names = [str(item.get("name") or "") for item in await self.main.skills.list_skills()]
        skill_names = [k for k in skill_names if k]
        service_names: list[str] = []
        try:
            catalog = self.sdk.module.services() or {}
            for module_name, services in catalog.items():
                if not isinstance(services, list):
                    continue
                for service in services:
                    if isinstance(service, dict) and str(service.get("name") or "").strip():
                        service_names.append(f"{module_name}:{service['name']}")
        except Exception:
            service_names = []
        master_choices = []
        try:
            from ...runtime.authorization import framework_masters

            g_masters, p_masters = framework_masters()
            pool_set = {str(x) for x in g_masters}
            for per in (p_masters or {}).values():
                pool_set |= {str(x) for x in per}
            master_choices = sorted(pool_set)
        except Exception:
            master_choices = []
        list_choices = {
            "admin_tools": tool_names,
            "safe_tools": tool_names,
            "disabled_tools": tool_names,
            "chat_whitelist": chat_keys,
            "context_sources": chat_keys,
            "participation_groups": chat_keys,
            "participation_groups_exclude": chat_keys,
            "skills_disabled": skill_names,
            "forward_platforms": platforms,
            "no_forward_platforms": platforms,
            "eco_safe": service_names,
            "eco_admin": service_names,
        }
        item_choices = {
            "tools": tool_names,
            "skills": skill_names,
        }
        fields = []
        for f in dc_fields(QvQConfig):
            meta = f.metadata or {}
            desc = meta.get("description") or {}
            if isinstance(desc, dict):
                text = str(desc.get("default") or "")
                key = desc.get("i18n")
                if key:
                    with contextlib.suppress(Exception):
                        text = i18n.t(key, default=text)
            else:
                text = str(desc)
            ui = meta.get("ui") or {}
            value = getattr(self.main.cfg, f.name, None)
            secret = bool(ui.get("secret"))
            if secret and value not in (None, ""):
                value = "******"
            field = {
                "key": f.name,
                "value": value,
                "description": text,
                "group": str(ui.get("group") or "other"),
                "order": ui.get("order", 99),
                "widget": str(ui.get("widget") or "text"),
                "options": ui.get("options"),
                "type": QvQConfig.type_of(f.name),
                "min": ui.get("min"),
                "max": ui.get("max"),
                "step": ui.get("step"),
                "placeholder": ui.get("placeholder"),
                "secret": secret,
                "dangerous": bool(ui.get("dangerous")),
                "items": ui.get("items"),
            }
            if f.name in ("admins", "notify_admins"):
                field["choices"] = sorted(set(master_choices) | {str(x) for x in (value or []) if str(x).strip()})
            elif f.name in list_choices:
                field["choices"] = list_choices[f.name]
            elif str(ui.get("items") or "") in item_choices:
                field["choices"] = item_choices[str(ui["items"])]
            elif f.name in model_keys:
                field["choices"] = model_choices
            elif f.name == "task_models":
                field["widget"] = "model_map"
                field["items"] = [
                    "chat",
                    "chat_group",
                    "chat_private",
                    "compact",
                    "title",
                    "vision",
                    "toolselect",
                    "announce",
                ]
                field["choices"] = model_choices
            fields.append(field)
        return {"fields": fields, "groups": QvQConfig.groups()}

    async def config_set(self, request):
        body = await request.json()
        if not isinstance(body, dict):
            return ({"error": "body must be an object"}, 400)
        applied = []
        errors: dict[str, str] = {}
        values = {}
        for key, value in body.items():
            ok, coerced, err = QvQConfig.coerce(str(key), value)
            if ok:
                self.sdk.config.setConfig(f"QvQChat.{key}", coerced)
                applied.append(str(key))
                values[str(key)] = coerced
            else:
                errors[str(key)] = err
        if errors:
            return ({"ok": False, "applied": applied, "errors": errors}, 400)
        host = getattr(self.main, "extensions", None)
        policy_values = {key: value for key, value in values.items() if key in POLICY_CONFIG_KEYS}
        if host is not None and policy_values:
            await host.apply_policy(policy_values)
        if applied:
            await self.main.audit("config_set", {"keys": applied})
        return {"ok": True, "applied": applied}

    def _plugin_catalog(self) -> dict:
        catalog = getattr(self.main, "plugin_settings_catalog", None)
        return catalog if isinstance(catalog, dict) else {}

    def _plugin_config_class(self, module: str):
        module_class = (getattr(self.sdk.module, "_module_classes", None) or {}).get(module)
        if module_class is None:
            return None
        return getattr(module_class, "ConfigClass", None)

    async def plugin_settings_get(self, request):
        from ErisPulse.runtime.config_schema import resolve_config_schema

        modules = []
        for name, title in sorted(self._plugin_catalog().items()):
            config_class = self._plugin_config_class(name)
            if config_class is None:
                continue
            try:
                schema = resolve_config_schema(config_class)
            except Exception as e:
                self.main.logger.debug(f"plugin config schema resolve failed ({name}): {e}")
                continue
            try:
                values = self.sdk.config.getConfig(name)
            except Exception:
                values = None
            modules.append(
                {
                    "module": name,
                    "title": title or name,
                    "config_key": name,
                    "schema": schema,
                    "values": dict(values) if isinstance(values, dict) else {},
                }
            )
        return {"modules": modules}

    async def plugin_settings_save(self, request):
        from ErisPulse.runtime.config_schema import dict_to_dataclass, validate_config

        body = await request.json()
        if not isinstance(body, dict):
            return ({"error": "body must be an object"}, 400)
        module = str(body.get("module") or "")
        values = body.get("values")
        if module not in self._plugin_catalog():
            return ({"error": f"unknown module: {module}"}, 400)
        if not isinstance(values, dict):
            return ({"error": "values must be an object"}, 400)
        config_class = self._plugin_config_class(module)
        if config_class is None:
            return ({"error": f"module has no config schema: {module}"}, 400)
        try:
            current = self.sdk.config.getConfig(module)
        except Exception:
            current = None
        merged = {**(current if isinstance(current, dict) else {}), **values}
        try:
            config_instance = dict_to_dataclass(config_class, merged)
        except Exception as e:
            return ({"ok": False, "applied": [], "errors": {"": str(e)}}, 400)
        errors_list = validate_config(config_instance)
        if errors_list:
            errors: dict[str, str] = {}
            for msg in errors_list:
                target = ""
                for key in sorted((str(k) for k in values), key=len, reverse=True):
                    if msg.startswith(f"{key}:") or key in msg:
                        target = key
                        break
                errors[target] = f"{errors[target]}; {msg}" if target in errors else msg
            return ({"ok": False, "applied": [], "errors": errors}, 400)
        from dataclasses import asdict

        applied_values = asdict(config_instance)
        for key, value in applied_values.items():
            self.sdk.config.setConfig(f"{module}.{key}", value)
        try:
            await self.sdk.lifecycle.emit("qvq.plugin_config", {"module": module, "values": applied_values})
        except Exception as e:
            self.main.logger.debug(f"plugin_config emit failed: {e}")
        return {"ok": True, "applied": [str(k) for k in values]}
