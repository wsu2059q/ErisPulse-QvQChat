"""消息入口：会话让渡。"""

from __future__ import annotations

import asyncio
import base64
from dataclasses import replace
import json
import mimetypes
import random
import re
import time
import traceback
from pathlib import Path

from ..host import ChatHost
from ...shared import texts, utils
from ...agent.tools import ToolContext
from ...core.constants import CONFIRM_NO_WORDS
from ...conversation import handover
from ...conversation import media as media_mod
from ...conversation.policy import apply_priority, get_policy, listen_allowed, session_limit_of, turn_input_limit_of
from ...conversation.service import DASHBOARD_PLATFORM, make_chat_key, parse_chat_key, strip_isolation
from ...runtime.live import bind as live_bind
from ...shared.utils import strip_stray_tags
from ...conversation.delivery import strip_output_tag
from ...engine import tokens
from ...engine.base import ChatRequest, TaskSpec
from ..recovery import INFLIGHT_KEY_PREFIX, RecoveryMixin
from .common import (
    CONFIRM_WORDS,
    _THINK_RE,
    _STOP_PHRASE_RE,
    _HANDOVER_EXIT_RE,
    _HANDOVER_EXIT_PHRASE_RE,
    _HANDOVER_ABORT_DROOL,
    _HANDOVER_ABORT_TIMEOUT,
    _HandoverAbort,
    _is_stop_phrase,
    _noop,
    _json_line_of,
    TRIGGER_RANK,
    _num_or_none,
    _int_or_none,
    DUP_DELIVERY_WINDOW,
    RATE_WINDOW_CAP,
    is_self_event,
    INTERRUPT_URGE_WORDS,
    RECALL_WORDS,
    detect_interrupt,
    debounce_window,
    _RECENT_MSGS,
    _dup_recent,
    _BOTS_CACHE,
    _cached_platform_bots,
    _account_suffix_for,
    _seed_text_fingerprint,
    _seed_dedupe,
)


class HandoverMixin(ChatHost):
    async def _handover_state(self, chat_key: str) -> dict | None:
        cache = self.rt.handover_cache
        now = time.time()
        hit = cache.get(chat_key)
        if hit and now - hit[0] < 5.0:
            return hit[1]
        state = await handover.get_state(self.sdk, chat_key)
        cache[chat_key] = (now, state)
        return state

    def _handover_state_invalidate(self, chat_key: str) -> None:
        self.rt.handover_cache.pop(chat_key, None)

    async def _end_handover(self, chat_key: str, state: dict) -> None:
        await handover.stop(self.sdk, chat_key)
        self._handover_state_invalidate(chat_key)
        note = texts.t(
            "handover_note",
            setup=str(state.get("setup") or "-"),
            turns=int(state.get("turns") or 0),
        )
        try:
            await self.sessions.append(chat_key, "user", note)
        except Exception as e:
            self.logger.warning(f"handover note append failed: {e}")
        if int(state.get("turns") or 0) >= 1 and str(state.get("sub_key") or ""):
            self.spawn(self._summarize_handover(chat_key, state))

    async def _summarize_handover(self, chat_key: str, state: dict) -> None:
        sub_key = str(state.get("sub_key") or "")
        pool = getattr(self, "pool", None)
        blocked = getattr(pool, "background_blocked", None)
        if pool is None or not callable(getattr(pool, "dispatch", None)) or (callable(blocked) and blocked()):
            return
        try:
            transcript = handover.transcript_of(await self.sessions.get_contexts(sub_key))
        except Exception:
            transcript = ""
        if not transcript.strip():
            return
        try:
            async def invoke():
                return await asyncio.wait_for(
                    pool.dispatch(
                        TaskSpec(kind="compact", prefer="cheap", priority=8, chat_key=sub_key),
                        ChatRequest(
                            messages=[
                                {"role": "user", "content": texts.t("handover_summary_prompt", transcript=transcript)}
                            ]
                        ),
                    ),
                    timeout=60.0,
                )

            execution = getattr(self, "execution", None)
            if execution is not None:
                response = await execution.run_auxiliary(
                    invoke,
                    origin="task",
                    kind="handover_summary",
                    chat_key=chat_key,
                    text="会话让渡剧情摘要",
                )
            else:
                response = await invoke()
            summary = strip_stray_tags(str(getattr(response, "text", "") or "").strip())
            if not summary:
                return
            await self.sessions.append(
                chat_key,
                "user",
                texts.t("handover_summary_note", summary=utils.truncate(summary, 500)),
            )
        except Exception as e:
            self.logger.debug(f"handover summary failed: {e}")

    async def _handover_partial_save(self, sub_key: str, live) -> None:
        if live is None:
            return
        partial, partial_trace, partial_rounds = live.partial_record()
        if partial:
            await self.sessions.append(sub_key, "assistant", partial, trace=partial_trace, rounds=partial_rounds)
        live.reply = partial or None
        live.status = "done"
        live.publish("done", {"reply": partial, "session": sub_key})
        live.publish("end", {"status": live.status})

    async def _guarded_run(self, coro, *, timeout: float, think_cap: int, box: dict):
        task = asyncio.ensure_future(coro)

        async def _sentinel():
            deadline = time.time() + timeout if timeout and timeout > 0 else None
            while not task.done():
                if think_cap and think_cap > 0 and int(box.get("think_chars", 0)) > int(think_cap):
                    box["reason"] = _HANDOVER_ABORT_DROOL
                    task.cancel()
                    return
                if deadline and time.time() > deadline:
                    box["reason"] = _HANDOVER_ABORT_TIMEOUT
                    task.cancel()
                    return
                await asyncio.sleep(1.0)

        sentinel = asyncio.ensure_future(_sentinel())
        try:
            return await task
        except asyncio.CancelledError:
            reason = box.get("reason")
            if reason:
                raise _HandoverAbort(str(reason)) from None
            task.cancel()
            raise
        finally:
            sentinel.cancel()

    async def _process_handover(
        self,
        event,
        chat_key: str,
        state: dict,
        ctx,
        labeled: str,
        sender_id: str,
        origin: str,
        live=None,
        on_delta=None,
        on_reset=None,
        on_tool_event=None,
        on_reasoning=None,
    ) -> None:
        sub_key = str(state.get("sub_key") or "")
        from ...runtime.execution import ExecutionRuntime

        execution = getattr(self, "execution", None)
        scope = ExecutionRuntime.current()
        same_runtime = execution is not None and scope is not None and scope.runtime is execution
        branch_ctx = replace(
            ctx,
            origin="handover",
            run_kind="handover",
            run_chat_key=sub_key,
            parent_chat_key="",
            parent_run_id=scope.run.id if same_runtime else str(getattr(ctx, "run_id", "") or ""),
            root_run_id=scope.root_id if same_runtime else str(getattr(ctx, "root_run_id", "") or ""),
            run_id="",
        )

        async def invoke() -> None:
            await self._process_handover_body(
                event,
                chat_key,
                state,
                branch_ctx,
                labeled,
                sender_id,
                origin,
                live=live,
                on_delta=on_delta,
                on_reset=on_reset,
                on_tool_event=on_tool_event,
                on_reasoning=on_reasoning,
            )

        if execution is None:
            await invoke()
            return
        await execution.execute(branch_ctx, invoke, text=labeled)

    async def _process_handover_body(
        self,
        event,
        chat_key: str,
        state: dict,
        ctx,
        labeled: str,
        sender_id: str,
        origin: str,
        live=None,
        on_delta=None,
        on_reset=None,
        on_tool_event=None,
        on_reasoning=None,
    ) -> None:
        sub_key = str(state.get("sub_key") or "")
        if not sub_key:
            await self._end_handover(chat_key, state)
            return
        await self.sdk.storage.aset(
            INFLIGHT_KEY_PREFIX + chat_key,
            {"text": labeled, "origin": origin, "ts": time.time()},
        )
        try:
            await self.sessions.append(sub_key, "user", labeled)
            contexts = await self.sessions.get_contexts(sub_key)
            model = str(state.get("model") or "") or str(getattr(self.cfg, "handover_model", "") or "") or None
            _turn_timeout = float(getattr(self.cfg, "handover_turn_timeout", 180.0) or 0)
            if _turn_timeout <= 0:
                _turn_timeout = float(getattr(self.cfg, "turn_timeout", 0) or 0)
            think_cap = int(getattr(self.cfg, "handover_think_cap", 24000) or 0)
            think_box: dict = {"think_chars": 0}
            orig_reasoning = on_reasoning

            def counting_reasoning(piece):
                think_box["think_chars"] += len(str(piece or ""))
                return orig_reasoning(piece) if orig_reasoning is not None else None

            try:
                run_coro = self.runner.run(
                    system=str(state.get("role_prompt") or ""),
                    messages=contexts,
                    ctx=ctx,
                    persona_tools=[],
                    model=model,
                    on_delta=on_delta,
                    on_reset=on_reset,
                    on_tool_event=on_tool_event,
                    on_reasoning=counting_reasoning,
                    priority=apply_priority(await get_policy(self.sdk, chat_key), 6 if origin == "plugin" else 0),
                )
                result = await self._guarded_run(
                    run_coro,
                    timeout=_turn_timeout,
                    think_cap=think_cap,
                    box=think_box,
                )
            except _HandoverAbort as abort:
                await self._handover_partial_save(sub_key, live)
                if abort.reason == _HANDOVER_ABORT_DROOL:
                    self.logger.warning(
                        f"handover turn aborted: reasoning exceeded {think_cap} chars ({chat_key}), ending handover"
                    )
                    cur = await handover.get_state(self.sdk, chat_key)
                    if cur is not None:
                        await self._end_handover(chat_key, cur)
                    try:
                        await event.reply(texts.t("handover_drool_stopped", cap=think_cap))
                    except Exception as inner:
                        self.logger.debug(f"handover drool notice failed: {inner}")
                else:
                    self.logger.warning(f"handover turn timeout after {_turn_timeout}s ({chat_key})")
                    try:
                        await event.reply(texts.t("run_timeout", seconds=int(_turn_timeout)))
                    except Exception as inner:
                        self.logger.debug(f"handover timeout notice failed: {inner}")
                return
            except asyncio.CancelledError:
                await self._handover_partial_save(sub_key, live)
                raise
            except Exception as e:
                await self._handover_partial_save(sub_key, live)
                self.logger.warning(f"handover turn failed: {e}")
                try:
                    await event.reply(texts.t("run_failed", error=utils.truncate(str(e), 200)))
                except Exception as inner:
                    self.logger.debug(f"handover failure notice failed: {inner}")
                return
            reply, _force = strip_output_tag(result.text.strip())
            reply = strip_stray_tags(reply)
            try:
                reply = utils.strip_fake_media_prefix(utils.strip_fake_media_claims(reply))
            except Exception as e:
                self.logger.debug(f"fake media strip failed: {e}")
            ended = bool(_HANDOVER_EXIT_RE.search(utils.marker_normalized(reply)))
            if ended:
                reply = utils.sub_marker_pattern(_HANDOVER_EXIT_RE, reply).strip()
            skip = utils.is_skip_reply(reply)
            if not skip and reply.strip():
                await self.sessions.append(sub_key, "assistant", reply)
                try:
                    await self.delivery.deliver_reply(event, reply, [], origin=origin)
                    self.rt.last_reply_ts[chat_key] = time.time()
                except Exception as e:
                    self.logger.warning(f"handover reply deliver failed: {e}")
            elif ended:
                pass
            else:
                self.logger.warning(
                    f"handover empty reply (model={getattr(result, 'model', '')}), skipped ({chat_key})"
                )
            usage = getattr(result, "usage", None)
            if usage:
                try:
                    await self.record_usage(chat_key, usage, getattr(result, "model", ""))
                except Exception as e:
                    self.logger.debug(f"handover usage record failed: {e}")
            await handover.touch(self.sdk, state, chat_key)
            self._handover_state_invalidate(chat_key)
            if live is not None:
                live.reply = reply
                live.status = "done"
                live.publish("done", {"reply": reply, "session": chat_key})
                live.publish("end", {"status": live.status})
            new_state = await handover.get_state(self.sdk, chat_key)
            if new_state is not None and (ended or handover.expired_reason(new_state)):
                await self._end_handover(chat_key, new_state)
        finally:
            try:
                await self.sdk.storage.adelete(INFLIGHT_KEY_PREFIX + chat_key)
            except Exception as e:
                self.logger.warning(f"inflight marker delete failed ({chat_key}): {e}")
                try:
                    await self.sdk.storage.adelete(INFLIGHT_KEY_PREFIX + chat_key)
                except Exception as e2:
                    self.logger.error(f"inflight marker delete retry failed ({chat_key}): {e2}")
