"""提供商目录：模型提供商、全局链、预设、成本与能力。"""

from __future__ import annotations

import re
import time
from typing import Any

from ..shared import texts, utils
from ..shared.constants import PROVIDER_KEYS_MAX
from .presets import PROVIDER_PRESETS, get_preset
from .base import EngineError

POOL_KEY = "QvQChat:providers"
CHAIN_KEY = "QvQChat:model_chain"
LEGACY_KEY = "QvQChat:models"
MODELS_DEV_URL = "https://models.dev/api.json"
MODELS_DEV_CACHE_KEY = "QvQChat:modelsdev"
MODELS_DEV_TTL = 86400
MODELS_ENRICH_KEY = "QvQChat:models_enriched_at"
MODELS_ENRICH_TTL = 6 * 3600


class ProviderCatalog:
    """目录半区：存储读写的提供商/模型元数据，无分派状态（熔断/并发在 dispatch.py）。"""

    def __init__(self, pool):
        self.pool = pool
        self._providers_cache: list | None = None
        self._chain_cache: list | None = None

    @property
    def sdk(self):
        return self.pool.sdk

    @property
    def config(self):
        return self.pool.config

    async def amigrate_and_refresh(self) -> None:
        """启动预热：批量读 providers/chain 进缓存。"""
        providers = await self.sdk.storage.aget(POOL_KEY, [])
        self._providers_cache = providers if isinstance(providers, list) else []
        chain = await self.sdk.storage.aget(CHAIN_KEY, [])
        self._chain_cache = chain if isinstance(chain, list) else []

    def list_providers(self) -> list[dict]:
        providers = self._providers_cache
        if providers is None:
            providers = self.sdk.storage.get(POOL_KEY, [])
        return providers if isinstance(providers, list) else []

    def get_provider(self, provider_id: str) -> dict | None:
        for provider in self.list_providers():
            if provider.get("id") == provider_id:
                return provider
        return None

    @staticmethod
    def _merge_models(existing: list, incoming: list) -> list:
        by_id = {str(m.get("id")): m for m in existing if isinstance(m, dict) and m.get("id")}
        merged = []
        for model in incoming:
            if not isinstance(model, dict):
                merged.append(model)
                continue
            base = by_id.get(str(model.get("id") or ""))
            merged.append({**base, **model} if base else model)
        return merged

    @staticmethod
    def _credentials(provider: dict) -> list[dict]:
        if "api_keys" in provider:
            return [dict(key) for key in provider["api_keys"]]
        return [{"id": "primary", "label": "primary", "api_key": str(provider.get("api_key") or ""), "enabled": True}]

    def _merge_keys(self, existing: dict, incoming: Any) -> list[dict]:
        if not isinstance(incoming, list) or len(incoming) > PROVIDER_KEYS_MAX:
            raise EngineError(f"api_keys must be a list of at most {PROVIDER_KEYS_MAX} credentials")
        previous = {key["id"]: key for key in self._credentials(existing)}
        merged = []
        ids: set[str] = set()
        secrets: set[str] = set()
        for item in incoming:
            if not isinstance(item, dict):
                raise EngineError("each api_keys item must be an object")
            key_id = str(item.get("id") or utils.new_id()).strip()
            prior = previous.get(key_id) or {}
            secret = str(item.get("api_key") or prior.get("api_key") or "").strip()
            if not secret or key_id in ids or secret in secrets:
                raise EngineError("credentials require a secret and unique ids and values")
            enabled = item.get("enabled", prior.get("enabled", True))
            if not isinstance(enabled, bool):
                raise EngineError("credential enabled must be boolean")
            ids.add(key_id)
            secrets.add(secret)
            merged.append({"id": key_id, "label": str(item.get("label") or prior.get("label") or key_id), "api_key": secret, "enabled": enabled})
        return merged

    async def save_provider(self, data: dict) -> dict:
        providers = list(self.list_providers())
        provider_id = str(data.get("id") or utils.new_id())
        existing = self.get_provider(provider_id) or {}
        models = data.get("models") if isinstance(data.get("models"), list) else []
        entry = {
            **existing,
            "id": provider_id,
            "name": str(data.get("name") or existing.get("name") or provider_id),
            "base_url": str(data.get("base_url") or existing.get("base_url") or "").rstrip("/"),
            "api_key": str(data.get("api_key") or existing.get("api_key") or ""),
            "models": self._merge_models(existing.get("models") or [], models) if "models" in data else existing.get("models") or [],
            "enabled": bool(data.get("enabled", existing.get("enabled", True))),
            "reasoning_effort": str(data.get("reasoning_effort", existing.get("reasoning_effort", "")) or ""),
        }
        if "api_keys" in data:
            entry["api_keys"] = self._merge_keys(existing, data["api_keys"])
        elif "api_keys" in existing and data.get("api_key"):
            keys = self._credentials(existing)
            if not keys:
                keys = [{"id": "primary", "label": "primary", "enabled": True}]
            keys[0]["api_key"] = entry["api_key"]
            entry["api_keys"] = self._merge_keys(existing, keys)
        if "api_keys" in entry:
            entry["api_key"] = next((key["api_key"] for key in entry["api_keys"] if key["enabled"]), "")
        if not entry["base_url"]:
            raise EngineError(texts.t("provider_base_url_required"))
        for index, provider in enumerate(providers):
            if provider.get("id") == provider_id:
                providers[index] = entry
                break
        else:
            providers.append(entry)
        await self.sdk.storage.aset(POOL_KEY, providers)
        self._providers_cache = providers
        return entry

    async def delete_provider(self, provider_id: str) -> bool:
        providers = self.list_providers()
        remaining = [p for p in providers if p.get("id") != provider_id]
        if len(remaining) == len(providers):
            return False
        self._providers_cache = remaining
        await self.sdk.storage.aset(POOL_KEY, remaining)
        return True

    @staticmethod
    def _chain_key(item: Any) -> tuple[str, str] | None:
        if isinstance(item, dict):
            pid = str(item.get("provider") or "")
            mid = str(item.get("model") or "")
            return (pid, mid) if pid and mid else None
        if isinstance(item, str) and ":" in item:
            pid, mid = item.split(":", 1)
            return (pid, mid) if pid and mid else None
        return None

    def _known_model_keys(self, providers: list[dict] | None = None) -> list[tuple[str, str]]:
        keys: list[tuple[str, str]] = []
        for provider in providers if providers is not None else self.list_providers():
            pid = str(provider.get("id") or "")
            for model in provider.get("models") or []:
                if isinstance(model, dict):
                    mid = str(model.get("id") or "")
                    if pid and mid:
                        keys.append((pid, mid))
        return keys

    def model_chain(self, providers: list[dict] | None = None) -> list[dict]:
        """全局模型链：先按已保存顺序，未收录的模型按 provider 默认顺序补在末尾。"""
        known = self._known_model_keys(providers)
        known_set = set(known)
        chain: list[dict] = []
        seen: set[tuple[str, str]] = set()
        raw = self._chain_cache
        if raw is None:
            raw = self.sdk.storage.get(CHAIN_KEY, [])
        for item in raw if isinstance(raw, list) else []:
            key = self._chain_key(item)
            if key and key in known_set and key not in seen:
                seen.add(key)
                chain.append({"provider": key[0], "model": key[1]})
        for key in known:
            if key not in seen:
                seen.add(key)
                chain.append({"provider": key[0], "model": key[1]})
        return chain

    async def save_chain(self, entries: list) -> list[dict]:
        """保存编排页拖拽后的全局链序；池中不存在的项直接忽略，缺失项读时自动补齐。"""
        known_set = set(self._known_model_keys())
        ordered: list[dict] = []
        seen: set[tuple[str, str]] = set()
        for item in entries if isinstance(entries, list) else []:
            key = self._chain_key(item)
            if key and key in known_set and key not in seen:
                seen.add(key)
                ordered.append({"provider": key[0], "model": key[1]})
        self._chain_cache = ordered
        await self.sdk.storage.aset(CHAIN_KEY, ordered)
        return self.model_chain()

    def presets(self) -> list[dict]:
        return [dict(p) for p in PROVIDER_PRESETS]

    def get_preset(self, preset_id: str) -> dict | None:
        return get_preset(preset_id)

    async def _models_dev_catalog(self) -> dict:
        cached = await self.sdk.storage.aget(MODELS_DEV_CACHE_KEY, None)
        if isinstance(cached, dict) and time.time() - cached.get("ts", 0) < MODELS_DEV_TTL:
            data = cached.get("data")
            if isinstance(data, dict):
                return data
        try:
            resp = await self.sdk.client.get(MODELS_DEV_URL, timeout=30)
            if resp.status == 200:
                data = await resp.json()
                if isinstance(data, dict):
                    await self.sdk.storage.aset(MODELS_DEV_CACHE_KEY, {"ts": time.time(), "data": data})
                    return data
        except Exception:
            pass
        return {}

    @staticmethod
    def _models_dev_hints(provider_id: str, base_url: str) -> set[str]:
        raw = f"{provider_id} {base_url}".lower()
        hints = {
            token
            for token in re.split(r"[^a-z0-9]+", raw)
            if len(token) >= 3 and token not in {"api", "com", "www", "net", "org", "cloud", "https", "http"}
        }
        if any(token in raw for token in ("bigmodel", "zhipu", "z.ai")):
            hints.update({"zhipuai", "zai"})
        if "siliconflow" in raw:
            hints.add("siliconflow")
        if "akile" in raw:
            hints.add("zai")
        return hints

    @classmethod
    def _models_dev_lookup(
        cls, catalog: dict, base_url: str, model_id: str, provider_id: str = "", provider_name: str = ""
    ) -> dict:
        target = str(model_id or "")
        if not target:
            return {}
        target_low = target.lower()
        leaf = target_low.rsplit("/", 1)[-1]
        matches: list[tuple[str, dict]] = []
        for key, provider in catalog.items():
            if not isinstance(provider, dict):
                continue
            models = provider.get("models")
            if not isinstance(models, dict):
                continue
            for cid, entry in models.items():
                low = str(cid).lower()
                if isinstance(entry, dict) and (low == target_low or low == leaf):
                    matches.append((str(key), entry))
                    break
        if not matches:
            return {}
        hints = cls._models_dev_hints(f"{provider_id} {provider_name}", base_url)
        meta = max(matches, key=lambda item: sum(1 for hint in hints if hint in item[0].lower()))[1]
        limit = meta.get("limit") if isinstance(meta.get("limit"), dict) else {}
        info = {
            "context_length": limit.get("context"),
            "max_output_tokens": limit.get("output"),
            "reasoning": bool(meta.get("reasoning")) if meta.get("reasoning") is not None else None,
            "vision": None,
            "files": None,
            "video": None,
            "tool_call": None,
        }
        if meta.get("attachment") is not None:
            info["files"] = bool(meta.get("attachment"))
        cost = meta.get("cost")
        if isinstance(cost, dict):
            try:
                info["cost"] = {
                    "input": float(cost.get("input") or 0),
                    "output": float(cost.get("output") or 0),
                }
            except (TypeError, ValueError):
                pass
        modalities = meta.get("modalities")
        if isinstance(modalities, dict):
            inputs = modalities.get("input")
            if isinstance(inputs, list):
                info["vision"] = "image" in inputs
                info["video"] = "video" in inputs
                if "pdf" in inputs:
                    info["files"] = True
        elif meta.get("vision") is not None:
            info["vision"] = bool(meta.get("vision"))
        if meta.get("tool_call") is not None:
            info["tool_call"] = bool(meta.get("tool_call"))
        return {key: value for key, value in info.items() if value is not None}

    async def fetch_remote_models(self, provider: dict) -> list[dict]:
        base_url = str(provider.get("base_url") or "").rstrip("/")
        if not base_url:
            raise EngineError(texts.t("provider_base_url_required"))
        api_key = str(provider.get("api_key") or "")
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        try:
            resp = await self.sdk.client.get(f"{base_url}/models", headers=headers, timeout=30)
        except Exception as e:
            raise EngineError(texts.t("fetch_models_failed", error=str(e))) from e
        if resp.status != 200:
            raise EngineError(texts.t("fetch_models_failed", error=f"HTTP {resp.status}"))
        data = await resp.json()
        items = data.get("data") if isinstance(data, dict) else data
        if not isinstance(items, list):
            return []
        catalog = await self._models_dev_catalog()
        provider_id = str(provider.get("id") or "")
        provider_name = str(provider.get("name") or "")
        result: list[dict] = []
        for item in items:
            model_id = item.get("id") if isinstance(item, dict) else str(item or "")
            if not model_id:
                continue
            entry = {
                "id": model_id,
                "context_length": item.get("context_length") if isinstance(item, dict) else None,
                "max_output_tokens": None,
                "vision": None,
                "files": None,
                "video": None,
                "reasoning": None,
                "tool_call": None,
            }
            if isinstance(item, dict):
                modalities = item.get("modalities")
                if isinstance(modalities, dict):
                    inputs = modalities.get("input") or []
                    entry["vision"] = "image" in inputs
                    entry["files"] = "pdf" in inputs
                    entry["video"] = "video" in inputs
            extra = self._models_dev_lookup(catalog, base_url, model_id, provider_id, provider_name)
            for key, value in extra.items():
                if entry.get(key) is None and value is not None:
                    entry[key] = value
            result.append(entry)
        return result

    async def detect_model(self, provider: dict, model_id: str) -> dict:
        """只查 models.dev（不请求 provider 的 /models），供模型编辑器的智能配置使用。"""
        catalog = await self._models_dev_catalog()
        if not isinstance(catalog, dict) or not catalog:
            return {}
        return self._models_dev_lookup(
            catalog,
            str(provider.get("base_url") or ""),
            str(model_id or ""),
            str(provider.get("id") or ""),
            str(provider.get("name") or ""),
        )

    async def enrich_models(self, provider: dict, models: list, catalog: dict | None = None) -> tuple[list, int]:
        """回填缺失的 context/max_output/能力/价格；已有值不覆盖（手动配置优先）。"""
        if catalog is None:
            catalog = await self._models_dev_catalog()
        if not isinstance(catalog, dict) or not catalog:
            return models, 0
        keys = ("context_length", "max_output_tokens", "tool_call", "reasoning", "vision", "files", "video", "cost")
        updated = 0
        enriched: list = []
        for model in models:
            if not isinstance(model, dict) or not model.get("id"):
                enriched.append(model)
                continue
            row = dict(model)
            if row.get("manual") is True:
                enriched.append(row)
                continue
            meta = self._models_dev_lookup(
                catalog,
                str(provider.get("base_url") or ""),
                str(row.get("id") or ""),
                str(provider.get("id") or ""),
                str(provider.get("name") or ""),
            )
            for key in keys:
                if row.get(key) is None and meta.get(key) is not None:
                    row[key] = meta[key]
                    updated += 1
            enriched.append(row)
        return enriched, updated

    def needs_enrichment(self, providers: list[dict] | None = None) -> bool:
        checks = ("context_length", "tool_call", "cost")
        for provider in providers if providers is not None else self.list_providers():
            if provider.get("enabled") is False:
                continue
            for model in provider.get("models") or []:
                if isinstance(model, dict) and model.get("enabled", True) and model.get("manual") is not True:
                    if any(model.get(key) is None for key in checks):
                        return True
        return False

    async def enrich_all_providers(self, force: bool = False) -> int:
        """用 models.dev 批量回填；非 force 时按 TTL 限流，避免每次打开面板都请求。"""
        providers = self.list_providers()
        if not force and not self.needs_enrichment(providers):
            return 0
        now = time.time()
        try:
            last = float(await self.sdk.storage.aget(MODELS_ENRICH_KEY, 0) or 0)
        except (TypeError, ValueError):
            last = 0.0
        if not force and now - last < MODELS_ENRICH_TTL:
            return 0
        catalog = await self._models_dev_catalog()
        await self.sdk.storage.aset(MODELS_ENRICH_KEY, now)
        if not isinstance(catalog, dict) or not catalog:
            return 0
        total = 0
        for provider in providers:
            models, updated = await self.enrich_models(provider, provider.get("models") or [], catalog)
            if updated:
                provider["models"] = models
                total += updated
        if total:
            self._providers_cache = providers
            await self.sdk.storage.aset(POOL_KEY, providers)
        return total

    CAPABILITY_KEYS = ("vision", "files", "video", "tool_call", "reasoning")

    def model_costs(self) -> dict:
        costs: dict[str, dict] = {}
        for provider in self.list_providers():
            pid = str(provider.get("id") or "")
            for model in provider.get("models") or []:
                if not isinstance(model, dict):
                    continue
                price = model.get("cost")
                if not isinstance(price, dict):
                    continue
                try:
                    input_price = float(price.get("input") or 0)
                    output_price = float(price.get("output") or 0)
                except (TypeError, ValueError):
                    continue
                if input_price > 0 or output_price > 0:
                    costs[f"{pid}:{model.get('id', '')}"] = {"input": input_price, "output": output_price}
        return costs

    def model_capabilities(self, model: dict) -> dict:

        caps = {}
        for key in self.CAPABILITY_KEYS:
            value = model.get(key)
            if value is None and isinstance(model.get("capabilities"), dict):
                value = model["capabilities"].get(key)
            caps[key] = bool(value) if value is not None else None
        return caps

    def _meets_needs(self, model: dict, needs: list | None) -> bool:
        if not needs:
            return True
        caps = self.model_capabilities(model)
        return all(caps.get(n) is True for n in needs)

    def _unknown_needs(self, model: dict, needs: list | None) -> bool:
        if not needs:
            return False
        caps = self.model_capabilities(model)
        return all(caps.get(n) is None for n in needs)

    def primary_capabilities(self) -> dict:

        try:
            primary = self.resolve_model(None)
        except Exception:
            return {k: None for k in self.CAPABILITY_KEYS}
        return self.model_capabilities(primary)

    def list_models(self) -> list[dict]:
        providers = self.list_providers()
        pool: dict[tuple[str, str], tuple[dict, dict]] = {}
        for provider in providers:
            pid = str(provider["id"])
            for model in provider.get("models") or []:
                if isinstance(model, dict):
                    pool[(pid, str(model.get("id", "")))] = (provider, model)
        models: list[dict] = []
        for entry in self.model_chain(providers):
            found = pool.get((entry["provider"], entry["model"]))
            if not found:
                continue
            provider, model = found
            if provider.get("enabled") is False:
                continue
            if not model.get("enabled", True):
                continue
            try:
                max_concurrency = int(model.get("max_concurrency") or 0)
            except (TypeError, ValueError):
                max_concurrency = 0
            models.append(
                {
                    "id": f"{provider['id']}:{model.get('id', '')}",
                    "provider": provider["id"],
                    "provider_name": provider.get("name", ""),
                    "base_url": provider.get("base_url", ""),
                    "api_key": provider.get("api_key", ""),
                    "model": model.get("id", ""),
                    "temperature": model.get("temperature"),
                    "max_tokens": model.get("max_tokens"),
                    "capabilities": self.model_capabilities(model),
                    "context_length": model.get("context_length"),
                    "max_output_tokens": model.get("max_output_tokens"),
                    "reasoning_effort": str(model.get("reasoning_effort") or ""),
                    "provider_reasoning_effort": str(provider.get("reasoning_effort") or ""),
                    "cost": model.get("cost") if isinstance(model.get("cost"), dict) else None,
                    "notes": str(model.get("notes") or ""),
                    "prefill_ok": model.get("prefill_ok"),
                    "max_concurrency": max_concurrency,
                }
            )
        return models

    def resolve_model(self, model_id: str | None = None, needs: list | None = None) -> dict:
        models = self.list_models()
        if model_id:
            for model in models:
                if model["id"] == model_id:
                    return model
            for model in models:
                if model.get("model") == model_id:
                    return model
        if needs:
            capable = [m for m in models if self._meets_needs(m, needs)]
            if capable:
                models = capable
            else:
                self.sdk.logger.warning(f"no model meets needs {needs}, falling back to full pool")
        default = getattr(self.config, "default_model", "") or ""
        if default:
            for model in models:
                if model["id"] == default or model.get("model") == default:
                    return model
        if models:
            return models[0]
        raise EngineError(texts.t("provider_no_models"))

    def has_model(self, needs: list | None = None) -> bool:
        """无副作用查询：池中是否存在满足全部 needs 的启用模型（能力未知 None 视为不满足）。"""
        models = self.list_models()
        if not needs:
            return bool(models)
        return any(self._meets_needs(m, needs) for m in models)

    def capability_status(self, need: str) -> str:
        """全池对单一能力的明确判定：yes=至少一个启用模型明确具备；"""
        saw_false = False
        for model in self.list_models():
            value = self.model_capabilities(model).get(need)
            if value is True:
                return "yes"
            if value is False:
                saw_false = True
        return "no" if saw_false else "unknown"
