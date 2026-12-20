"""消息入口：回合执行。"""

from __future__ import annotations

import asyncio
import base64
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


class TurnMixin(ChatHost):
    async def _process_locked(self, event, items: list, chat_key: str, origin: str = "chat", side: bool = False) -> None:
        """经统一管线执行平台对话回合。"""
        async def invoke() -> None:
            await TurnMixin._process_locked_body(self, event, items, chat_key, origin, side)
        execution = getattr(self, "execution", None)
        if execution is None:
            await invoke()
            return
        ctx = ToolContext(main=self, sdk=self.sdk, config=self.cfg, chat_key=chat_key, event=event, origin=origin)
        await execution.execute(ctx, invoke, propagate=False)

    async def _process_locked_body(
        self, event, items: list, chat_key: str, origin: str = "chat", side: bool = False
    ) -> None:
        partial_saved = False
        try:
            if not side:
                try:
                    self.delivery.begin_budget(chat_key, float(getattr(self.cfg, "humanize_budget_seconds", 7.0) or 0))
                except Exception:
                    pass
            built = await self._scene_context(event, items, chat_key, origin)
            if built is None:
                return
            ctx, is_group, sender_id, sender_name, scene = built
            labeled, images, combined_text = await self._emit_and_label(
                event, items, chat_key, is_group, sender_id, sender_name
            )
            if await self._over_budget_gate(event, chat_key, sender_id, origin):
                return
            if side:
                live = None
                on_delta = on_reset = on_tool_event = on_reasoning = _noop
                interrupted_note = ""
            else:
                settled = await self._interrupt_settle(chat_key, event, items, labeled)
                if settled is None:
                    return
                live, (on_delta, on_reset, on_tool_event, on_reasoning), interrupted_note = settled
            ho_state = await self._handover_state(chat_key)
            if ho_state is not None:
                if _HANDOVER_EXIT_PHRASE_RE.match(labeled):
                    await self._end_handover(chat_key, ho_state)
                    self.logger.info(f"handover ended by exit phrase ({chat_key})")
                else:
                    reason = handover.expired_reason(ho_state)
                    if reason:
                        await self._end_handover(chat_key, ho_state)
                        self.logger.info(f"handover auto-ended ({reason}) ({chat_key})")
                    else:
                        await self._process_handover(
                            event,
                            chat_key,
                            ho_state,
                            ctx,
                            labeled,
                            sender_id,
                            origin,
                            live=live,
                            on_delta=on_delta,
                            on_reset=on_reset,
                            on_tool_event=on_tool_event,
                            on_reasoning=on_reasoning,
                        )
                        return
            sender_is_bot = bool(items) and all(
                bool(item.get("sender_is_bot")) for item in items if isinstance(item, dict)
            )
            prepared = await self.sessions.prepare(
                chat_key,
                labeled,
                images=images,
                scene=scene,
                seed_provider=lambda: self._seed_history(event, chat_key),
                cross_user_id=("" if is_group else sender_id),
                sender_id=sender_id,
                sender_name=sender_name,
                sender_is_bot=sender_is_bot,
                profile_user=(f"{event.get_platform()}:{sender_id}" if sender_id else ""),
                user_mem_key=(f"usermem:{event.get_platform()}:{sender_id}" if (not is_group and sender_id) else ""),
            )
            system = prepared["system"]
            contexts = prepared["contexts"]
            user_msg = prepared["user_msg"]
            persona = prepared["persona"]
            p_temp = _num_or_none(persona.get("temperature"))
            p_maxtok = _num_or_none(persona.get("max_tokens"))
            await self._maybe_send_opening(event, chat_key, prepared, persona)
            if interrupted_note:
                contexts.append({"role": "user", "content": interrupted_note})
            if side:
                running = getattr(self, "live_registry", None)
                old = running.get(chat_key) if running is not None else None
                task = utils.truncate(str(getattr(old, "prompt", "") or getattr(old, "text", "") or "").strip(), 120)
                if task:
                    contexts.append({"role": "user", "content": texts.t("side_turn_note", task=task)})
            on_tool_round = self._tool_round_noticer(event)
            relay_send, relay_last = self._intermediate_relayer(event)

            if not side:
                await self.sdk.storage.aset(
                    INFLIGHT_KEY_PREFIX + chat_key,
                    {"text": labeled, "origin": origin, "ts": time.time()},
                )
            try:
                try:
                    policy = await get_policy(self.sdk, chat_key)
                    from ...conversation.policy import BudgetPolicy
                    budget = await BudgetPolicy.resolve(self.sdk, self.cfg, chat_key)
                    budget_pref = "cheap" if budget.has("cheap_models") else ""
                    input_cap = turn_input_limit_of(policy, self.cfg)
                    if input_cap > 0 and not self.is_admin(sender_id, "chat", event.get_platform() or ""):
                        used = tokens.count_tokens(system) + tokens.messages_tokens(contexts + [user_msg])
                        if used > input_cap:
                            reply = texts.t("input_too_long", used=used, limit=input_cap)
                            await self.sessions.finalize(
                                chat_key,
                                "",
                                trace=[],
                                rounds=None,
                                usage=None,
                                model="",
                                user_id=sender_id,
                                skip_append=True,
                            )
                            await self.delivery.deliver_reply(event, reply, [], origin=origin)
                            self.logger.info(f"turn input over limit, rejected ({chat_key}): {used}>{input_cap}")
                            return
                    run_coro = self.runner.run(
                        system=system,
                        messages=contexts + [user_msg],
                        ctx=ctx,
                        persona_tools=persona.get("tools"),
                        on_tool_round=on_tool_round,
                        on_intermediate=relay_send,
                        on_delta=on_delta,
                        on_reset=on_reset,
                        on_tool_event=on_tool_event,
                        on_reasoning=on_reasoning,
                        priority=apply_priority(policy, 6 if origin == "plugin" else 0),
                        prefer=budget_pref,
                        prefill=str(persona.get("prefill") or ""),
                        temperature=p_temp,
                        max_tokens=int(p_maxtok) if p_maxtok else None,
                    )
                    _turn_timeout = float(getattr(self.cfg, "turn_timeout", 0) or 0)
                    result = await asyncio.wait_for(run_coro, timeout=_turn_timeout or None)
                except asyncio.CancelledError:
                    if live is not None:
                        partial, partial_trace, partial_rounds = live.partial_record()
                        if partial:
                            await self.sessions.append(
                                chat_key, "assistant", partial, trace=partial_trace, rounds=partial_rounds
                            )
                        live.reply = partial or None
                        live.status = "done"
                        live.publish("done", {"reply": partial, "session": chat_key})
                    raise
                except asyncio.TimeoutError:
                    saved = False
                    if live is not None:
                        partial, partial_trace, partial_rounds = live.partial_record()
                        if partial:
                            await self.sessions.append(
                                chat_key, "assistant", partial, trace=partial_trace, rounds=partial_rounds
                            )
                            saved = True
                        live.reply = partial or None
                        live.status = "done"
                        live.publish("done", {"reply": partial, "session": chat_key})
                    partial_saved = saved
                    self.logger.warning(f"turn timeout after {_turn_timeout}s ({chat_key}), partial saved={saved}")
                    raise
                finally:
                    if live is not None:
                        if live.status == "running":
                            live.status = "done"
                        live.publish("end", {"status": live.status})
                if live is not None:
                    live.reply = result.text.strip()
                    live.status = "done"
                    live.publish("done", {"reply": live.reply, "session": chat_key})
                reply, force_forward = strip_output_tag(result.text.strip())
                reply = strip_stray_tags(reply)
                if force_forward is None:
                    force_forward = getattr(result, "delivery_hint", None)
                if bool(getattr(self.cfg, "humanize_filter_enabled", False)):
                    try:
                        from ...conversation.rhythm import filter_reply

                        reply, action = filter_reply(
                            reply,
                            combined_text,
                            int(getattr(self.cfg, "humanize_filter_max_sentences", 3) or 3),
                        )
                        if action == "parrot":
                            self.logger.info("reply filter: parrot detected, rerolling once")
                            retry = await self.runner.run(
                                system=system,
                                messages=contexts
                                + [user_msg, {"role": "assistant", "content": reply}]
                                + [{"role": "user", "content": texts.t("parrot_retry_note")}],
                                ctx=ctx,
                                persona_tools=persona.get("tools"),
                            )
                            retry_reply, _ = strip_output_tag(retry.text.strip())
                            retry_reply = utils.strip_stray_tags(retry_reply)
                            retry_reply, _2 = filter_reply(
                                retry_reply, "", int(getattr(self.cfg, "humanize_filter_max_sentences", 3) or 3)
                            )
                            if retry_reply.strip():
                                reply = retry_reply.strip()
                                result = retry
                    except Exception as e:
                        self.logger.debug(f"reply filter failed: {e}")
                if bool(getattr(self.cfg, "meta_strip", True)):
                    try:
                        reply = utils.strip_meta_section(reply)
                    except Exception as e:
                        self.logger.debug(f"meta strip failed: {e}")
                try:
                    reply = utils.strip_fake_media_prefix(reply)
                    reply = utils.strip_fake_media_claims(reply)
                except Exception as e:
                    self.logger.debug(f"fake media strip failed: {e}")
                marker_limit = 3
                parts = (
                    media_mod.split_reply(reply, limit=marker_limit)
                    if bool(getattr(self.cfg, "media_markers", True))
                    else [("text", reply)]
                )
                plain_reply = media_mod.text_of(parts)
                duplicate_final = bool(relay_last()) and utils.collapse_spaces(plain_reply or reply) == relay_last()
                skip_reply = utils.is_skip_reply(reply)
                if skip_reply or not reply.strip():
                    if skip_reply:
                        self.logger.info(f"skip reply requested by model ({chat_key})")
                    else:
                        self.logger.warning(
                            f"empty reply after cleanup (model={getattr(result, 'model', '')}, tools={len(result.tool_trace)}), skipped sending ({chat_key})"
                        )
                    await self.sessions.finalize(
                        chat_key,
                        "",
                        trace=result.tool_trace,
                        rounds=getattr(result, "rounds", None),
                        usage=result.usage,
                        model=getattr(result, "model", ""),
                        user_id=sender_id,
                        skip_append=True,
                    )
                    if not side:
                        self._drain_waiting(chat_key)
                    return
                stored_reply = reply
                await self.sessions.finalize(
                    chat_key,
                    stored_reply,
                    trace=result.tool_trace,
                    rounds=getattr(result, "rounds", None),
                    usage=result.usage,
                    model=getattr(result, "model", ""),
                    user_id=sender_id,
                    inject=prepared.get("inject"),
                    inject_parts=prepared.get("inject_parts"),
                )
                try:
                    if not await self.sessions.get_flag(chat_key, "listen_off"):
                        self._emit_bg(
                            "qvq.replied",
                            {"chat_key": chat_key, "reply": stored_reply, "tools": len(result.tool_trace)},
                        )
                except Exception as e:
                    self.logger.debug(f"emit qvq.replied failed: {e}")
                if duplicate_final:
                    self.logger.debug("final reply duplicates last intermediate speech, skipped")
                else:
                    await self.delivery.deliver_reply(
                        event,
                        reply,
                        result.tool_trace,
                        force=force_forward,
                        rounds=getattr(result, "rounds", None),
                        origin=origin,
                    )
                self.rt.last_reply_ts[chat_key] = time.time()
                if not side:
                    self._drain_waiting(chat_key)
            finally:
                if not side:
                    try:
                        await self.sdk.storage.adelete(INFLIGHT_KEY_PREFIX + chat_key)
                    except Exception as e:
                        self.logger.warning(f"inflight marker delete failed ({chat_key}): {e}")
                        try:
                            await self.sdk.storage.adelete(INFLIGHT_KEY_PREFIX + chat_key)
                        except Exception as e2:
                            self.logger.error(f"inflight marker delete retry failed ({chat_key}): {e2}")
        except Exception as e:
            execution = getattr(self, "execution", None)
            if execution is not None:
                execution.fail(e)
            self.logger.warning(f"process failed (origin={origin}): {e}")
            failed_live = locals().get("live")
            if chat_key and not partial_saved and (failed_live is not None or side):
                try:
                    if failed_live is None:
                        await self.sessions.append(
                            chat_key, "assistant", texts.t("turn_aborted_note", error=utils.truncate(str(e), 120))
                        )
                    else:
                        partial, partial_trace, partial_rounds = failed_live.partial_record()
                        if partial or partial_trace:
                            await self.sessions.append(
                                chat_key, "assistant", partial, trace=partial_trace, rounds=partial_rounds
                            )
                        else:
                            await self.sessions.append(
                                chat_key, "assistant", texts.t("turn_aborted_note", error=utils.truncate(str(e), 120))
                            )
                except Exception as save_err:
                    self.logger.debug(f"partial save on failure failed: {save_err}")
            if origin == "plugin" and not bool(getattr(self.cfg, "notify_on_passive_failure", False)):
                return
            try:
                if isinstance(e, asyncio.TimeoutError):
                    await event.reply(
                        texts.t(
                            "run_timeout",
                            seconds=int(float(getattr(self.cfg, "turn_timeout", 0) or 0)),
                        )
                    )
                else:
                    await event.reply(texts.t("run_failed", error=utils.truncate(str(e), 200)))
            except Exception as inner:
                self.logger.debug(f"run_failed notice reply failed: {inner}")

    async def _over_budget_gate(self, event, chat_key: str, sender_id: str, origin: str) -> bool:
        limit = int(getattr(self.cfg, "daily_token_limit", 0) or 0)
        policy = await get_policy(self.sdk, chat_key)
        session_budget = session_limit_of(policy, self.cfg)
        if limit or session_budget:
            usage_today = await self._usage_today()
            used_today = int(usage_today.get("tokens", 0) or 0)
            by_chat_today = usage_today.get("by_chat") or {}
            used_session = int(by_chat_today.get(chat_key, 0) or 0)
            admin = self.is_admin(sender_id, "chat", event.get_platform() or "")
            global_over = limit > 0 and used_today >= limit and not admin
            session_over = session_budget > 0 and used_session >= session_budget and not admin
            from ...conversation.policy import BudgetPolicy
            auto_budget = bool(getattr(self.cfg, "budget_auto_on_limit", False)) and (await BudgetPolicy.resolve(self.sdk, self.cfg, chat_key)).enabled
            if (global_over or session_over) and not auto_budget:
                if origin == "plugin":
                    self.logger.info(f"over token limit, plugin turn skipped ({chat_key})")
                    return True
                notice_key = f"QvQChat:usage:limit_noticed:{time.strftime('%Y-%m-%d')}:{chat_key}"
                if not await self.sdk.storage.aget(notice_key, False):
                    await self.sdk.storage.aset(notice_key, True)
                    if session_over and not global_over:
                        await event.reply(texts.t("session_limit_reached", used=used_session, limit=session_budget))
                    else:
                        await event.reply(texts.t("daily_limit_reached", used=used_today, limit=limit))
                return True
        return False

    async def _interrupt_settle(self, chat_key: str, event, items: list, labeled: str):
        interrupted_note = self.rt.interrupted_notes.pop(chat_key, "") or ""
        live = None
        registry = getattr(self, "live_registry", None)
        if registry is not None:
            old_live = registry.get(chat_key)
            if old_live and old_live.status == "running" and old_live.text.strip():
                mode = str(getattr(self.cfg, "interrupt_mode", "auto") or "auto")
                if mode == "queue":
                    self._enqueue_waiting(chat_key, event, items)
                    return None
                if mode == "auto":
                    decision, _why, line = await self._auto_interrupt_decide(chat_key, old_live, labeled)
                    if not await self._handle_auto_decision(chat_key, event, items, old_live, decision, line, labeled):
                        return None
                    if self.rt.interrupted_notes:
                        interrupted_note = self.rt.interrupted_notes.pop(chat_key, "") or interrupted_note
                else:
                    old_live.cancel()
                    interrupted_note = texts.t(
                        "interrupted_note",
                        content=utils.truncate(old_live.text.strip(), 500),
                    )
            live = registry.start(chat_key)
            live.task = asyncio.current_task()
            live.prompt = labeled
            on_delta, on_reset, on_tool_event, on_reasoning = live_bind(live)
        else:
            on_delta = on_reset = on_tool_event = on_reasoning = None
        return live, (on_delta, on_reset, on_tool_event, on_reasoning), interrupted_note

    def _tool_round_noticer(self, event):
        async def on_tool_round(calls):
            if getattr(self.cfg, "tool_notice_mode", "brief") != "all":
                return
            labels = [
                f"{call['name']}({call['arguments']})" if call["arguments"] else call["name"] for call in calls[:3]
            ]
            suffix = " …" if len(calls) > 3 else ""
            await event.reply(texts.t("processing_notice", tools="、".join(labels) + suffix))

        return on_tool_round

    def _intermediate_relayer(self, event):
        speech_sent = False
        last_speech = ""

        async def on_intermediate(speech):
            nonlocal speech_sent, last_speech
            mode = getattr(self.cfg, "tool_notice_mode", "brief")
            if mode == "off" or (mode == "first_last" and speech_sent):
                return
            text = utils.truncate(str(speech).strip(), 1200)
            try:
                text = utils.strip_fake_media_prefix(utils.strip_fake_media_claims(text))
            except Exception as e:
                self.logger.debug(f"fake media strip failed: {e}")
            if not text:
                return
            try:
                if bool(getattr(self.cfg, "media_markers", True)):
                    parts = media_mod.split_reply(text, limit=3)
                    if media_mod.has_media(parts):
                        await self.delivery._send_media_reply(event, parts)
                        speech_sent = True
                        last_speech = utils.collapse_spaces(media_mod.text_of(parts))
                        return
            except Exception as e:
                self.logger.warning(f"intermediate media speech send failed: {e}")
                return
            normalized = utils.collapse_spaces(text)
            if normalized and normalized == last_speech:
                return
            try:
                ok = await self.delivery._send_plain(event, text)
                if ok:
                    speech_sent = True
                    last_speech = normalized
                if bool(getattr(self.cfg, "log_debug", False)):
                    self.logger.debug(f"intermediate speech delivered={ok} ({len(text)} chars, mode={mode})")
            except Exception as e:
                self.logger.warning(f"intermediate speech send failed: {e}")

        def last():
            return last_speech

        return on_intermediate, last

    async def _maybe_send_opening(self, event, chat_key: str, prepared: dict, persona: dict) -> None:
        try:
            if not prepared.get("first_contact"):
                return
            if not getattr(self.cfg, "opening_enabled", True):
                return
            if prepared.get("seeded") and not getattr(self.cfg, "opening_on_seed", False):
                return
            if str(event.get_platform() or "") == DASHBOARD_PLATFORM:
                return
            if await self.sessions.get_flag(chat_key, "opening_sent"):
                return
            opening = [str(o).strip() for o in (persona.get("opening") or []) if str(o or "").strip()]
            if not opening:
                return
            text = utils.truncate(
                str(random.choice(opening)),
                max(1, int(getattr(self.cfg, "opening_max_len", 200) or 200)),
            )
            await event.reply(text)
            await self.sessions.set_flags(chat_key, {"opening_sent": True})
            await asyncio.sleep(0.8)
        except Exception as e:
            self.logger.debug(f"opening send failed: {e}")

    async def _chat_confirmer(self, ctx: ToolContext, text: str, timeout: int) -> bool:
        event = ctx.event
        if event is None:
            return False
        token = (ctx.chat_key, str(ctx.user_id or ""))
        self.rt.pending_confirms.add(token)
        try:
            confirm = getattr(event, "confirm", None)
            if callable(confirm):
                return bool(await confirm(text, timeout=timeout, yes_words=CONFIRM_WORDS, no_words=CONFIRM_NO_WORDS))
            await event.reply(text)
            reply = await event.wait_reply(timeout=timeout)
            if reply is None:
                return False
            answer = (reply.get_alt_message() or "").strip().lower()
            return answer in CONFIRM_WORDS
        except Exception as e:
            self.logger.warning(f"confirm failed: {e}")
            return False
        finally:
            self.rt.pending_confirms.discard(token)

    def _answers_pending_confirm(self, chat_key: str, user_id: str, text: str) -> bool:
        if (chat_key, str(user_id or "")) not in self.rt.pending_confirms:
            return False
        answer = str(text or "").strip().lower()
        return answer in CONFIRM_WORDS or answer in CONFIRM_NO_WORDS
