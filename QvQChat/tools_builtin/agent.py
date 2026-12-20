from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
import uuid

from ..shared import texts, utils
from ..agent.runner import AgentRunner
from ..agent.tools import Tool, ToolContext, ToolRegistry
from ..runtime.live import bind as live_bind

SUBJOB_PREFIX = "QvQChat:subjob:"
SUBJOB_INDEX_KEY = "QvQChat:subjob_index"
_SUBJOB_SEMAPHORE = asyncio.Semaphore(2)


def _s(**simple) -> dict:
    return simple


def _schema(properties: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": properties, "required": required}


async def spawn_agent(
    ctx: ToolContext, task: str, tools: list[str] | None = None, max_rounds: int = 8, background: bool = False
) -> str:

    if str(ctx.chat_key or "").startswith("sub:"):
        return texts.t("subagent_no_nest")
    main = ctx.main
    if main is None:
        return texts.t("tool_error", name="spawn_agent", error="no main")
    task = str(task or "").strip()
    if not task:
        return texts.t("tool_param_error", name="spawn_agent", error="task is empty")
    sub_key = "sub:" + str(ctx.chat_key) + ":" + uuid.uuid4().hex[:8]
    data = vars(main.cfg).copy()
    data["max_tool_rounds"] = max(1, min(int(max_rounds or 8), 15))
    sub_cfg = SimpleNamespace(**data)
    sub_ctx = ToolContext(
        main=main,
        sdk=ctx.sdk,
        config=sub_cfg,
        chat_key=sub_key,
        session_key=sub_key,
        platform=str(ctx.platform or ""),
        detail_type=str(ctx.detail_type or "private"),
        target_id=str(ctx.target_id or ""),
        user_id=ctx.user_id,
        event=ctx.event,
        origin=ctx.origin,
        confirmer=None if background else ctx.confirmer,
        scene_note=str(getattr(ctx, "scene_note", "") or ""),
        parent_chat_key=str(ctx.chat_key or ""),
        parent_run_id=ctx.run_id,
        root_run_id=ctx.root_run_id,
        self_id=str(getattr(ctx, "self_id", "") or ""),
        ui_surfaces=[] if background else getattr(ctx, "ui_surfaces", []),
    )
    sub_ctx.agent_label = texts.t("subagent_send_header")
    context_block = await _context_block(main, ctx)
    system = texts.t("subagent_system", task=utils.truncate(task, 500))
    if context_block:
        system = system + "\n\n" + context_block
    runner = AgentRunner(main.pool, main.registry, sub_cfg)
    await main.sessions.append(sub_key, "user", task)
    await main.sessions.set_group_name(sub_key, utils.truncate(task, 40))
    outer_hook = getattr(ctx, "on_tool_event", None)

    def sub_hook(evt):
        if outer_hook is None or not isinstance(evt, dict):
            return None
        payload = dict(evt)
        payload["agent"] = "sub"
        payload["step_id"] = "sub:" + str(evt.get("step_id") or "")
        payload["span_id"] = sub_key + ":" + str(evt.get("step_id") or "")
        payload["run_id"] = sub_ctx.run_id
        return outer_hook(payload)

    if background:
        await _launch_background(main, sub_key, sub_ctx, system, [str(t) for t in (tools or [])], task)
        return texts.t("subagent_background_started", session=sub_key)

    started = time.monotonic()
    try:
        result = await runner.run(
            system=system,
            messages=[],
            ctx=sub_ctx,
            persona_tools=[str(t) for t in (tools or [])] or None,
            on_tool_event=sub_hook if outer_hook is not None else None,
            priority=6,
        )
    except Exception as e:
        return texts.t("tool_error", name="spawn_agent", error=f"{type(e).__name__}: {e}")
    answer = (result.text or "").strip() or "-"
    await main.sessions.append(sub_key, "assistant", answer, trace=result.tool_trace)
    if isinstance(getattr(result, "usage", None), dict) and result.usage:
        await main.record_usage(sub_key, result.usage, getattr(result, "model", ""), origin="subagent")
    ms = int((time.monotonic() - started) * 1000)
    meta = texts.t("subagent_meta", session=sub_key, tools=len(result.tool_trace), ms=ms)
    return answer + "\n\n" + meta


async def _launch_background(main, sub_key: str, sub_ctx, system: str, tools: list[str], task: str) -> asyncio.Task:
    await _subjob_probe(
        main,
        sub_key,
        {
            "sub_key": sub_key,
            "parent_chat_key": str(getattr(sub_ctx, "parent_chat_key", "") or ""),
            "task": utils.truncate(task, 500),
            "status": "running",
            "started": time.time(),
        },
    )
    spawned = main.spawn(_run_background(main, sub_key, sub_ctx, system, tools, task))
    register_live_subjob(sub_key, spawned)
    try:

        async def _emit_started():
            await main.sdk.lifecycle.emit(
                "qvq.subagent_started",
                {
                    "sub_key": sub_key,
                    "parent_chat_key": str(getattr(sub_ctx, "parent_chat_key", "") or ""),
                    "task": utils.truncate(task, 500),
                    "tools": list(tools or []),
                },
            )

        main.spawn(_emit_started())
    except Exception:
        pass
    live_reg = getattr(main, "live_registry", None)
    if live_reg is not None:
        try:
            live = live_reg.start(sub_key)
            live.agent = "sub"
        except Exception:
            pass
    return spawned


async def _run_background(main, sub_key: str, sub_ctx, system: str, tools: list[str], task: str) -> None:
    if not str(getattr(sub_ctx, "agent_label", "") or ""):
        sub_ctx.agent_label = texts.t("subagent_send_header")
    progress_on = bool(getattr(main.cfg, "subagent_progress_on", False))
    progress_steps = {"n": 0}

    def _emit_progress() -> None:
        if not progress_on:
            return
        progress_steps["n"] += 1
        try:

            async def _emit():
                await main.sdk.lifecycle.emit(
                    "qvq.subagent_progress",
                    {
                        "sub_key": sub_key,
                        "parent_chat_key": str(getattr(sub_ctx, "parent_chat_key", "") or ""),
                        "task": utils.truncate(task, 200),
                        "steps": progress_steps["n"],
                    },
                )

            main.spawn(_emit())
        except Exception:
            pass

    live_reg = getattr(main, "live_registry", None)
    live = live_reg.get(sub_key) if live_reg is not None else None
    if live is None and live_reg is not None:
        try:
            live = live_reg.start(sub_key)
            live.agent = "sub"
        except Exception:
            live = None
    hooks: dict = {}
    if live is not None:
        try:
            on_delta, on_reset, on_tool_event, on_reasoning = live_bind(live)

            def _tool_event_with_progress(evt):
                _emit_progress()
                return on_tool_event(evt)

            hooks = {
                "on_delta": on_delta,
                "on_reset": on_reset,
                "on_tool_event": _tool_event_with_progress,
                "on_reasoning": on_reasoning,
            }
        except Exception:
            hooks = {}
    elif progress_on:

        def _progress_only(evt):
            _emit_progress()
            return None

        hooks = {"on_tool_event": _progress_only}

    def _live_finish() -> None:
        if live is None:
            return
        try:
            live.publish("end", {})
        except Exception:
            pass
        try:
            live_reg.drop(sub_key)
        except Exception:
            pass

    started = time.monotonic()
    try:

        async def _job():
            async with _SUBJOB_SEMAPHORE:
                return await AgentRunner(main.pool, main.registry, sub_ctx.config).run(
                    system=system,
                    messages=[],
                    ctx=sub_ctx,
                    persona_tools=tools or None,
                    priority=6,
                    **hooks,
                )

        timeout = float(getattr(main.cfg, "subjob_timeout", 900) or 0)
        if timeout > 0:
            result = await asyncio.wait_for(_job(), timeout=timeout)
        else:
            result = await _job()
        answer = (result.text or "").strip() or "-"
        await main.sessions.append(sub_key, "assistant", answer, trace=result.tool_trace)
        if isinstance(getattr(result, "usage", None), dict) and result.usage:
            await main.record_usage(sub_key, result.usage, getattr(result, "model", ""), origin="subagent")
        status = "done"
        error = ""
    except asyncio.CancelledError:
        probe = await main.sdk.storage.aget(SUBJOB_PREFIX + sub_key, None)
        if isinstance(probe, dict):
            probe.update({"status": "cancelled", "finished": time.time()})
            await main.sdk.storage.aset(SUBJOB_PREFIX + sub_key, probe)
        parent = str(getattr(sub_ctx, "parent_chat_key", "") or "")
        if parent:
            try:
                await main.sdk.lifecycle.emit(
                    "qvq.subagent_done",
                    {
                        "sub_key": sub_key,
                        "parent_chat_key": parent,
                        "run_id": sub_ctx.run_id,
                        "root_run_id": sub_ctx.root_run_id,
                        "parent_run_id": sub_ctx.parent_run_id,
                        "task": utils.truncate(task, 500),
                        "answer": "",
                        "status": "cancelled",
                        "error": "",
                        "ms": int((time.monotonic() - started) * 1000),
                    },
                )
            except Exception:
                pass
        _live_finish()
        raise
    except (asyncio.TimeoutError, TimeoutError):
        answer = ""
        status = "error"
        error = f"timeout: subjob_timeout={timeout:.0f}s exceeded"
        await main.sessions.append(sub_key, "assistant", f"[error] {error}")
        main.logger.warning(f"background subagent timeout: {error}")
    except Exception as e:
        answer = ""
        status = "error"
        error = f"{type(e).__name__}: {e}"
        await main.sessions.append(sub_key, "assistant", f"[error] {error}")
        main.logger.warning(f"background subagent failed: {error}")
    _live_finish()
    ms = int((time.monotonic() - started) * 1000)
    probe = await main.sdk.storage.aget(SUBJOB_PREFIX + sub_key, None)
    if isinstance(probe, dict):
        probe.update({"status": status, "finished": time.time(), "ms": ms, "error": error if status == "error" else ""})
        await main.sdk.storage.aset(SUBJOB_PREFIX + sub_key, probe)
    parent = str(getattr(sub_ctx, "parent_chat_key", "") or "")
    if not parent:
        return
    try:
        await main.sdk.lifecycle.emit(
            "qvq.subagent_done",
            {
                "sub_key": sub_key,
                "parent_chat_key": parent,
                "run_id": sub_ctx.run_id,
                "root_run_id": sub_ctx.root_run_id,
                "parent_run_id": sub_ctx.parent_run_id,
                "task": utils.truncate(task, 500),
                "answer": answer[:4000],
                "status": status,
                "error": error,
                "ms": ms,
            },
        )
    except Exception as e:
        main.logger.warning(f"subagent_done emit failed: {type(e).__name__}: {e}")


async def _subjob_probe(main, sub_key: str, payload: dict) -> None:
    try:
        await main.sdk.storage.aset(SUBJOB_PREFIX + sub_key, payload)
        index = await main.sdk.storage.aget(SUBJOB_INDEX_KEY, [])
        index = [k for k in (index if isinstance(index, list) else []) if k != sub_key]
        await main.sdk.storage.aset(SUBJOB_INDEX_KEY, (index + [sub_key])[-100:])
    except Exception as e:
        main.logger.debug(f"subjob probe write failed: {type(e).__name__}: {e}")


async def recover_subjobs(main) -> None:
    """启动恢复：上次进程遗留 running 的后台子智能体标记 interrupted（结果已丢失）。"""
    try:
        index = await main.sdk.storage.aget(SUBJOB_INDEX_KEY, [])
    except Exception:
        return
    for sub_key in index if isinstance(index, list) else []:
        probe = await main.sdk.storage.aget(SUBJOB_PREFIX + str(sub_key), None)
        if isinstance(probe, dict) and probe.get("status") == "running":
            probe["status"] = "interrupted"
            probe["finished"] = time.time()
            await main.sdk.storage.aset(SUBJOB_PREFIX + str(sub_key), probe)


_LIVE_SUBJOBS: dict[str, asyncio.Task] = {}


def register_live_subjob(sub_key: str, task: asyncio.Task) -> None:
    _LIVE_SUBJOBS[sub_key] = task


def unregister_live_subjob(sub_key: str) -> None:
    _LIVE_SUBJOBS.pop(sub_key, None)


def cancel_subjob(main, sub_key: str) -> bool:
    """取消后台子智能体：进程内任务 cancel（终态由 _run_background 的"""
    task = _LIVE_SUBJOBS.get(str(sub_key))
    if task is None or task.done():
        return False
    task.cancel()
    return True


async def list_subjobs(main, limit: int = 50) -> list:
    """子智能体任务列表：运行中（进程内注册表）+ 终态（探针，新在前）。"""
    rows: list = []
    listed: set = set()
    for sub_key, task in _LIVE_SUBJOBS.items():
        if task.done():
            continue
        probe = await main.sdk.storage.aget(SUBJOB_PREFIX + str(sub_key), None) or {}
        rows.append(
            {
                "sub_key": str(sub_key),
                "status": "running",
                "task": probe.get("task", ""),
                "parent_chat_key": probe.get("parent_chat_key", ""),
                "started": probe.get("started", 0),
            }
        )
        listed.add(str(sub_key))
    try:
        index = await main.sdk.storage.aget(SUBJOB_INDEX_KEY, [])
    except Exception:
        index = []
    for sub_key in index if isinstance(index, list) else []:
        key = str(sub_key)
        if key in listed:
            continue
        probe = await main.sdk.storage.aget(SUBJOB_PREFIX + key, None)
        if isinstance(probe, dict):
            rows.append(
                {
                    "sub_key": key,
                    "status": str(probe.get("status") or "?"),
                    "task": probe.get("task", ""),
                    "parent_chat_key": probe.get("parent_chat_key", ""),
                    "started": probe.get("started", 0),
                    "finished": probe.get("finished", 0),
                    "ms": probe.get("ms", 0),
                    "error": probe.get("error", ""),
                }
            )
    return rows[: max(1, int(limit))]


async def _context_block(main, ctx) -> str:
    parts: list[str] = []
    scene = str(getattr(ctx, "scene_note", "") or "").strip()
    if scene:
        parts.append("<scene>\n" + scene + "\n</scene>")
    try:
        contexts = await main.sessions.get_contexts(str(getattr(ctx, "chat_key", "") or ""))
    except Exception:
        contexts = []
    lines: list[str] = []
    for message in list(contexts or [])[-5:]:
        if not isinstance(message, dict):
            continue
        role = str(message.get("role") or "")
        content = message.get("content")
        if isinstance(content, list):
            content = " ".join(str(part.get("text") or "") for part in content if isinstance(part, dict))
        text = utils.truncate(str(content or "").strip(), 160)
        if not text:
            continue
        if role == "user":
            sender = str(message.get("sender_name") or message.get("sender_id") or "?")
            lines.append(f"{sender}: {text}")
        elif role == "assistant":
            lines.append(f"[bot]: {text}")
    if lines:
        parts.append("<recent-chat>\n" + "\n".join(lines) + "\n</recent-chat>")
    if not parts:
        return ""
    return (
        "Context you inherit from the main agent (for orientation only — do NOT reply to "
        "the chat directly; your report goes back to the main agent):\n" + "\n".join(parts)
    )


def register(registry: ToolRegistry, main) -> None:
    if not bool(getattr(main.cfg, "multi_agent", True)):
        return
    main.spawn(recover_subjobs(main))
    registry.register(
        Tool(
            name="spawn_agent",
            access="admin",
            description="Spawn a sub-agent with an isolated session/context to explore a task independently and report back its conclusion. Best for long fetch/scrape/research subtasks. Use background=true for slow tasks (long-form writing, batch fetching, multi-step research): it runs unsupervised and its report is automatically delivered back into this chat when done (you keep the conversation free). Before spawning, send the user a short progress line (what you delegated, what happens next). The sub-agent's full process history is kept as its own session (prefix 'sub:') for review.",
            parameters=_schema(
                {
                    "task": _s(type="string", description="Self-contained task description for the sub-agent"),
                    "tools": _s(
                        type="array",
                        items=_s(type="string"),
                        description="Optional tool-name whitelist for the sub-agent",
                    ),
                    "max_rounds": _s(type="integer", description="Max tool rounds for the sub-agent (1-15, default 8)"),
                    "background": _s(
                        type="boolean",
                        description="true = run unsupervised in background and auto-report into this chat when done (max 2 concurrent); false = wait for the result now",
                    ),
                },
                ["task"],
            ),
            handler=spawn_agent,
            danger=False,
        )
    )
