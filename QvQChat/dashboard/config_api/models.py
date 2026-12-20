"""配置 API：模型提供商与模型测试。"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import re
import zipfile
from dataclasses import fields as dc_fields
from pathlib import Path

from ..host import DashboardHost
from ...shared import texts, utils
from ...runtime.config import QvQConfig
from ...shared.constants import (
    MODEL_PROBE_LEVELS,
    MODEL_PROBE_LEVEL_TIMEOUT_SECS,
    MODEL_PROBE_MAX_TOKENS,
    TRANSLATE_CACHE_MAX,
    TRANSLATE_ITEMS_MAX,
    TRANSLATE_TEXT_MAX_CHARS,
    TRANSLATE_TIMEOUT_SECS,
)
from ...engine.base import ChatRequest, TaskSpec
from ...extensions.host import POLICY_CONFIG_KEYS


class ModelsApiMixin(DashboardHost):
    async def models_get(self, request):
        try:
            await asyncio.wait_for(self.main.pool.enrich_all_providers(), timeout=8)
        except Exception:
            pass
        providers = []
        for p in self.main.pool.list_providers():
            item = self.main.pool.public_provider(p)
            item.setdefault("enabled", True)
            providers.append(item)
        by_id = {str(p.get("id") or ""): p for p in self.main.pool.list_providers()}
        chain = []
        for entry in self.main.pool.model_chain():
            provider = by_id.get(entry["provider"]) or {}
            model = next(
                (
                    m
                    for m in provider.get("models") or []
                    if isinstance(m, dict) and str(m.get("id") or "") == entry["model"]
                ),
                None,
            )
            if model is None:
                continue
            chain.append(
                {
                    "provider": entry["provider"],
                    "name": provider.get("name", ""),
                    "base_url": provider.get("base_url", ""),
                    "model": model,
                }
            )
        models = [{k: v for k, v in m.items() if k != "api_key"} for m in self.main.pool.list_models()]
        return {
            "providers": providers,
            "chain": chain,
            "models": models,
            "presets": self.main.pool.presets(),
            "default": getattr(self.main.cfg, "default_model", ""),
        }

    async def chain_save(self, request):
        body = await request.json()
        chain = (body or {}).get("chain")
        if not isinstance(chain, list):
            return ({"error": "chain list required"}, 400)
        return {"ok": True, "chain": await self.main.pool.save_chain(chain)}

    async def providers_save(self, request):
        body = dict(await request.json() or {})
        await self.main.audit(
            "providers_save", {"id": str(body.get("id") or ""), "models": len(body.get("models") or [])}
        )
        enriched = 0
        models = body.get("models")
        if isinstance(models, list):
            try:
                body["models"], enriched = await asyncio.wait_for(self.main.pool.enrich_models(body, models), timeout=8)
            except Exception:
                pass
        try:
            entry = await self.main.pool.save_provider(body)
            return {"ok": True, "provider": {**self.main.pool.public_provider(entry), "api_key": ""}, "enriched": enriched}
        except Exception as e:
            return ({"error": str(e)}, 400)

    async def provider_toggle(self, request):
        """临时禁用/启用整个模型池（enabled=false 下线，链路跳过；模型配置不动）。"""
        body = await request.json()
        provider_id = str((body or {}).get("id") or "")
        provider = self.main.pool.get_provider(provider_id)
        if provider is None:
            return ({"error": "provider not found"}, 404)
        enabled = bool((body or {}).get("enabled", True))
        await self.main.pool.save_provider({**provider, "enabled": enabled})
        await self.main.audit("provider_toggle", {"id": provider_id, "enabled": enabled})
        return {"ok": True, "id": provider_id, "enabled": enabled}

    async def models_detect(self, request):
        body = await request.json()
        model_id = str((body or {}).get("model") or "").strip()
        if not model_id:
            return ({"error": "model required"}, 400)
        provider = (body or {}).get("provider")
        if not isinstance(provider, dict):
            provider = {}
        try:
            meta = await asyncio.wait_for(self.main.pool.detect_model(provider, model_id), timeout=8)
        except Exception as e:
            return ({"error": str(e)}, 502)
        return {"ok": True, "model": model_id, "meta": meta}

    async def models_enrich(self, request):
        try:
            updated = await asyncio.wait_for(self.main.pool.enrich_all_providers(force=True), timeout=30)
        except Exception as e:
            return ({"error": str(e)}, 502)
        return {"ok": True, "updated": updated}

    async def providers_delete(self, request):
        body = await request.json()
        provider_id = str((body or {}).get("id") or "")
        snapshot = self.main.pool.get_provider(provider_id) or {}
        ok = await self.main.pool.delete_provider(provider_id)
        undo = await self._trash_put("provider", snapshot) if ok and snapshot else ""
        return {"ok": ok, "undo": undo}

    async def providers_remote_models(self, request):
        body = await request.json()
        data = dict(body or {})
        if not str(data.get("api_key") or "") and data.get("id"):
            provider_id = str(data.get("id"))
            for p in self.main.pool.list_providers():
                if p.get("id") == provider_id:
                    data["api_key"] = str(p.get("api_key") or "")
                    break
        try:
            models = await self.main.pool.fetch_remote_models(data)
            return {"ok": True, "models": models}
        except Exception as e:
            return ({"error": str(e)}, 502)

    async def models_test(self, request):
        body = await request.json()
        model_id = str((body or {}).get("id") or "")
        try:
            concurrency = max(1, min(int((body or {}).get("concurrency") or 1), 10))
        except (TypeError, ValueError):
            concurrency = 1
        if concurrency > 1:
            return await self._models_test_concurrent(model_id, concurrency)

        started = utils.now_ts()
        try:
            async def invoke():
                return await self.main.pool.chat(
                    ChatRequest(messages=[{"role": "user", "content": "ping"}], model=model_id or None)
                )

            execution = getattr(self.main, "execution", None)
            if execution is not None:
                response = await execution.run_auxiliary(
                    invoke,
                    origin="dashboard",
                    kind="model_probe",
                    text=f"模型测试: {model_id or '默认'}",
                )
            else:
                response = await invoke()
            actual = response.model or model_id
            return {
                "ok": True,
                "reply": response.content or "",
                "requested": model_id,
                "model": actual,
                "transferred": bool(model_id and actual != model_id),
                "ms": int((utils.now_ts() - started) * 1000),
            }
        except Exception as e:
            return {
                "ok": False,
                "requested": model_id,
                "transferred": False,
                "error": str(e),
                "ms": int((utils.now_ts() - started) * 1000),
            }

    async def _models_test_concurrent(self, model_id: str, concurrency: int) -> dict:
        started = utils.now_ts()

        async def _one() -> dict:
            at = utils.now_ts()
            try:
                async def invoke():
                    return await self.main.pool.chat(
                        ChatRequest(messages=[{"role": "user", "content": "ping"}], model=model_id or None)
                    )

                execution = getattr(self.main, "execution", None)
                if execution is not None:
                    response = await execution.run_auxiliary(
                        invoke,
                        origin="dashboard",
                        kind="model_probe",
                        text=f"模型并发测试: {model_id or '默认'}",
                    )
                else:
                    response = await invoke()
                actual = response.model or model_id
                return {
                    "ok": True,
                    "model": actual,
                    "transferred": bool(model_id and actual != model_id),
                    "ms": int((utils.now_ts() - at) * 1000),
                }
            except Exception as e:
                return {
                    "ok": False,
                    "model": "",
                    "transferred": False,
                    "error": str(e),
                    "ms": int((utils.now_ts() - at) * 1000),
                }

        results = await asyncio.gather(*[_one() for _ in range(concurrency)])
        ok_results = [item for item in results if item.get("ok")]
        latencies = [int(item.get("ms") or 0) for item in ok_results]
        models: dict[str, int] = {}
        for item in ok_results:
            name = str(item.get("model") or "")
            if name:
                models[name] = models.get(name, 0) + 1
        transferred = sum(1 for item in results if item.get("transferred"))
        errors = [str(item.get("error") or "") for item in results if not item.get("ok")]
        return {
            "ok": bool(ok_results),
            "requested": model_id,
            "concurrency": concurrency,
            "succeeded": len(ok_results),
            "failed": len(results) - len(ok_results),
            "transferred": transferred,
            "avg_ms": int(sum(latencies) / len(latencies)) if latencies else int((utils.now_ts() - started) * 1000),
            "max_ms": max(latencies) if latencies else 0,
            "ms": int((utils.now_ts() - started) * 1000),
            "models": models,
            "errors": errors[:5],
            "results": results,
        }

    async def models_probe(self, request):
        """新增模型前的并发探测：直连该提供商凭据，逐档压测 ping，返回可用最大并发。"""
        body = await request.json()
        model_id = str((body or {}).get("id") or "").strip()
        provider_id = str((body or {}).get("provider_id") or "").strip()
        if not model_id or not provider_id:
            return ({"error": "id and provider_id required"}, 400)
        provider = next(
            (item for item in self.main.pool.list_providers() if str(item.get("id")) == provider_id),
            None,
        )
        if provider is None:
            return ({"error": f"provider not found: {provider_id}"}, 404)
        base_url = str(provider.get("base_url") or "")
        api_key = str(provider.get("api_key") or "")
        if not base_url:
            return ({"error": "provider base_url is empty"}, 400)

        async def _one() -> dict:
            started = utils.now_ts()
            try:
                response = await self.main.pool.engine.chat(
                    base_url,
                    api_key,
                    ChatRequest(
                        messages=[{"role": "user", "content": "Reply with: pong"}],
                        model=model_id,
                        max_tokens=MODEL_PROBE_MAX_TOKENS,
                    ),
                )
                ok = bool((response.content or "").strip() or response.tool_calls)
                return {
                    "ok": ok,
                    "ms": int((utils.now_ts() - started) * 1000),
                    "error": "" if ok else "empty response",
                }
            except Exception as e:
                return {
                    "ok": False,
                    "ms": int((utils.now_ts() - started) * 1000),
                    "error": str(e),
                }

        levels: list[dict] = []
        max_ok = 0
        last_error = ""
        for level in MODEL_PROBE_LEVELS:
            started = utils.now_ts()
            try:
                batch = await asyncio.wait_for(
                    asyncio.gather(*[_one() for _ in range(level)]),
                    timeout=MODEL_PROBE_LEVEL_TIMEOUT_SECS,
                )
            except asyncio.TimeoutError:
                batch = [
                    {"ok": False, "error": "level timeout", "ms": int((utils.now_ts() - started) * 1000)}
                    for _ in range(level)
                ]
            succeeded = sum(1 for item in batch if item.get("ok"))
            latencies = [int(item.get("ms") or 0) for item in batch if item.get("ok")]
            errors = [str(item.get("error") or "") for item in batch if not item.get("ok")]
            if errors:
                last_error = errors[0]
            levels.append(
                {
                    "concurrency": level,
                    "succeeded": succeeded,
                    "failed": level - succeeded,
                    "avg_ms": int(sum(latencies) / len(latencies)) if latencies else 0,
                }
            )
            if succeeded < level:
                break
            max_ok = level
        return {
            "ok": max_ok > 0,
            "model": f"{provider_id}:{model_id}",
            "max_concurrency": max_ok,
            "levels": levels,
            "error": "" if max_ok > 0 else last_error or "probe failed",
        }
