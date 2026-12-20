"""模型分派：并发闸门、熔断、负载分流、难度路由与任务分派。"""

from __future__ import annotations

import asyncio
import hashlib
import math
import time
from email.utils import parsedate_to_datetime
import uuid
from collections import deque
from typing import Any

from ..shared import texts, utils
from ..shared.constants import PROVIDER_KEY_COOLDOWN_SECS
from .base import ChatRequest, ChatResponse, EngineError, TaskSpec
from .gate import PriorityGate
from .router import classify


def _provider_match(provider_id: str, pattern: str) -> bool:
    name = str(provider_id or "")
    pat = str(pattern or "").strip()
    if not pat:
        return False
    if pat.endswith("*"):
        return name.startswith(pat[:-1])
    return name == pat


class DispatchGate:
    """熔断/闸门/路由/分派：chat 链的执行半区（目录查询走 pool.catalog）。"""

    BREAKER_THRESHOLD = 3
    BREAKER_BASE_COOLDOWN = 60.0
    BREAKER_MAX_COOLDOWN = 600.0

    ROUTING_LOG_MAX = 50

    def __init__(self, pool):
        self.pool = pool
        self.gate = PriorityGate(int(getattr(pool.config, "max_concurrent_requests", 0) or 0))
        self._breaker: dict[str, dict] = {}
        self._provider_active: dict[str, int] = {}
        self._ever_ok: set[str] = set()
        self.routing_cache: dict[str, tuple] = {}
        self.routing_stats: dict[str, int] = {}
        self.routing_log: deque = deque(maxlen=self.ROUTING_LOG_MAX)
        self._key_cursor: dict[str, int] = {}
        self._key_health: dict[str, dict] = {}

    @staticmethod
    def _key_fingerprint(provider: dict, key: dict) -> str:
        return hashlib.sha256(f"{provider['id']}\0{provider.get('base_url', '')}\0{key['api_key']}".encode()).hexdigest()

    def _key_state(self, provider: dict, key: dict) -> dict:
        if not key.get("enabled", True):
            return {"status": "disabled", "cooldown_left": 0}
        health = self._key_health.get(self._key_fingerprint(provider, key)) or {}
        if health.get("status") == "invalid":
            return {"status": "invalid", "cooldown_left": 0}
        remaining = math.ceil(float(health.get("until") or 0) - time.time())
        return {"status": "cooling" if remaining > 0 else "ready", "cooldown_left": max(0, remaining)}

    def _ready_keys(self, provider: dict) -> list[dict]:
        keys = [key for key in self.catalog._credentials(provider) if self._key_state(provider, key)["status"] == "ready"]
        if not keys:
            return []
        cursor = self._key_cursor.get(provider["id"], 0) % len(keys)
        self._key_cursor[provider["id"]] = cursor + 1
        return keys[cursor:] + keys[:cursor]

    @staticmethod
    def _credential_error(error: BaseException) -> tuple[int, float]:
        seen: set[int] = set()
        while id(error) not in seen:
            seen.add(id(error))
            status = getattr(error, "status_code", 0)
            if status in (401, 403, 429):
                response = getattr(error, "response", None)
                headers = getattr(response, "headers", {})
                retry = str(headers.get("retry-after") or "")
                delay = PROVIDER_KEY_COOLDOWN_SECS
                if retry:
                    try:
                        value = float(retry)
                    except ValueError:
                        try:
                            value = parsedate_to_datetime(retry).timestamp() - time.time()
                        except (ValueError, TypeError, OverflowError):
                            value = delay
                    if math.isfinite(value):
                        delay = max(delay, value)
                return int(status), delay
            cause = error.__cause__ or error.__context__
            if cause is None:
                break
            error = cause
        return 0, 0.0

    @property
    def sdk(self):
        return self.pool.sdk

    @property
    def config(self):
        return self.pool.config

    @property
    def engine(self):
        return self.pool.engine

    @property
    def catalog(self):
        return self.pool.catalog

    def breaker_state(self) -> list[dict]:
        import time as _time

        now = _time.time()
        state = []
        for model_id, info in self._breaker.items():
            until = float(info.get("until") or 0)
            if until <= now:
                continue
            state.append({"model": model_id, "fails": info.get("fails", 0), "cooldown_left": int(until - now)})
        return state

    def breaker_reset(self, model_id: str = "") -> int:
        """手动清除熔断状态（编排页健康卡重置按钮）：清全部或指定模型。"""
        breaker = self._breaker
        if model_id:
            removed = 1 if breaker.pop(str(model_id), None) is not None else 0
            return removed
        removed = len(breaker)
        breaker.clear()
        return removed

    def _record_fail(self, model_id: str) -> None:
        import time as _time

        info = self._breaker.setdefault(model_id, {"fails": 0, "until": 0})
        info["fails"] = int(info.get("fails", 0)) + 1
        if info["fails"] >= self.BREAKER_THRESHOLD:
            cooldown = min(
                self.BREAKER_BASE_COOLDOWN * (2 ** (info["fails"] - self.BREAKER_THRESHOLD)), self.BREAKER_MAX_COOLDOWN
            )
            info["until"] = _time.time() + cooldown

    def _record_success(self, model_id: str) -> None:
        self._breaker.pop(model_id, None)
        self._ever_ok.add(str(model_id))

    def _is_open(self, model_id: str) -> bool:
        import time as _time

        info = self._breaker.get(model_id)
        return bool(info and float(info.get("until") or 0) > _time.time())

    def resolve_task_model(self, spec: TaskSpec) -> dict:
        """解析任务模型：显式 model > cfg.task_models[kind] > aux_model（非 chat）> needs 过滤 >"""
        models = self.catalog.list_models()
        if not models:
            raise EngineError(texts.t("provider_no_models"))
        explicit = str(spec.model or "")
        if not explicit:
            task_models = getattr(self.config, "task_models", None)
            if isinstance(task_models, dict):
                explicit = str(task_models.get(spec.kind) or "")
                if str(spec.kind) == "chat" and str(spec.chat_key or ""):
                    tail = str(spec.chat_key).rsplit("@", 1)[0]
                    segs = tail.split(":")
                    detail = segs[1] if len(segs) >= 2 else ""
                    tier = str(task_models.get("chat_" + detail) or "")
                    if tier:
                        explicit = tier
        if not explicit and str(spec.kind) != "chat":
            explicit = str(getattr(self.config, "aux_model", "") or "").strip()
        if explicit:
            for model in models:
                if model["id"] == explicit:
                    return model
            for model in models:
                if model.get("model") == explicit:
                    return model
            self.sdk.logger.warning(f"task model {explicit!r} not found for kind {spec.kind!r}, falling back to pool")
        candidates = models
        needs = [str(n) for n in (spec.needs or []) if str(n)]
        if needs:
            capable = [m for m in candidates if self.catalog._meets_needs(m, needs)]
            if capable:
                candidates = capable
            elif "vision" in needs:
                hinted = [m for m in candidates if self._vision_name_hint(m)]
                if hinted:
                    self.sdk.logger.info(f"no model advertises vision; using name-based candidate {hinted[0]['id']!r}")
                    candidates = hinted
                else:
                    self.sdk.logger.warning(
                        "no vision-capable model found: set task_models.vision in config "
                        '(e.g. {"vision": "provider:model"}) or use a vision model'
                    )
                    raise EngineError(texts.t("no_vision_model"))
            else:
                self.sdk.logger.warning(
                    f"no model meets needs {needs} for task {spec.kind!r}, falling back to full pool"
                )
        if str(spec.prefer or "").lower() == "cheap" and len(candidates) > 1:
            costs = self.catalog.model_costs()
            priced = [m for m in candidates if m["id"] in costs]
            rest = [m for m in candidates if m["id"] not in costs]
            priced.sort(key=lambda m: costs[m["id"]]["input"] + costs[m["id"]]["output"])
            candidates = priced + rest
        return candidates[0]

    _VISION_HINTS = (
        "gpt-4o",
        "gpt-4.1",
        "gpt-5",
        "o4-",
        "gemini",
        "claude-3",
        "claude-4",
        "glm-4v",
        "glm-4.1v",
        "glm-4.5v",
        "qwen-vl",
        "qwen2-vl",
        "qwen2.5-vl",
        "qwen3-vl",
        "-vl-",
        "-vl",
        "llava",
        "pixtral",
        "internvl",
        "minicpm-v",
        "vision",
    )

    @classmethod
    def _vision_name_hint(cls, model: dict) -> bool:
        name = f"{model.get('id', '')} {model.get('model', '')}".lower()
        return any(hint in name for hint in cls._VISION_HINTS)

    @staticmethod
    def _first_user_text(request: ChatRequest) -> str:
        for message in request.messages or []:
            if not isinstance(message, dict) or message.get("role") != "user":
                continue
            content = message.get("content")
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                parts = [
                    str(part.get("text") or "")
                    for part in content
                    if isinstance(part, dict) and part.get("type") == "text"
                ]
                return "\n".join(part for part in parts if part)
            return ""
        return ""

    def _route_chat_spec(self, spec: TaskSpec, request: ChatRequest) -> None:
        if not getattr(self.config, "routing_enabled", False):
            return
        if spec.kind != "chat" or spec.prefer or spec.model or spec.needs:
            return
        text = self._first_user_text(request)
        if not text:
            return
        chat_key = str(spec.chat_key or "")
        now = time.time()
        try:
            ttl = float(getattr(self.config, "routing_ttl", 300) or 0)
        except (TypeError, ValueError):
            ttl = 300.0
        prefer = reason = ""
        cached = False
        if chat_key and ttl > 0:
            hit = self.routing_cache.get(chat_key)
            if hit and now - float(hit[2]) < ttl:
                prefer, reason = str(hit[0]), str(hit[1])
                cached = True
        if not prefer:
            prefer, reason = classify(text)
            if chat_key and ttl > 0:
                if len(self.routing_cache) > 256:
                    self.routing_cache = {k: v for k, v in self.routing_cache.items() if now - float(v[2]) < ttl}
                self.routing_cache[chat_key] = (prefer, reason, now)
        spec.prefer = prefer
        self.routing_stats[prefer] = self.routing_stats.get(prefer, 0) + 1
        self.routing_log.append({"chat_key": chat_key, "prefer": prefer, "reason": reason, "ts": now})
        scope = f"[{chat_key}] " if chat_key else ""
        suffix = "; cache hit" if cached else ""
        self.sdk.logger.debug(f"model routing {scope}-> {prefer} ({reason}){suffix}")

    async def dispatch(
        self,
        spec: TaskSpec,
        request: ChatRequest,
        on_delta=None,
        on_reset=None,
        on_reasoning=None,
    ) -> ChatResponse:
        """按 TaskSpec 分派任务模型后走统一 chat 链（failover/熔断照常生效）。"""
        self._route_chat_spec(spec, request)
        model = self.resolve_task_model(spec)
        effort = (
            str(getattr(request, "reasoning_effort", "") or "")
            or str(model.get("reasoning_effort") or "")
            or str(model.get("provider_reasoning_effort") or "")
            or str(getattr(self.config, "reasoning_effort", "") or "")
        )
        if not effort and str(spec.kind) == "chat" and str(spec.prefer or "") == "cheap":
            effort = str(getattr(self.config, "effort_smalltalk", "") or "")
        scoped = ChatRequest(
            messages=request.messages,
            tools=request.tools,
            model=model["id"],
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            output_budget=request.output_budget,
            needs=request.needs,
            reasoning_effort=effort,
        )
        priority = int(spec.priority or 0) if str(spec.kind) == "chat" else 8
        return await self.chat(
            scoped, on_delta=on_delta, on_reset=on_reset, on_reasoning=on_reasoning, priority=priority
        )

    @property
    def saturated(self) -> bool:
        """并发闸门满载：上游可据此跳过插话问询等可选工作。"""
        return self.gate.saturated

    def background_blocked(self) -> bool:
        """后台任务（压缩/标题/画像提炼/工具筛选/中止判定）此时是否应让路。"""
        try:
            return self.gate.saturated
        except Exception:
            return False

    async def chat(
        self, request: ChatRequest, on_delta=None, on_reset=None, on_reasoning=None, priority: int = 0
    ) -> ChatResponse:
        primary = self.catalog.resolve_model(request.model, request.needs)
        chain = [primary]
        if getattr(self.config, "model_failover", True):
            backups: list[dict] = []
            for model in self.catalog.list_models():
                if model["id"] == primary["id"]:
                    continue
                if self.catalog._meets_needs(model, request.needs):
                    chain.append(model)
                elif self.catalog._unknown_needs(model, request.needs):
                    backups.append(model)
            chain.extend(backups)
        chain.sort(key=lambda m: 1 if self._is_open(m["id"]) else 0)
        keep = [str(x) for x in (getattr(self.config, "provider_steer_keep", []) or [])]
        primary_keep = any(_provider_match(primary["provider"], k) for k in keep)
        if primary_keep:
            same = [m for m in chain if m["provider"] == primary["provider"]]
            if len(same) < len(chain):
                self.sdk.logger.debug(
                    f"breaker fallback guard: {primary['provider']} is steer-keep, "
                    f"dropped {len(chain) - len(same)} cross-provider models"
                )
                chain = same
        if not str(getattr(request, "reasoning_effort", "") or ""):
            inherited = (
                str(primary.get("reasoning_effort") or "")
                or str(primary.get("provider_reasoning_effort") or "")
                or str(getattr(self.config, "reasoning_effort", "") or "")
            )
            if inherited:
                request.reasoning_effort = inherited
        if bool(getattr(self.config, "provider_load_steering", True)) and chain:
            threshold = max(
                1,
                int(chain[0].get("max_concurrency") or getattr(self.config, "provider_steer_active", 2) or 2),
            )
            primary_active = self._provider_active.get(chain[0]["provider"], 0)
            if primary_active >= threshold and not primary_keep:
                before = chain[0]["id"]
                chain.sort(
                    key=lambda m: (
                        1 if self._is_open(m["id"]) else 0,
                        0 if str(m["id"]) in self._ever_ok else 1,
                        self._provider_active.get(m["provider"], 0),
                    )
                )
                if chain[0]["id"] != before:
                    self.sdk.logger.debug(f"load steering: {before} active={primary_active} -> {chain[0]['id']}")
            elif primary_keep and primary_active >= threshold:
                self.sdk.logger.debug(
                    f"load steering skipped: {chain[0]['provider']} is steer-keep (active={primary_active})"
                )
        from ..runtime.execution import ExecutionRuntime

        errors: list[str] = []
        gate = self.gate
        gate.set_limit(int(getattr(self.config, "max_concurrent_requests", 0) or 0))
        await gate.acquire(priority)
        try:
            providers = {provider["id"]: provider for provider in self.catalog.list_providers()}
            keys = {pid: self._ready_keys(providers[pid]) for pid in dict.fromkeys(model["provider"] for model in chain)}
            attempts = [(model, key) for model in chain for key in keys[model["provider"]]]
            failed_models: set[str] = set()
            attempt = 0
            for index, (model, key) in enumerate(attempts):
                provider = providers[model["provider"]]
                if model["id"] in failed_models or self._key_state(provider, key)["status"] != "ready":
                    continue
                attempt += 1
                temperature = request.temperature
                if temperature is None:
                    temperature = model.get("temperature")
                if temperature is None:
                    temperature = getattr(self.config, "temperature", 0.7)
                max_tokens = request.max_tokens or model.get("max_tokens") or getattr(self.config, "max_tokens", 2048)
                native_cap = int(model.get("max_output_tokens", 0) or 0)
                if native_cap > 0:
                    max_tokens = min(max_tokens, native_cap)
                budget = int(getattr(self.config, "max_output_tokens", 0) or 0)
                request_budget = int(request.output_budget or 0)
                scope = ExecutionRuntime.current()
                policy = scope.runtime.view(scope.run.id).get("budget", {}) if scope is not None else {}
                if policy.get("enabled") and "limit_output" in policy.get("behaviors", ()) and policy.get("output_tokens"):
                    request_budget = min(request_budget or int(policy["output_tokens"]), int(policy["output_tokens"]))
                if request_budget:
                    budget = min(budget or request_budget, request_budget)
                if budget > 0 and (not max_tokens or max_tokens > budget):
                    max_tokens = budget
                scoped = ChatRequest(
                    messages=request.messages,
                    tools=request.tools,
                    model=model["model"],
                    temperature=temperature,
                    max_tokens=max_tokens,
                    output_budget=budget,
                    reasoning_effort=str(getattr(request, "reasoning_effort", "") or ""),
                )
                span_id = uuid.uuid4().hex
                started = time.monotonic()
                first_token_ms: int | None = None
                async def observed_delta(piece: str) -> None:
                    nonlocal first_token_ms
                    if piece and first_token_ms is None:
                        first_token_ms = int((time.monotonic() - started) * 1000)
                    if on_delta is not None:
                        result = on_delta(piece)
                        if asyncio.iscoroutine(result):
                            await result
                await ExecutionRuntime.observe("model.call", {"phase": "start", "span_id": span_id, "model": model["id"], "key_id": key["id"], "attempt": attempt})
                self._provider_active[model["provider"]] = self._provider_active.get(model["provider"], 0) + 1
                try:
                    extra = {"on_reasoning": on_reasoning} if on_reasoning is not None else {}
                    response = await self.engine.chat(
                        model.get("base_url", ""),
                        key["api_key"],
                        scoped,
                        on_delta=observed_delta if on_delta is not None else None,
                        on_reset=on_reset,
                        **extra,
                    )
                except asyncio.CancelledError:
                    await ExecutionRuntime.observe("model.call", {"phase": "end", "span_id": span_id, "model": model["id"], "ok": False, "error_type": "cancelled", "ms": int((time.monotonic() - started) * 1000)})
                    raise
                except EngineError as e:
                    status, cooldown = self._credential_error(e)
                    if status:
                        self._key_health[self._key_fingerprint(provider, key)] = {"status": "invalid" if status in (401, 403) else "cooling", "until": time.time() + cooldown}
                    else:
                        self._record_fail(model["id"])
                        failed_models.add(model["id"])
                    await ExecutionRuntime.observe("model.call", {"phase": "end", "span_id": span_id, "model": model["id"], "key_id": key["id"], "ok": False, "error_type": type(e).__name__, "http_status": status or None, "ms": int((time.monotonic() - started) * 1000)})
                    message = str(e).replace(key["api_key"], "***") if key["api_key"] else str(e)
                    errors.append(f"{model['id']}: {message}")
                    if index + 1 < len(attempts) and on_reset is not None:
                        try:
                            result = on_reset()
                            if asyncio.iscoroutine(result):
                                await result
                        except Exception:
                            pass
                    continue
                finally:
                    self._provider_active[model["provider"]] = max(0, self._provider_active.get(model["provider"], 0) - 1)
                prices = self.catalog.model_costs().get(model["id"])
                usage = dict(response.usage)
                estimated_cost = (int(usage["prompt_tokens"]) * prices["input"] + int(usage["completion_tokens"]) * prices["output"]) / 1_000_000 if prices is not None and "prompt_tokens" in usage and "completion_tokens" in usage else None
                await ExecutionRuntime.observe("model.call", {"phase": "end", "span_id": span_id, "model": model["id"], "key_id": key["id"], "ok": bool((response.content or "").strip() or response.tool_calls), "ms": int((time.monotonic() - started) * 1000), "first_token_ms": first_token_ms, "usage": usage, "estimated_cost": estimated_cost})
                response.model = model["id"]
                if index + 1 < len(attempts) and not (response.content or "").strip() and not response.tool_calls:
                    self._record_fail(model["id"])
                    failed_models.add(model["id"])
                    errors.append(f"{model['id']}: empty content (no text, no tool calls)")
                    if on_reset is not None:
                        try:
                            result = on_reset()
                            if asyncio.iscoroutine(result):
                                await result
                        except Exception:
                            pass
                    continue
                self._record_success(model["id"])
                return response
            raise EngineError(texts.t("engine_all_failed", errors=" | ".join(errors)))
        finally:
            self.gate.release()

    async def describe_images(self, image_urls: list, prompt: str = "", on_error: str = "empty") -> list[str]:
        """逐张图片走视觉模型描述。"""

        descriptions: list[str] = []
        for url in image_urls[:3]:
            parts: list = [
                {
                    "type": "text",
                    "text": prompt
                    or "Describe this image in detail in its likely language: subjects, text, layout and anything notable.",
                },
                {"type": "image_url", "image_url": {"url": utils.image_data_url(url)}},
            ]
            try:
                response = await self.dispatch(
                    TaskSpec(kind="vision", needs=["vision"]),
                    ChatRequest(messages=[{"role": "user", "content": parts}], max_tokens=800),
                )
                text = (response.content or "").strip()
            except Exception as e:
                self.sdk.logger.warning(f"vision delegate failed: {e}")
                text = ""
            if not text and on_error == "text":
                text = texts.t("vision_unavailable")
            descriptions.append(text)
        return descriptions

    async def test_model(self, model_id: str) -> ChatResponse:
        return await self.chat(ChatRequest(messages=[{"role": "user", "content": "ping"}], model=model_id or None))
