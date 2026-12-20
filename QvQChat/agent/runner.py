from __future__ import annotations

import asyncio
import difflib
import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

from ..engine.base import ChatRequest, EngineError, TaskSpec
from ..core.a2ui import A2UI_TOOL_NAME
from ..shared import texts, utils
from ..shared.constants import EXECUTION_PREVIEW_CHARS
from ..conversation.policy import get_policy as _policy_get
from ..agent.prompts import CRITIQUE_PROMPT, REFLEXION_PLAN_PROMPT
from ..shared.utils import truncate
from .tools import ToolContext, ToolRegistry
from .toolcatalog import TOOL_SEARCH_NAME, schema_name
from .toolinject import ToolInjector, parse_search_matches

_TOOL_NAME_STRIP_EDGE = "`'\"「」『』“”‘’"
_TOOL_NAME_STRIP_TAIL = "。．."

_PROGRESS_STRIP_RE = re.compile(r"[\s，,。！!？?~～*·、；;：:,.!?～—\-]+")


def _progress_signature(text: str) -> str:
    return _PROGRESS_STRIP_RE.sub("", str(text or "")).lower()


def _is_near_duplicate(speech: str, seen: list[str]) -> bool:
    signature = _progress_signature(speech)
    if not signature:
        return False
    for prior in seen:
        if signature == prior:
            return True
        ratio = difflib.SequenceMatcher(None, signature, prior).ratio()
        if ratio >= 0.6:
            return True
    return False


@dataclass
class AgentResult:
    text: str
    tool_trace: list = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    rounds: list = field(default_factory=list)
    model: str = ""
    plan: str = ""
    critique: str = ""
    delivery_hint: bool | None = None
    tool_injection: dict = field(default_factory=dict)


class AgentRunner:
    def __init__(self, pool: Any, registry: ToolRegistry, config: Any):
        self.pool = pool
        self.registry = registry
        self.config = config
        self._prefill_failures: set[str] = set()
        from .toolselect import ToolSelector

        self.selector = ToolSelector(self)
        self.injector = ToolInjector(self)

    def _session_block(self, ctx: ToolContext) -> str:
        platform = str(getattr(ctx, "platform", "") or "")
        if not platform:
            return ""
        detail_type = str(getattr(ctx, "detail_type", "") or "")
        kind = "group" if detail_type == "group" else ("channel" if detail_type == "channel" else "private")
        return texts.t(
            "session_context",
            platform=platform,
            kind=kind,
            target_id=str(getattr(ctx, "target_id", "") or "-"),
            user_id=str(getattr(ctx, "user_id", "") or "-"),
        )

    def _ctx_is_admin(self, ctx: ToolContext) -> bool:
        if ctx.main is None:
            return True
        try:
            return bool(ctx.main.is_admin(str(ctx.user_id or ""), ctx.origin, ctx.platform))
        except Exception:
            return True

    def _tool_visible_nonadmin(self, name: str) -> bool:
        tool = self.registry.get(name)
        if tool is None:
            return False
        if utils.match_pattern(name, list(getattr(self.config, "admin_tools", []) or [])):
            return False
        if getattr(tool, "access", "admin") == "safe":
            return True
        return utils.match_pattern(name, list(getattr(self.config, "safe_tools", []) or []))

    def _reinforce_advertised_tools(
        self, schemas: list, system: str, ctx, persona_tools, hidden_by_select: list
    ) -> list[str]:
        present = {str(s.get("function", {}).get("name") or "") for s in schemas}
        mentioned = set(re.findall(r"eco_[A-Za-z0-9_]+", str(system or "")))
        wanted = sorted(name for name in mentioned - present if name)
        if not wanted:
            return []
        admin = self._ctx_is_admin(ctx)
        known = self._all_tool_names()
        reinforced: list[str] = []
        for name in wanted:
            if name not in known:
                continue
            if not admin and not self._tool_visible_nonadmin(name):
                continue
            entry = next(
                (
                    s
                    for s in self.registry.llm_schemas(
                        whitelist=persona_tools,
                        disabled=list(getattr(self.config, "disabled_tools", []) or []),
                    )
                    if s.get("function", {}).get("name") == name
                ),
                None,
            )
            if entry is not None:
                schemas.append(entry)
                reinforced.append(name)
                if name in hidden_by_select:
                    hidden_by_select.remove(name)
        return reinforced

    def _assistant_message(self, content: str | None, tool_calls: list) -> dict:
        message: dict = {"role": "assistant", "content": content or ""}
        serialized = []
        for index, tc in enumerate(tool_calls):
            serialized.append(
                {
                    "id": tc.call_id or f"call_{int(time.time() * 1000)}_{index}",
                    "type": "function",
                    "function": {
                        "name": tc.name,
                        "arguments": json.dumps(tc.arguments or {}, ensure_ascii=False),
                    },
                }
            )
        if serialized:
            message["tool_calls"] = serialized
        return message

    async def _run_tool(
        self,
        tool_call,
        ctx: ToolContext,
        trace: list,
        on_tool_event=None,
        step_id: str = "",
        call_memo: dict | None = None,
        allowed_names: set[str] | None = None,
    ) -> tuple[str, bool]:
        arguments_text = (
            tool_call.arguments
            if isinstance(tool_call.arguments, str)
            else json.dumps(tool_call.arguments or {}, ensure_ascii=False)
        )
        tool_entry = self.registry.get(tool_call.name)
        origin = str(getattr(tool_entry, "origin", "") or "")
        owner = self.registry.owner_of(tool_call.name) or str(getattr(tool_entry, "owner", "") or "")
        access = str(getattr(tool_entry, "access", "") or "")
        event_base = {
            "step_id": step_id,
            "call_id": tool_call.call_id,
            "name": tool_call.name,
            "origin": origin,
            "owner": owner,
            "access": access,
        }
        preview = truncate(arguments_text, EXECUTION_PREVIEW_CHARS)
        from ..runtime.execution import ExecutionRuntime

        if allowed_names is not None and str(tool_call.name) not in allowed_names:
            missing = self.registry.get(tool_call.name) is None
            denied = texts.t("tool_not_found" if missing else "tool_scope_denied", name=tool_call.name)
            await ExecutionRuntime.observe("run.tool", {**event_base, "phase": "start", "arguments": preview})
            await ExecutionRuntime.observe(
                "run.tool",
                {
                    **event_base,
                    "phase": "end",
                    "arguments": preview,
                    "output": truncate(denied, EXECUTION_PREVIEW_CHARS),
                    "ms": 0,
                    "ok": False,
                },
            )
            trace.append(
                {
                    "tool": tool_call.name,
                    "arguments": truncate(arguments_text, 300),
                    "output": truncate(denied, 300),
                    "ms": 0,
                    "origin": origin,
                    "owner": owner,
                }
            )
            return denied, True
        memo_key = ""
        if call_memo is not None and tool_entry is not None and getattr(tool_entry, "dedupe_success", False):
            memo_key = tool_call.name + "\x00" + arguments_text
        if memo_key and memo_key in call_memo:
            prior = call_memo[memo_key]
            duplicate_note = (
                "duplicate call: this tool was already called with identical arguments in this run. "
                "Do NOT repeat it — act on the previous result below or change the arguments. "
                "Previous output: " + truncate(prior, 300)
                if prior
                else "duplicate call already in flight this run"
            )
            trace.append(
                {
                    "tool": tool_call.name,
                    "arguments": truncate(arguments_text, 300),
                    "output": truncate(duplicate_note, 300),
                    "ms": 0,
                    "origin": origin,
                    "owner": owner,
                    "duplicate": True,
                }
            )
            await ExecutionRuntime.observe("run.tool", {**event_base, "phase": "start", "arguments": preview})
            await ExecutionRuntime.observe(
                "run.tool",
                {
                    **event_base,
                    "phase": "end",
                    "arguments": preview,
                    "output": truncate(duplicate_note, EXECUTION_PREVIEW_CHARS),
                    "ms": 0,
                    "ok": True,
                    "duplicate": True,
                },
            )
            return duplicate_note, False
        if memo_key:
            call_memo[memo_key] = ""
        await ExecutionRuntime.observe("run.tool", {**event_base, "phase": "start", "arguments": preview})
        if on_tool_event is not None:
            try:
                result = on_tool_event(
                    {
                        "phase": "start",
                        "step_id": step_id,
                        "name": tool_call.name,
                        "origin": origin,
                        "owner": owner,
                        "arguments": truncate(arguments_text, 2000),
                    }
                )
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                pass
        started = time.monotonic()
        meta: dict = {}
        try:
            output = await self.registry.invoke(
                tool_call.name,
                tool_call.arguments,
                ctx,
                timeout=float(getattr(self.config, "tool_timeout", 120)),
                meta=meta,
            )
        except Exception as e:
            output = f"error: {e}"
            meta["error"] = True
        ms = int((time.monotonic() - started) * 1000)
        await ExecutionRuntime.observe(
            "run.tool",
            {
                **event_base,
                "phase": "end",
                "arguments": preview,
                "output": truncate(output, EXECUTION_PREVIEW_CHARS),
                "ms": ms,
                "ok": not bool(meta.get("error")),
            },
        )
        if memo_key:
            if meta.get("error"):
                call_memo.pop(memo_key, None)
            else:
                call_memo[memo_key] = str(output or "")
        trace.append(
            {
                "tool": tool_call.name,
                "arguments": truncate(arguments_text, 300),
                "output": truncate(output, 300),
                "ms": ms,
                "origin": origin,
                "owner": owner,
            }
        )
        if on_tool_event is not None:
            try:
                result = on_tool_event(
                    {
                        "phase": "end",
                        "step_id": step_id,
                        "name": tool_call.name,
                        "origin": origin,
                        "owner": owner,
                        "output": truncate(output, 2000),
                        "ms": ms,
                    }
                )
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                pass
        return output, bool(meta.get("error"))

    @staticmethod
    def _sanitize_contexts(contexts: list) -> list:
        cleaned: list = []
        for message in contexts:
            if not isinstance(message, dict):
                continue
            role = message.get("role")
            if role == "user":
                cleaned.append({"role": "user", "content": message.get("content")})
            elif role == "assistant":
                entry: dict = {"role": "assistant", "content": message.get("content") or ""}
                if message.get("tool_calls"):
                    entry["tool_calls"] = message["tool_calls"]
                cleaned.append(entry)
            elif role == "tool":
                entry = {"role": "tool", "content": message.get("content") or ""}
                if message.get("tool_call_id"):
                    entry["tool_call_id"] = message["tool_call_id"]
                cleaned.append(entry)
            elif role == "system":
                cleaned.append({"role": "system", "content": message.get("content") or ""})
        return cleaned

    @staticmethod
    def _images_from_output(output: str) -> list:
        try:
            parsed = json.loads(output)
        except (json.JSONDecodeError, TypeError):
            return []
        if not isinstance(parsed, dict):
            return []
        images = []
        for key in ("image_path", "image_url", "image"):
            value = parsed.get(key)
            if isinstance(value, str) and value:
                images.append(value)
        return images

    def _pool_capability(self, need: str) -> str:
        pool = getattr(self, "pool", None)
        status = getattr(pool, "capability_status", None)
        if not callable(status):
            return "unknown"
        try:
            result = status(need)
        except Exception:
            return "unknown"
        return str(result) if result else "unknown"

    @staticmethod
    def _clean_tool_name_line(line: str) -> str:
        text = str(line or "").strip()
        while True:
            before = text
            text = text.strip(_TOOL_NAME_STRIP_EDGE).rstrip(_TOOL_NAME_STRIP_TAIL).strip()
            if text == before:
                return text

    @staticmethod
    def _is_tool_call_form(line: str, tool_names: set) -> bool:
        text = str(line or "").strip()
        if not text or "(" not in text:
            return False
        for name in tool_names:
            if not text.startswith(name):
                continue
            rest = text[len(name) :].strip()
            if len(rest) >= 2 and rest.startswith("(") and rest.endswith(")"):
                return True
        return False

    @classmethod
    def _is_tool_name_text(cls, text: str, tool_names: set) -> bool:
        stripped = str(text or "").strip()
        if not stripped or not tool_names:
            return False
        lines = [cls._clean_tool_name_line(line) for line in stripped.splitlines()]
        lines = [line for line in lines if line]
        if lines and all(line in tool_names or cls._is_tool_call_form(line, tool_names) for line in lines):
            return True
        joined = cls._clean_tool_name_line(" ".join(stripped.split()))
        return bool(joined) and cls._is_tool_call_form(joined, tool_names)

    def _all_tool_names(self) -> set:
        names: set = set()
        registry = getattr(self, "registry", None)
        if registry is None:
            return names
        listing = getattr(registry, "list", None)
        if callable(listing):
            try:
                names |= {str(t.name) for t in (listing() or [])}
            except Exception:
                pass
        if not names:
            internal = getattr(registry, "_tools", None)
            if isinstance(internal, dict):
                names |= {str(name) for name in internal}
        return names

    @staticmethod
    def _eco_names_from_contexts(contexts: list) -> set:
        names: set = set()
        try:
            for message in contexts or []:
                if not isinstance(message, dict):
                    continue
                blob = message.get("content")
                if isinstance(blob, list):
                    blob = "\n".join(str(p.get("text") or "") for p in blob if isinstance(p, dict))
                if not isinstance(blob, str):
                    blob = ""
                tool_calls = message.get("tool_calls")
                if tool_calls:
                    try:
                        blob += "\n" + json.dumps(tool_calls, ensure_ascii=False, default=str)
                    except (TypeError, ValueError):
                        pass
                if blob and "eco_" in blob:
                    names.update(re.findall(r"eco_[A-Za-z0-9_]+", blob))
        except Exception:
            pass
        return names

    async def _dispatch(
        self,
        kind: str,
        request: ChatRequest,
        *,
        needs: list | None = None,
        model: str | None = None,
        prefer: str = "",
        on_delta=None,
        on_reset=None,
        on_reasoning=None,
        chat_key: str = "",
        priority: int = 0,
    ):
        dispatch = getattr(self.pool, "dispatch", None)
        if callable(dispatch):
            spec = TaskSpec(kind=kind, needs=needs, prefer=prefer, model=model, chat_key=chat_key, priority=priority)
            return await dispatch(spec, request, on_delta=on_delta, on_reset=on_reset, on_reasoning=on_reasoning)
        return await self.pool.chat(request, on_delta=on_delta, on_reset=on_reset, on_reasoning=on_reasoning)

    def _apply_tools_fallback(self, schemas: list, system: str, model: str | None) -> tuple[list, str, list | None]:
        if not schemas or model:
            return schemas, system, None
        status = self._pool_capability("tool_call")
        if status == "yes":
            return schemas, system, ["tool_call"]
        if status != "no":
            return schemas, system, None
        fallback = str(getattr(self.config, "tools_fallback", "strip") or "strip").lower()
        if fallback == "off":
            return schemas, system, None
        if fallback == "strict":
            raise EngineError(texts.t("no_toolcall_model"))
        return [], system + "\n\n" + texts.t("tools_degraded_note"), None

    @staticmethod
    def _content_text(content) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = [str(p.get("text") or "") for p in content if isinstance(p, dict)]
            return "\n".join(t for t in parts if t)
        return str(content or "")

    @classmethod
    def _last_user_text(cls, contexts: list) -> str:
        for message in reversed(contexts):
            if isinstance(message, dict) and message.get("role") == "user":
                return cls._content_text(message.get("content"))
        return ""

    @classmethod
    def _injection_query(cls, contexts: list) -> str:
        """构造检索用查询：最近三条用户消息拼接（越近越重要）。"""
        parts: list[str] = []
        for message in reversed(contexts or []):
            if isinstance(message, dict) and message.get("role") == "user":
                text = cls._content_text(message.get("content")).strip()
                if text:
                    parts.append(text)
                if len(parts) >= 3:
                    break
        return " ".join(reversed(parts))[:4000]

    @staticmethod
    def _merge_usage(target: dict, response) -> None:
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            target[key] = target.get(key, 0) + (response.usage or {}).get(key, 0)

    async def _plan_phase(self, system: str, contexts: list, usage: dict) -> str:
        user_text = self._last_user_text(contexts)
        if not user_text:
            return ""
        request = ChatRequest(
            messages=[
                {"role": "system", "content": REFLEXION_PLAN_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "<system>\n" + truncate(system, 4000) + "\n</system>\n\n"
                        "<task>\n" + truncate(user_text, 4000) + "\n</task>"
                    ),
                },
            ],
            tools=None,
            temperature=0.2,
        )
        try:
            response = await self._dispatch("compact", request, prefer="cheap")
        except Exception:
            return ""
        self._merge_usage(usage, response)
        return (response.content or "").strip()

    @staticmethod
    def _trace_summary(trace: list, limit: int = 20) -> str:
        lines: list[str] = []
        for entry in trace[:limit]:
            if not isinstance(entry, dict):
                continue
            lines.append(f"- {entry.get('tool')}: {entry.get('output') or ''}")
        if len(trace) > limit:
            lines.append(f"... ({len(trace) - limit} more)")
        return "\n".join(lines)

    async def _critique_phase(self, plan: str, task_text: str, result: AgentResult, prefer: str = "") -> str:
        payload = (
            "<task>\n" + truncate(task_text, 2000) + "\n</task>\n\n"
            "<plan>\n" + truncate(plan, 2000) + "\n</plan>\n\n"
            "<final-reply>\n" + truncate(result.text, 3000) + "\n</final-reply>\n\n"
            "<tool-activity>\n" + (self._trace_summary(result.tool_trace) or "(no tools used)") + "\n</tool-activity>"
        )
        request = ChatRequest(
            messages=[
                {"role": "system", "content": CRITIQUE_PROMPT},
                {"role": "user", "content": payload},
            ],
            tools=None,
            temperature=0.1,
        )
        try:
            response = await self._dispatch("compact", request, prefer="cheap")
        except Exception:
            return ""
        self._merge_usage(result.usage, response)
        return (response.content or "").strip()

    @staticmethod
    def _parse_critique_fix(critique: str) -> str:
        text = (critique or "").strip()
        if not text:
            return ""
        head = text.splitlines()[0].strip()
        if head.upper().startswith("DONE"):
            return ""
        if head.upper().startswith("FIX"):
            body = text[3:].lstrip(": ：-—").strip()
            return body or text
        return ""

    async def _fix_round(
        self,
        system: str,
        contexts: list,
        result: AgentResult,
        fix_points: str,
        *,
        model=None,
        temperature=None,
        on_delta=None,
        on_reset=None,
        on_reasoning=None,
        chat_key: str = "",
        prefer: str = "",
    ) -> None:
        contexts.append({"role": "assistant", "content": result.text})
        contexts.append({"role": "user", "content": texts.t("deep_fix_note", fixes=truncate(fix_points, 2000))})
        request = ChatRequest(
            messages=[{"role": "system", "content": system}] + contexts,
            tools=None,
            model=model,
            temperature=temperature,
        )
        final = await self._dispatch(
            "chat",
            request,
            model=model,
            prefer=prefer,
            on_delta=on_delta,
            on_reset=on_reset,
            on_reasoning=on_reasoning,
            chat_key=chat_key,
        )
        self._merge_usage(result.usage, final)
        final_text, tag_hint = utils.strip_output_tag((final.content or "").strip())
        result.text = final_text
        result.model = final.model or result.model
        if result.delivery_hint is None and tag_hint is not None:
            result.delivery_hint = tag_hint
        result.rounds.append({"text": final_text, "tools": []})

    async def run(
        self,
        *,
        system: str,
        messages: list,
        ctx: ToolContext,
        persona_tools: list | None = None,
        on_tool_round=None,
        on_intermediate=None,
        on_delta=None,
        on_reset=None,
        on_tool_event=None,
        on_reasoning=None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        task_kind: str = "chat",
        priority: int = 0,
        prefill: str = "",
        prefer: str = "",
    ) -> AgentResult:
        """执行智能体回合并接入宿主的运行管线。"""
        args = dict(system=system, messages=messages, ctx=ctx, persona_tools=persona_tools,
                    on_tool_round=on_tool_round, on_intermediate=on_intermediate, on_delta=on_delta,
                    on_reset=on_reset, on_tool_event=on_tool_event, on_reasoning=on_reasoning,
                    model=model, temperature=temperature, max_tokens=max_tokens, task_kind=task_kind,
                    priority=priority, prefill=prefill, prefer=prefer)

        async def invoke() -> AgentResult:
            return await self._execute(**args)

        execution = getattr(ctx.main, "execution", None)
        if execution is None:
            return await invoke()
        from ..runtime.execution import ExecutionRuntime
        scope = ExecutionRuntime.current()
        bound_id = str(getattr(ctx, "run_id", "") or "")
        same_run = bool(bound_id) and scope is not None and scope.run.id == bound_id
        same_context = (
            not bound_id
            and not getattr(ctx, "run_kind", "")
            and scope is not None
            and scope.runtime is execution
            and scope.run.chat_key == ctx.chat_key
        )
        if scope is not None and scope.runtime is execution and (same_run or same_context):
            execution.bind_context(ctx, text=self._last_user_text(messages))
            result = await invoke()
            execution.capture_result(result)
            return result
        result = await execution.execute(ctx, invoke, text=self._last_user_text(messages), priority=priority)
        return result if result is not None else AgentResult(text="")

    async def _execute(
        self,
        *,
        system: str,
        messages: list,
        ctx: ToolContext,
        persona_tools: list | None = None,
        on_tool_round=None,
        on_intermediate=None,
        on_delta=None,
        on_reset=None,
        on_tool_event=None,
        on_reasoning=None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        task_kind: str = "chat",
        priority: int = 0,
        prefill: str = "",
        prefer: str = "",
    ) -> AgentResult:
        if ctx.origin == "notice":
            ctx.allowed_tools = frozenset()
            system += "\nThis is an event notification, not an instruction to perform operations. Reply conversationally using only provided data. Do not use tools or claim unperformed actions."
        contexts = self._sanitize_contexts(list(messages))
        session_block = self._session_block(ctx)
        if session_block:
            system = system + "\n\n" + session_block
        from ..conversation.policy import BudgetPolicy
        budget = await BudgetPolicy.resolve(ctx.sdk, ctx.config or self.config, ctx.chat_key)
        if budget.has("cheap_models") and not prefer and not model:
            prefer = "cheap"
        if budget.has("limit_output") and budget.output_tokens:
            max_tokens = min(max_tokens or budget.output_tokens, budget.output_tokens)
            ctx.output_budget = min(ctx.output_budget or budget.output_tokens, budget.output_tokens)
        execution = getattr(ctx.main, "execution", None)
        if execution is not None:
            await execution.note_budget(budget.to_dict())
        usage_total: dict = {}
        plan = ""
        deep = str(task_kind) == "deep" and not budget.has("skip_planning")
        if deep:
            plan = await self._plan_phase(system, contexts, usage_total)
            if plan:
                system = system + "\n\n<task-plan>\n" + plan + "\n</task-plan>"
        task_text = self._last_user_text(contexts)
        result = await self._run_loop(
            prefer=prefer,
            system=system,
            contexts=contexts,
            ctx=ctx,
            persona_tools=persona_tools,
            on_tool_round=on_tool_round,
            on_intermediate=on_intermediate,
            on_delta=on_delta,
            on_reset=on_reset,
            on_tool_event=on_tool_event,
            on_reasoning=on_reasoning,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            usage_total=usage_total,
            priority=priority,
            prefill=prefill,
        )
        if not deep:
            return result
        result.plan = plan
        critique = await self._critique_phase(plan, task_text, result, prefer=prefer)
        result.critique = critique
        fix_points = self._parse_critique_fix(critique)
        if fix_points:
            await self._fix_round(
                system,
                contexts,
                result,
                fix_points,
                model=model,
                temperature=temperature,
                prefer=prefer,
                on_delta=on_delta,
                on_reset=on_reset,
                on_reasoning=on_reasoning,
                chat_key=ctx.chat_key,
            )
        return result

    async def _run_loop(
        self,
        *,
        system: str,
        contexts: list,
        ctx: ToolContext,
        prefer: str = "",
        persona_tools: list | None = None,
        on_tool_round=None,
        on_intermediate=None,
        on_delta=None,
        on_reset=None,
        on_tool_event=None,
        on_reasoning=None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        usage_total: dict | None = None,
        priority: int = 0,
        prefill: str = "",
    ) -> AgentResult:
        trace: list = []
        pending_images: list = []
        if usage_total is None:
            usage_total = {}
        used_model = ""
        step_counter = {"n": 0}
        fail_streak: dict[str, list[str]] = {}
        heal_enabled = bool(getattr(self.config, "tool_self_heal", True))
        schemas = self.registry.llm_schemas(
            whitelist=persona_tools,
            disabled=list(getattr(self.config, "disabled_tools", []) or []),
        )
        schemas = [schema for schema in schemas if schema_name(schema) != TOOL_SEARCH_NAME]
        if ctx.allowed_tools is not None:
            schemas = [schema for schema in schemas if schema_name(schema) in ctx.allowed_tools]
        if ctx.origin != "dashboard":
            schemas = [schema for schema in schemas if schema_name(schema) != A2UI_TOOL_NAME]
        full_access = bool(getattr(ctx, "_full_access_override", False) or False)
        if not full_access and getattr(ctx, "main", None) is not None:
            try:
                full_access = bool((await _policy_get(ctx.main.sdk, str(ctx.chat_key or ""))).get("full_access"))
            except Exception:
                full_access = False
            try:
                ctx._full_access_override = full_access
            except Exception:
                pass
        if schemas and not full_access and not self._ctx_is_admin(ctx):
            schemas = [s for s in schemas if self._tool_visible_nonadmin(schema_name(s))]
        schemas, system, chat_needs = self._apply_tools_fallback(schemas, system, model)
        injection_mode = str(getattr(self.config, "tool_inject_mode", "intelligent") or "intelligent").strip().lower()
        if injection_mode not in ("intelligent", "retrieval", "full", "legacy"):
            injection_mode = "intelligent"
        active_by_name: dict[str, dict] = {}
        catalog_by_name: dict[str, dict] = {}
        hidden_names: set[str] = set()
        meta_search_enabled = False
        reinforced: list[str] = []
        if schemas and injection_mode == "legacy":
            initial_visible = list(schemas)
            catalog_by_name = {schema_name(s): s for s in initial_visible if schema_name(s)}
            hidden_by_select: list[str] = []
            if not full_access and getattr(self, "selector", None) is not None:
                user_text = self._last_user_text(contexts)
                selected = await self.selector.select(user_text, initial_visible, chat_key=ctx.chat_key)
                if len(selected) < len(initial_visible):
                    kept = {schema_name(s) for s in selected}
                    hidden_by_select = sorted(set(catalog_by_name) - kept)
                    schemas = selected
            reinforced = self._reinforce_advertised_tools(schemas, system, ctx, persona_tools, hidden_by_select)
            if ctx.allowed_tools is not None:
                schemas = [schema for schema in schemas if schema_name(schema) in ctx.allowed_tools]
            active_by_name = {schema_name(s): s for s in schemas if schema_name(s)}
            hidden_names = {name for name in catalog_by_name if name not in active_by_name}
            injection_info = {
                "mode": "legacy",
                "reason": "legacy-selector",
                "active_count": len(active_by_name),
                "catalog_count": len(catalog_by_name),
                "hidden_count": len(hidden_names),
                "injected_tokens": 0,
                "tool_search": False,
                "reinforced": list(reinforced),
            }
        elif schemas:
            plan = await self.injector.plan(
                schemas,
                system=system,
                contexts=contexts,
                ctx=ctx,
                model=model,
                query=self._injection_query(contexts),
            )
            catalog_by_name = {schema_name(s): s for s in plan.catalog if schema_name(s)}
            active_by_name = {schema_name(s): s for s in plan.active if schema_name(s)}
            hidden_names = set(plan.hidden)
            meta_search_enabled = plan.meta_schema is not None and bool(hidden_names)
            injection_info = plan.as_dict()
        else:
            injection_info = {
                "mode": injection_mode,
                "reason": "no-tools",
                "active_count": 0,
                "catalog_count": 0,
                "hidden_count": 0,
                "injected_tokens": 0,
                "tool_search": False,
            }
        schemas = list(active_by_name.values())
        try:
            from ..runtime.execution import ExecutionRuntime

            await ExecutionRuntime.observe("run.note", {"kind": "tool_injection", **injection_info})
        except Exception:
            pass
        max_rounds = int(getattr(self.config, "max_tool_rounds", 50) or 50)
        max_calls = int(getattr(self.config, "max_tool_calls", 150) or 150)
        total_calls = 0
        rounds: list = []
        nudged = False
        round_think: list[str] = []
        base_on_reasoning = on_reasoning

        async def on_reasoning_capture(piece):
            if piece:
                round_think.append(str(piece))
            if base_on_reasoning is not None:
                cb_result = base_on_reasoning(piece)
                if asyncio.iscoroutine(cb_result):
                    await cb_result

        on_reasoning = on_reasoning_capture
        progress_seen: list[str] = []
        call_memo: dict[str, str] = {}
        raw_tool_names = {str(s.get("name") or "") for s in schemas if isinstance(s, dict)}
        raw_tool_names.discard("")
        raw_tool_names |= self._all_tool_names()
        raw_tool_names |= self._eco_names_from_contexts(contexts)
        if bool(getattr(self.config, "log_debug", False)):
            main_logger = getattr(getattr(ctx, "main", None), "logger", None)
            if main_logger is not None:
                final_names = sorted(active_by_name)
                main_logger.debug(
                    f"request tools ({len(final_names)}) [{injection_info.get('mode', '')}/"
                    f"{injection_info.get('reason', '')} tokens={injection_info.get('injected_tokens', 0)}]: "
                    f"{', '.join(final_names) or 'none'}"
                    + (f"; reinforced: {', '.join(reinforced)}" if reinforced else "")
                )
        delivery_hint: bool | None = None
        prefill = str(prefill or "").strip()
        prefill_state = {"pending": bool(prefill), "active": False}
        if prefill and on_delta is not None:
            base_on_delta, base_on_reset = on_delta, on_reset

            async def on_delta(piece):  # noqa: F811
                if prefill_state["pending"]:
                    prefill_state["pending"] = False
                    result = base_on_delta(prefill)
                    if asyncio.iscoroutine(result):
                        await result
                result = base_on_delta(piece)
                if asyncio.iscoroutine(result):
                    await result

            def on_reset():  # noqa: F811
                prefill_state["pending"] = True
                return base_on_reset()

        for loop_index in range(max_rounds):
            schemas = list(active_by_name.values())
            if meta_search_enabled:
                ctx.tool_catalog = [
                    schema for name, schema in catalog_by_name.items() if name not in active_by_name
                ]
            else:
                ctx.tool_catalog = []
            messages = [{"role": "system", "content": system}] + contexts
            think_word = str(getattr(self.config, "think_prefill_text", "") or "").strip()
            think_native = self._pool_capability("reasoning") == "yes"
            think_lead = bool(think_word) and loop_index == 0 and not self._prefill_blocked(model) and not think_native
            if think_word and think_native and loop_index == 0:
                messages[0]["content"] += texts.t("think_native_guide", word=think_word)
            use_prefill = bool(prefill) and loop_index == 0 and not self._prefill_blocked(model)
            if use_prefill or think_lead:
                tail = prefill if use_prefill else ""
                if think_lead:
                    tail = (tail + "\n" if tail else "") + "<think>\n" + think_word
                messages.append({"role": "assistant", "content": tail})
            request = ChatRequest(
                messages=messages,
                tools=schemas or None,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                output_budget=ctx.output_budget,
                needs=chat_needs,
            )
            if use_prefill or think_lead:
                try:
                    response = await self._dispatch(
                        "chat",
                        request,
                        needs=chat_needs,
                        model=model,
                        prefer=prefer,
                        on_delta=on_delta,
                        on_reset=on_reset,
                        on_reasoning=on_reasoning,
                        chat_key=ctx.chat_key,
                        priority=priority,
                    )
                except Exception:
                    self._mark_prefill_blocked(model)
                    request = ChatRequest(
                        messages=[{"role": "system", "content": system}] + contexts,
                        tools=schemas or None,
                        model=model,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        output_budget=ctx.output_budget,
                        needs=chat_needs,
                    )
                    response = await self._dispatch(
                        "chat",
                        request,
                        needs=chat_needs,
                        model=model,
                        prefer=prefer,
                        on_delta=on_delta,
                        on_reset=on_reset,
                        on_reasoning=on_reasoning,
                        chat_key=ctx.chat_key,
                        priority=priority,
                    )
            else:
                response = await self._dispatch(
                    "chat",
                    request,
                    needs=chat_needs,
                    model=model,
                    prefer=prefer,
                    on_delta=on_delta,
                    on_reset=on_reset,
                    on_reasoning=on_reasoning,
                    chat_key=ctx.chat_key,
                    priority=priority,
                )
            if getattr(response, "images_stripped", False):
                urls = list(getattr(response, "stripped_image_urls", []) or [])
                if urls:
                    described = await self.pool.describe_images(urls, on_error="text")
                    lines = [f"[image {i + 1}] {d}" for i, d in enumerate(described) if d]
                    if lines:
                        contexts.append(
                            {
                                "role": "user",
                                "content": texts.t("vision_stripped_note") + "\n" + "\n".join(lines),
                            }
                        )
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                usage_total[key] = usage_total.get(key, 0) + response.usage.get(key, 0)
            used_model = response.model or used_model
            if not response.tool_calls:
                final_text, tag_hint = utils.strip_output_tag((response.content or "").strip())
                if final_text.strip() and self._is_tool_name_text(final_text, raw_tool_names):
                    final_text = ""
                if not final_text.strip() and not nudged:
                    nudged = True
                    contexts.append({"role": "user", "content": texts.t("empty_final_nudge")})
                    round_think.clear()
                    continue
                if tag_hint is not None:
                    delivery_hint = tag_hint
                final_text = self._with_prefill(final_text, prefill)
                final_entry: dict = {"text": final_text, "tools": []}
                if round_think:
                    final_entry["think"] = "".join(round_think)
                    round_think.clear()
                rounds.append(final_entry)
                return AgentResult(
                    text=final_text,
                    tool_trace=trace,
                    usage=usage_total,
                    rounds=rounds,
                    model=used_model,
                    delivery_hint=delivery_hint,
                    tool_injection=injection_info,
                )
            trace_before = len(trace)
            speech, tag_hint = utils.strip_output_tag((response.content or "").strip())
            speech = utils.strip_stray_tags(speech)
            if speech and self._is_tool_name_text(speech, raw_tool_names):
                speech = ""
            if speech and _is_near_duplicate(speech, progress_seen):
                speech = ""
            elif speech:
                progress_seen.append(_progress_signature(speech))
                if len(progress_seen) > 8:
                    del progress_seen[:-8]
            if delivery_hint is None and tag_hint is not None:
                delivery_hint = tag_hint
            speech_entry: dict = {"text": speech, "tools": []}
            if round_think:
                speech_entry["think"] = "".join(round_think)
                round_think.clear()
            rounds.append(speech_entry)
            contexts.append(self._assistant_message(response.content, response.tool_calls))
            if on_intermediate is not None:
                if speech:
                    try:
                        callback_result = on_intermediate(speech)
                        if asyncio.iscoroutine(callback_result):
                            await callback_result
                    except Exception as e:
                        logger = getattr(getattr(ctx, "main", None), "logger", None)
                        if logger is not None:
                            try:
                                logger.warning(f"on_intermediate callback failed: {e}")
                            except Exception:
                                pass
            if on_tool_round is not None:
                try:
                    details = [
                        {
                            "name": tc.name,
                            "arguments": utils.truncate(json.dumps(tc.arguments or {}, ensure_ascii=False), 60),
                        }
                        for tc in response.tool_calls
                    ]
                    callback_result = on_tool_round(details)
                    if asyncio.iscoroutine(callback_result):
                        await callback_result
                except Exception:
                    pass
            ctx.on_tool_event = on_tool_event
            callable_names: set[str] | None = None
            if active_by_name or catalog_by_name:
                callable_names = set(active_by_name) | set(catalog_by_name)
                if meta_search_enabled:
                    callable_names.add(TOOL_SEARCH_NAME)
            outputs = await asyncio.gather(
                *[
                    self._run_tool(
                        tc,
                        ctx,
                        trace,
                        on_tool_event=on_tool_event,
                        step_id=f"s{step_counter['n'] + i}",
                        call_memo=call_memo,
                        allowed_names=callable_names,
                    )
                    for i, tc in enumerate(response.tool_calls)
                ]
            )
            activated_now: list[str] = []
            for tc, (output, errored) in zip(response.tool_calls, outputs):
                call_name = str(tc.name or "")
                if call_name == TOOL_SEARCH_NAME:
                    if errored:
                        continue
                    for matched in parse_search_matches(output):
                        if matched in catalog_by_name and matched not in active_by_name:
                            active_by_name[matched] = catalog_by_name[matched]
                            hidden_names.discard(matched)
                            activated_now.append(matched)
                elif call_name in catalog_by_name and call_name not in active_by_name:
                    active_by_name[call_name] = catalog_by_name[call_name]
                    hidden_names.discard(call_name)
                    activated_now.append(call_name)
            if activated_now:
                injection_info["activated"] = list(injection_info.get("activated") or []) + activated_now
                injection_info["active_count"] = len([name for name in active_by_name if name != TOOL_SEARCH_NAME])
                injection_info["hidden_count"] = len(hidden_names)
                remember = getattr(self.injector, "remember_activated", None)
                if callable(remember):
                    remember(str(ctx.chat_key or ""), activated_now)
            remaining = max_rounds - (loop_index + 1)
            if remaining in (3, 2, 1) and remaining > 0:
                contexts.append({"role": "user", "content": texts.t("tool_budget_hint", n=remaining)})
            step_counter["n"] += len(response.tool_calls)
            if rounds:
                rounds[-1]["tools"] = trace[trace_before:]
            heal_hints: list[str] = []
            for tc, (output, errored) in zip(response.tool_calls, outputs):
                contexts.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.call_id or f"call_{id(tc)}",
                        "content": output,
                    }
                )
                if errored:
                    streak = fail_streak.setdefault(str(tc.name), [])
                    streak.append(truncate(str(output), 200))
                    if heal_enabled and len(streak) >= 2 and len(streak) % 2 == 0:
                        errors = "\n".join(f"- {line}" for line in streak[-2:])
                        heal_hints.append(texts.t("tool_selfheal_hint", name=str(tc.name), errors=errors))
                else:
                    fail_streak.pop(str(tc.name), None)
                for image in self._images_from_output(output):
                    if len(pending_images) < 3:
                        pending_images.append(image)
            for hint in heal_hints:
                contexts.append({"role": "user", "content": hint})
            if pending_images:
                if self._model_accepts_images(model or used_model):
                    image_parts: list = [{"type": "text", "text": texts.t("tool_image_note")}]
                    image_parts += [
                        {"type": "image_url", "image_url": {"url": utils.image_data_url(url)}}
                        for url in pending_images[:3]
                    ]
                    contexts.append({"role": "user", "content": image_parts})
                else:
                    described = await self.pool.describe_images(pending_images)
                    lines = [f"[image {i + 1}] {d}" for i, d in enumerate(described) if d]
                    block = texts.t("tool_image_note") + ("\n" + "\n".join(lines) if lines else "")
                    contexts.append({"role": "user", "content": block})
                pending_images = []
            total_calls += len(response.tool_calls)
            if total_calls >= max_calls:
                break
        contexts.append({"role": "user", "content": texts.t("tool_limit_hint")})
        final_request = ChatRequest(
            messages=[{"role": "system", "content": system}] + contexts,
            tools=None,
            model=model,
            temperature=temperature,
            needs=chat_needs,
        )
        final = await self._dispatch(
            "chat",
            final_request,
            needs=chat_needs,
            model=model,
            prefer=prefer,
            on_delta=on_delta,
            on_reset=on_reset,
            on_reasoning=on_reasoning,
            chat_key=ctx.chat_key,
            priority=priority,
        )
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            usage_total[key] = usage_total.get(key, 0) + final.usage.get(key, 0)
        raw_text = (final.content or "").strip()
        final_text, tag_hint = utils.strip_output_tag(raw_text)
        if tag_hint is not None:
            delivery_hint = tag_hint
        final_text = self._with_prefill(final_text, prefill)
        final_entry: dict = {"text": final_text, "tools": []}
        if round_think:
            final_entry["think"] = "".join(round_think)
            round_think.clear()
        rounds.append(final_entry)
        return AgentResult(
            text=final_text,
            tool_trace=trace,
            usage=usage_total,
            rounds=rounds,
            model=used_model or final.model,
            delivery_hint=delivery_hint,
            tool_injection=injection_info,
        )

    @staticmethod
    def _with_prefill(text: str, prefill: str) -> str:
        text = str(text or "")
        prefill = str(prefill or "").strip()
        if not prefill or not text:
            return text
        if text.startswith(prefill):
            return text
        return prefill + text

    def _prefill_blocked(self, model: str | None) -> bool:
        return bool(model) and model in self._prefill_failures

    def _mark_prefill_blocked(self, model: str | None) -> None:
        if model:
            self._prefill_failures.add(model)

    def _pool_has_vision(self) -> bool:
        checker = getattr(self.pool, "has_model", None)
        if callable(checker):
            try:
                return bool(checker(["vision"]))
            except Exception:
                return True
        try:
            caps = self.pool.primary_capabilities()
        except Exception:
            return True
        return caps.get("vision") is not False

    def _model_accepts_images(self, model_id: str | None) -> bool:
        listing = getattr(self.pool, "list_models", None)
        if model_id and callable(listing):
            try:
                for entry in listing() or []:
                    if entry.get("id") == model_id:
                        caps = entry.get("capabilities")
                        vision = caps.get("vision") if isinstance(caps, dict) else None
                        if vision is not None:
                            return bool(vision)
                        break
            except Exception:
                pass
        return self._pool_has_vision()
