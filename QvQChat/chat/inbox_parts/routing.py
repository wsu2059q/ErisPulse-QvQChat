"""消息入口：触发路由与排队。"""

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


class RoutingMixin(ChatHost):
    def _cleanup_takeovers(self) -> None:
        now = time.time()
        for key in [k for k, v in self.takeover.items() if float(v.get("until", 0)) <= now]:
            entry = self.takeover.pop(key, None)
            lease = (entry or {}).get("lease")
            if lease is not None:
                try:
                    lease.release()
                except Exception as e:
                    self.logger.debug(f"takeover lease release failed: {e}")
        for key in [k for k, w in self.rt.rate_window.items() if not w or now - max(w) >= 60]:
            self.rt.rate_window.pop(key, None)
            self.rt.rate_notice_shown.pop(key, None)
        for key in [k for k, lock in self.rt.chat_locks.items() if not lock.locked()]:
            self.rt.chat_locks.pop(key, None)

    async def _over_token_limit(self, chat_key: str) -> bool:
        today = time.strftime("%Y-%m-%d")
        data = await self.sdk.storage.aget(f"QvQChat:usage:{today}", {})
        if not isinstance(data, dict):
            data = {}
        global_limit = int(getattr(self.cfg, "daily_token_limit", 0) or 0)
        if global_limit > 0 and int(data.get("tokens", 0) or 0) >= global_limit:
            return True
        session_limit = session_limit_of(await get_policy(self.sdk, chat_key), self.cfg)
        if session_limit > 0:
            by_chat = data.get("by_chat")
            used = int((by_chat or {}).get(chat_key, 0) or 0) if isinstance(by_chat, dict) else 0
            if used >= session_limit:
                return True
        return False

    async def _user_quota_allow(self, chat_key: str, sender_id: str, event) -> bool:
        limit = int(getattr(self.cfg, "user_daily_budget", 0) or 0)
        if limit <= 0 or not sender_id:
            return True
        if self.is_admin(sender_id, "chat", event.get_platform() or ""):
            return True
        today = time.strftime("%Y-%m-%d")
        data = await self.sdk.storage.aget(f"QvQChat:usage:{today}", {})
        by_user = data.get("by_user") if isinstance(data, dict) else None
        used = int((by_user or {}).get(sender_id, 0) or 0) if isinstance(by_user, dict) else 0
        if used < limit:
            return True
        notice_key = f"QvQChat:usage:user_quota_noticed:{today}:{sender_id}"
        if not await self.sdk.storage.aget(notice_key, False):
            await self.sdk.storage.aset(notice_key, True)
            try:
                self.spawn(self._quota_notice(event, limit, used))
            except Exception:
                self.logger.debug("quota notice spawn failed")
        self.logger.info(f"user daily quota exceeded ({chat_key}:{sender_id}): {used}/{limit}")
        return False

    async def _quota_notice(self, event, limit: int, used: int) -> None:
        try:
            await event.reply(texts.t("user_quota_reached", limit=limit, used=used))
        except Exception as e:
            self.logger.debug(f"quota notice reply failed: {e}")

    def _rate_allow(self, chat_key: str, sender_id: str, event) -> bool:
        limit = int(getattr(self.cfg, "user_rate_limit", 0) or 0)
        if limit <= 0 or not chat_key or ":group:" not in chat_key or not sender_id:
            return True
        if self.is_admin(sender_id, "chat", event.get_platform() or ""):
            return True
        now = time.time()
        key = f"rate:{chat_key}:{sender_id}"
        window = [t for t in self.rt.rate_window.get(key, []) if now - t < 60]
        if len(window) >= limit:
            if not self.rt.rate_notice_shown.get(key):
                self.rt.rate_notice_shown[key] = True
                notice_event = event
                self.spawn(self._rate_notice(notice_event))
            return False
        window.append(now)
        self.rt.rate_window[key] = window
        if now - max(window[:-1], default=now) > 120:
            self.rt.rate_notice_shown.pop(key, None)
        if len(self.rt.rate_window) > RATE_WINDOW_CAP:
            for stale in [k for k, w in self.rt.rate_window.items() if not w or now - max(w) >= 60]:
                if len(self.rt.rate_window) <= RATE_WINDOW_CAP:
                    break
                self.rt.rate_window.pop(stale, None)
                self.rt.rate_notice_shown.pop(stale, None)
            while len(self.rt.rate_window) > RATE_WINDOW_CAP:
                stale = next(iter(self.rt.rate_window))
                self.rt.rate_window.pop(stale, None)
                self.rt.rate_notice_shown.pop(stale, None)
        return True

    async def _rate_notice(self, event) -> None:
        try:
            await event.reply(texts.t("rate_limited"))
        except Exception as e:
            self.logger.debug(f"rate limit notice reply failed: {e}")

    async def _trigger_mode_of(self, chat_key: str) -> str:
        g = str(getattr(self.cfg, "trigger_mode", "all") or "all").lower()
        if g not in TRIGGER_RANK:
            g = "all"
        try:
            per = (await self.sessions.trigger_mode_of(chat_key)).lower()
        except Exception:
            per = ""
        if per not in TRIGGER_RANK:
            return g
        return per if TRIGGER_RANK[per] >= TRIGGER_RANK[g] else g

    def _is_direct_address(self, event, text: str, quoted_me: bool = False, at_targets: list | None = None) -> bool:
        if quoted_me or event.is_at_message():
            return True
        if at_targets:
            me = str(self._event_self_id(event) or "")
            if me and me in at_targets:
                return True
        for prefix in getattr(self.cfg, "wake_prefixes", []) or []:
            if prefix and text.startswith(prefix):
                return True
        return False

    def _slow_log(self, key: str, message: str, interval: float = 15.0) -> None:
        now = time.time()
        cache = getattr(self, "_slow_log_at", None)
        if cache is None:
            cache = self._slow_log_at = {}
        if now - float(cache.get(key, 0.0) or 0.0) >= interval:
            cache[key] = now
            if len(cache) > 256:
                self._slow_log_at = {k: v for k, v in cache.items() if now - v < interval}
            self.logger.warning(message)
        else:
            self.logger.debug(message)

    def _emit_bg(self, name: str, payload: dict) -> None:
        async def _run() -> None:
            started = time.perf_counter()
            try:
                await self.sdk.lifecycle.emit(name, payload)
            except Exception as e:
                self.logger.debug(f"lifecycle emit {name} failed: {e}")
                return
            cost = (time.perf_counter() - started) * 1000
            if cost >= 250:
                self._slow_log(
                    f"emit:{name}",
                    f"lifecycle emit {name} took {cost:.0f}ms (subscribers slow)",
                )

        try:
            self.spawn(_run())
        except Exception as e:
            self.logger.debug(f"lifecycle emit {name} spawn failed: {e}")

    def _dup_delivery_gate(self, event, text: str) -> bool:
        account = str(event.get_self_account_id() or "")
        now = time.time()
        mid = str(event.get("message_id") or "") if hasattr(event, "get") else ""
        ts = event.get("time") if hasattr(event, "get") else None
        if not mid and not ts:
            return True
        import re as _re

        fp = "{}:{}:{}:{}".format(
            event.get_platform() or "",
            str(event.get_group_id() or "") if event.is_group_message() else "",
            event.get_user_id() or "",
            _re.sub(r"\s+", "", str(text or ""))[:120],
        )
        identity = mid or f"{fp}@{ts}"
        key = f"{account}:{identity}"
        fp_key = f"fp:{account}:{fp}"
        claims = self.rt.msg_claims
        if len(claims) > 256:
            claims = {k: v for k, v in claims.items() if now - v < DUP_DELIVERY_WINDOW}
            self.rt.msg_claims = claims
        seen = claims.get(key)
        if seen and now - seen < DUP_DELIVERY_WINDOW:
            self.logger.debug(
                f"duplicate delivery dropped (id) account={account} identity={identity} text={str(text or '')[:30]!r}"
            )
            return False
        fp_seen = claims.get(fp_key)
        if fp_seen and now - fp_seen < DUP_DELIVERY_WINDOW:
            claims[key] = now
            self.logger.debug(f"duplicate delivery dropped (fp) account={account} fp={fp!r} age={now - fp_seen:.1f}s")
            return False
        claims[key] = now
        claims[fp_key] = now
        return True

    def _should_trigger(
        self, event, chat_key: str, text: str, quoted_me: bool = False, at_targets: list | None = None
    ) -> bool:
        if chat_key in self.takeover:
            return True
        if event.is_private_message():
            return bool(getattr(self.cfg, "reply_private", True))
        if event.is_group_message():
            if getattr(self.cfg, "reply_at", True) and (
                event.is_at_message()
                or quoted_me
                or (at_targets and str(self._event_self_id(event) or "") in at_targets)
            ):
                return True
            for prefix in getattr(self.cfg, "wake_prefixes", []) or []:
                if prefix and text.startswith(prefix):
                    return True
        return False

    async def _sender_muted(self, chat_key: str, event) -> bool:
        sender_id = str(event.get_user_id() or "")
        if not sender_id:
            return False
        if self.is_admin(sender_id, "chat", event.get_platform() or ""):
            return False
        store = getattr(self.sessions, "user_mutes", None)
        if store is None:
            return False
        return await store.get(chat_key, sender_id) is not None

    async def _mutes_note(self, chat_key: str) -> str:
        store = getattr(self.sessions, "user_mutes", None)
        if store is None:
            return ""
        entries = await store.active(chat_key)
        if not entries:
            return ""
        items = "、".join(f"{e.get('user_id')}（{(e.get('reason') or '未记录原因')}）" for e in entries[:8])
        return texts.t("scene_user_mutes", items=items)

    def _log_on_message_stages(self, chat_key: str, started: float, stages: list) -> None:
        try:
            total = (time.perf_counter() - started) * 1000
            if total < 200:
                return
            parts = []
            last = started
            for name, at in stages:
                parts.append(f"{name}={(at - last) * 1000:.0f}")
                last = at
            rest = (time.perf_counter() - last) * 1000
            if rest >= 5:
                parts.append(f"rest={rest:.0f}")
            line = f"on_message {chat_key or '-'} total={total:.0f}ms " + " ".join(parts)
            if total >= 2000:
                self._slow_log(f"on_message:{chat_key}", line)
            else:
                self.logger.debug(line)
        except Exception:
            pass

    async def _on_message(self, event) -> None:
        started = time.perf_counter()
        stages: list[tuple[str, float]] = []
        chat_key = ""

        def mark(name: str) -> None:
            stages.append((name, time.perf_counter()))

        try:
            if event.get("replayed"):
                return
            if is_self_event(self.cfg, self.sdk, event):
                return
            text = (event.get_alt_message() or "").strip()
            at_targets = []
            if not text or "forward" in str(getattr(event, "_raw_type", "") or ""):
                fwd_text, at_targets = self._forward_payload(event)
                if fwd_text and not text:
                    text = "[转发] " + fwd_text
            if self._is_command_message(event, text):
                return
            self._cleanup_takeovers()
            chat_key = self._chat_key_of(event)
            chat_key = await self.sessions.resolve_identity(chat_key)
            routed = await self.sessions.resolve_route(chat_key)
            if routed:
                chat_key = routed
            mark("route")
            if not await listen_allowed(self.cfg, self.sdk, chat_key):
                self.logger.debug(f"listen blocked by policy ({chat_key})")
                return
            mark("listen")
            if await self._sender_muted(chat_key, event):
                self.logger.debug(f"sender muted by user-mute ({chat_key})")
                return
            mark("mute")
            try:
                await self._maybe_interrupt(event, chat_key, text)
            except Exception as e:
                self.logger.debug(f"interrupt check failed: {e}")
            mark("interrupt")
            if not self._dup_delivery_gate(event, text):
                return
            mark("dedupe")
            sender_id = str(event.get_user_id() or "")
            sibling = self._is_sibling_bot(event, sender_id)
            mark("sibling")
            if not await self.sessions.get_flag(chat_key, "listen_off"):
                try:
                    is_group = event.is_group_message()
                    self._emit_bg(
                        "qvq.observe",
                        {
                            "chat_key": chat_key,
                            "platform": event.get_platform() or "",
                            "detail_type": "group" if is_group else "private",
                            "group_id": str(event.get_group_id() or "") if is_group else "",
                            "sender_id": str(event.get_user_id() or ""),
                            "sender_name": self._sender_name(event),
                            "text": text,
                            "is_group": is_group,
                            "at_bot": bool(event.is_at_message()),
                            "sender_is_bot": sibling,
                            "reply_to_bot": False,
                            "is_command_prefix": False,
                            "images": self._extract_images(event),
                            "is_reply": any(
                                isinstance(seg, dict) and seg.get("type") == "reply"
                                for seg in (event.get_message() or [])
                            ),
                            "reply_message_id": next(
                                (
                                    str(seg.get("data", {}).get("message_id") or "")
                                    for seg in (event.get_message() or [])
                                    if isinstance(seg, dict) and seg.get("type") == "reply"
                                ),
                                "",
                            ),
                            "ts": time.time(),
                        },
                    )
                except Exception as e:
                    self.logger.debug(f"emit qvq.observe failed: {e}")
            mark("observe")
            if sibling and not bool(getattr(self.cfg, "bot_cross_talk", True)):
                return
            if sibling:
                chain = self.rt.bot_chain
                count = int(chain.get(chat_key, 0))
                if count >= 3:
                    return
                chain[chat_key] = count + 1
            else:
                chain = self.rt.bot_chain
                if chain.get(chat_key):
                    chain[chat_key] = 0
            mark("chain")
            quoted_me = False
            if event.is_group_message() and not event.is_at_message() and self._has_reply_segment(event):
                quoted_me = await self._quote_targets_me(event)
            mark("quote")
            mode = await self._trigger_mode_of(chat_key)
            mark("mode")
            if mode in ("off", "lurk"):
                if mode == "lurk":
                    await self._record_lurker_message(event, chat_key, text)
                return
            ho_all = bool(
                getattr(self.cfg, "handover_enabled", True)
                and (await self._handover_state(chat_key) or {}).get("listen") == "all"
            )
            mark("handover")
            if (
                mode == "at_only"
                and event.is_group_message()
                and not (self._is_direct_address(event, text, quoted_me, at_targets) or ho_all)
            ):
                await self._record_lurker_message(event, chat_key, text)
                return
            if not ho_all and not self._should_trigger(event, chat_key, text, quoted_me, at_targets):
                triggers = getattr(self, "triggers", None)
                if triggers is not None and await triggers.handle_message(event, chat_key, text, sibling=sibling):
                    event.done()
                    return
                manager = getattr(self, "participation", None)
                if (
                    manager is not None
                    and bool(getattr(self.cfg, "participation_enabled", False))
                    and event.is_group_message()
                    and manager.chat_allowed(chat_key)
                    and not self._interject_overloaded(chat_key)
                    and not (
                        await self._over_token_limit(chat_key)
                        and not bool(getattr(self.cfg, "budget_auto_on_limit", False))
                    )
                ):
                    decision = await manager.decide(chat_key, event, text)
                    mark("decide")
                    if isinstance(decision, dict):
                        await self._interject(manager, event, chat_key, text, decision)
                await self._record_lurker_message(event, chat_key, text)
                return
            if event.is_group_message() and not await self.sessions.member_allowed(
                chat_key, str(event.get_user_id() or ""), event.get_platform() or ""
            ):
                return
            if self._answers_pending_confirm(chat_key, str(event.get_user_id() or ""), text):
                return
            event.done()
            sender_for_quota = str(event.get_user_id() or "")
            if not await self._user_quota_allow(chat_key, sender_for_quota, event):
                return
            if not self._rate_allow(chat_key, sender_for_quota, event):
                return
            mark("quota")
            images = await self._resolve_event_images(event)
            self._batch_message(event, chat_key, text, images)
            mark("batch")
        except Exception:
            self.logger.error("on_message failed:\n" + traceback.format_exc())
        finally:
            self._log_on_message_stages(chat_key, started, stages)

    def _command_yields(self) -> list[str]:
        prefixes: list[str] = []
        try:
            from ErisPulse.Core.Event import command as _command

            fw = getattr(_command, "prefix", "")
            if isinstance(fw, str):
                prefixes.append(fw)
            elif isinstance(fw, (list, tuple)):
                prefixes.extend(str(p) for p in fw)
        except Exception:
            prefixes = []
        if not prefixes:
            prefixes = ["/", "#"]
        return sorted({p for p in prefixes if p}, key=len, reverse=True)

    def _is_command_message(self, event, text: str) -> bool:
        if event.is_command():
            return True
        return any(text.startswith(p) for p in self._command_yields())

    def _interject_overloaded(self, chat_key: str) -> bool:
        pool = getattr(self, "pool", None)
        gate = getattr(pool, "gate", None)
        if gate is not None and gate.saturated:
            return True
        if self._lock_for(chat_key).locked():
            return True
        registry = getattr(self, "live_registry", None)
        if registry is not None and registry.busy(chat_key):
            return True
        return False

    async def _interject(self, manager, event, chat_key: str, text: str, decision: dict) -> None:
        budget_ok, budget_reason = True, ""
        if decision.get("speak"):
            sender_id = str(event.get_user_id() or "")
            if not await self.sessions.member_allowed(chat_key, sender_id, event.get_platform() or ""):
                budget_ok, budget_reason = False, texts.t("participate_member_denied")
            else:
                budget_ok, budget_reason = await manager.budget.allow(chat_key, "interject")
                if budget_ok:
                    await manager.budget.record(chat_key, "interject")
                    event.done()
                    images = await self._resolve_event_images(event)
                    self._batch_message(event, chat_key, text, images, origin="plugin")
        entry = {
            "kind": "interject",
            "chat_key": chat_key,
            "decision": "speak" if decision.get("speak") else "silent",
            "reason": budget_reason or str(decision.get("reason") or ""),
            "provider": str(decision.get("provider") or ""),
            "providers_queried": list(decision.get("providers_queried") or []),
            "score": decision.get("score"),
            "budget_ok": budget_ok,
            "ts": time.time(),
        }
        manager.log_decision(entry)
        try:
            self._emit_bg(
                "qvq.participation",
                {key: value for key, value in entry.items() if key != "kind"},
            )
        except Exception as e:
            self.logger.debug(f"emit qvq.participation failed: {e}")

    async def _auto_interrupt_decide(self, chat_key: str, old_live, new_text: str) -> tuple[str, str, str]:
        pool = getattr(self, "pool", None)
        if pool is not None and callable(getattr(pool, "background_blocked", None)) and pool.background_blocked():
            if bool(getattr(self.cfg, "log_debug", False)):
                self.logger.debug("background skip: interrupt-decide (saturated) -> queue")
            return "queue", "saturated-skip", ""
        from ...conversation.policy import BudgetPolicy
        if (await BudgetPolicy.resolve(self.sdk, self.cfg, chat_key)).has("queue_conflicts"):
            return "queue", "budget-skip", ""
        try:
            current = utils.truncate(str(old_live.text or "").strip(), 500) or "（工具执行中，暂无输出）"
            incoming = utils.truncate(str(new_text or "").strip(), 400)
            recent_lines: list[str] = []
            try:
                for msg in list(await self.sessions.get_contexts(chat_key) or [])[-5:]:
                    if not isinstance(msg, dict):
                        continue
                    role = str(msg.get("role") or "")
                    content = msg.get("content")
                    if isinstance(content, list):
                        content = " ".join(str(p.get("text") or "") for p in content if isinstance(p, dict))
                    text = utils.truncate(str(content or "").strip(), 200)
                    if not text:
                        continue
                    if role in ("bot", "assistant"):
                        recent_lines.append("[bot] " + text)
                    else:
                        sender = str(msg.get("sender_name") or msg.get("sender") or "")
                        recent_lines.append((sender + ": " if sender else "") + text)
            except Exception:
                recent_lines = []
            recent_block = ""
            if recent_lines:
                recent_block = "<recent-chat>\n" + "\n".join(recent_lines) + "\n</recent-chat>\n\n"
            from ...engine.base import ChatRequest, TaskSpec

            request = ChatRequest(
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "A bot is mid-task when a NEW user message arrives. Decide ONE of three: "
                            "demote — the new message is an independent request/question unrelated to the "
                            "running task: let the task keep running and answer the new message right now "
                            "in parallel (the bot handles both; nothing is cancelled); "
                            "interrupt — the new message corrects/cancels/asks to stop the running task, "
                            "or answers a question the bot asked (e.g. agreeing to a pending confirmation): "
                            "discard the old task; "
                            "queue — casual chat or something that belongs to the running task itself: "
                            "handle it after the task finishes, no receipt needed. "
                            "Use <recent-chat> to tell what the new message is replying to. "
                            'Reply ONLY with JSON: {"decision":"demote"|"interrupt"|"queue",'
                            '"reason":"short why",'
                            '"line":"one short in-persona sentence telling the user what happens (only for '
                            'demote/interrupt; leave empty for queue, no jargon)"}'
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            recent_block
                            + "<current-task>\n"
                            + current
                            + "\n</current-task>\n\n"
                            + "<new-message>\n"
                            + incoming
                            + "\n</new-message>"
                        ),
                    },
                ],
                tools=None,
                temperature=0.0,
                max_tokens=160,
            )
            response = await self.pool.dispatch(TaskSpec(kind="compact", prefer="cheap"), request)
            import json as _json
            import re as _re

            cleaned = _THINK_RE.sub("", response.content or "")
            m = _re.search(r"\{[\s\S]*\}", cleaned)
            if m:
                data = _json.loads(m.group(0))
                decision = str(data.get("decision") or "").lower()
                if decision in ("demote", "interrupt", "queue"):
                    self.logger.info(f"auto interrupt decision ({chat_key}): {decision} — {data.get('reason', '')}")
                    return decision, str(data.get("reason") or ""), str(data.get("line") or "").strip()
        except Exception as e:
            self.logger.debug(f"auto interrupt decide failed, fallback queue: {e}")
        return "queue", "fallback", ""

    def _enqueue_waiting(self, chat_key: str, event, items: list, announce: bool = True) -> None:
        queue = self.rt.waiting.setdefault(chat_key, [])
        first = not queue
        queue.append((event, items))
        self.logger.info(f"chat busy, message queued ({chat_key}, {len(queue)} waiting)")
        if announce and first and str(getattr(self.cfg, "interrupt_say_mode", "persona") or "persona") != "off":
            self.spawn(self._announce_queued(chat_key, event, items))

    async def _announce_queued(self, chat_key: str, event, items: list) -> None:
        incoming = " ".join(str(i.get("text") or "") for i in items if i.get("text"))
        registry = getattr(self, "live_registry", None)
        current = ""
        live = registry.get(chat_key) if registry else None
        if live is not None:
            current = str(live.text or "")[-300:]
        prompt = (
            "机器人正在执行一个未完成的长任务，这条新消息已排入队列、任务完成后就会处理。"
            "任务最近的输出摘要是：" + (current or "（尚无输出）") + "。新消息：" + incoming[:150] + "。"
            'Reply ONLY with JSON: {"line":"以机器人自己的口吻写一句话：简单说明正在做什么，'
            '并告知消息已排上、忙完就处理；不调用任何工具"}'
        )
        line = ""
        try:
            request = ChatRequest(messages=[{"role": "user", "content": prompt}], max_tokens=120, temperature=0.7)
            dispatch = getattr(self.pool, "dispatch", None)
            if callable(dispatch):
                response = await dispatch(TaskSpec(kind="announce", prefer="cheap"), request)
            else:
                response = await self.pool.chat(request)
            line = _json_line_of(response.content or "")
        except Exception as e:
            self.logger.warning(f"queue announce failed: {e}")
        if not line:
            line = texts.t("interrupt_auto_queue")
        try:
            await event.reply(line[:80])
        except Exception as e:
            self.logger.warning(f"queue announce reply failed: {e}")

    def _drain_waiting(self, chat_key: str) -> None:
        self.rt.merge_timers.pop(chat_key, None)
        queue = self.rt.waiting.pop(chat_key, None)
        if not queue:
            return
        merged_items: list = []
        last_event = queue[-1][0]
        for event, items in queue:
            for item in items or []:
                if isinstance(item, dict):
                    merged_items.append(item)
        if not merged_items:
            return
        self._batch_message(last_event, chat_key, "", [], items=merged_items)

    def _lock_for(self, chat_key: str, side: bool = False) -> asyncio.Lock:
        key = chat_key + "\x00side" if side else chat_key
        lock = self.rt.chat_locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self.rt.chat_locks[key] = lock
        return lock

    def _is_self_event(self, event) -> bool:
        if not bool(getattr(self.cfg, "humanize_echo_filter", True)):
            return False
        sender = str(event.get_user_id() or "")
        if not sender:
            return False
        for probe in (
            lambda: event.get_self_account_id(),
            lambda: event.get("self_id"),
        ):
            try:
                value = probe()
            except Exception:
                value = None
            if value and str(value) == sender:
                return True
        try:
            adapter = self.sdk.adapter.get(event.get_platform() or "")
        except Exception:
            adapter = None
        for attr in ("self_id", "bot_id", "get_self_id"):
            value = getattr(adapter, attr, None)
            if callable(value):
                try:
                    value = value()
                except Exception:
                    value = None
            if value and str(value) == sender:
                return True
        try:
            from ...shared.utils import resolve_account_name

            me = str(event.get_self_account_id() or "")
            if me and resolve_account_name(adapter, sender) == me:
                return True
            if sender in self._platform_bots(event.get_platform() or ""):
                return True
            bot_ids = getattr(adapter, "_bot_ids", None)
            if isinstance(bot_ids, dict) and sender in {str(v) for v in bot_ids.values()}:
                return True
        except Exception:
            pass
        return False

    @staticmethod
    def _debounce_window(cfg, is_group: bool, is_at: bool) -> float:
        base = float(getattr(cfg, "aggregate_window", 5.0) or 0)
        if not is_group:
            return base
        group = float(getattr(cfg, "debounce_group_seconds", 2.0) or 0)
        if group <= 0:
            group = base
        if is_at:
            mention = float(getattr(cfg, "debounce_mention_seconds", 1.0) or 0)
            if mention > 0:
                return mention
        return group

    def _batch_message(
        self, event, chat_key: str, text: str, images: list, origin: str = "chat", items: list | None = None
    ) -> None:
        entry = self.rt.pending.setdefault(chat_key, {"items": [], "event": event, "timer": None})
        entry.setdefault("origin", origin)
        entry.setdefault("ts", time.time())
        if items is not None:
            entry["items"].extend(dict(i) for i in items if isinstance(i, dict))
            entry["event"] = event
        else:
            sender_id = str(event.get_user_id() or "")
            multi_account = bool(getattr(self.cfg, "account_isolation", True)) or bool(
                _account_suffix_for(self.cfg, self.sdk, event)
            )
            if (
                event.is_group_message()
                and multi_account
                and str(text or "").strip()
                and _dup_recent(chat_key, sender_id, str(text))
            ):
                self.logger.debug(f"duplicate incoming dropped ({chat_key})")
                return
            sibling_fn = getattr(self, "_is_sibling_bot", None)
            sender_is_bot = bool(sibling_fn(event, sender_id)) if callable(sibling_fn) else False
            entry["items"].append(
                {
                    "text": text,
                    "images": images,
                    "sender_id": sender_id,
                    "sender_name": self._sender_name(event),
                    "sender_is_bot": sender_is_bot,
                }
            )
            entry["event"] = event
        if entry["timer"] is None:
            try:
                is_group = event.is_group_message()
            except Exception:
                is_group = False
            try:
                is_at = event.is_at_message()
            except Exception:
                is_at = False
            window = debounce_window(self.cfg, is_group, is_at)
            if window <= 0:
                entry["timer"] = self.spawn(self._flush_pending(chat_key))
            else:
                entry["timer"] = self.spawn(self._flush_later(chat_key, window))

    async def _flush_later(self, chat_key: str, window: float) -> None:
        await asyncio.sleep(window)
        await self._flush_pending(chat_key)

    async def _flush_pending(self, chat_key: str) -> None:
        entry = self.rt.pending.pop(chat_key, None)
        if not entry:
            return
        origin = entry.get("origin", "chat")
        if origin == "plugin":
            stale_after = float(getattr(self.cfg, "interject_stale_seconds", 90) or 0)
            if stale_after > 0 and time.time() - float(entry.get("ts") or 0) > stale_after:
                self.logger.debug(f"stale interject dropped ({chat_key})")
                return
        merge_window = float(getattr(self.cfg, "reply_merge_window", 0) or 0)
        if merge_window > 0:
            last = float(self.rt.last_reply_ts.get(chat_key, 0.0) or 0.0)
            remain = merge_window - (time.time() - last)
            if remain > 0:
                queue = self.rt.waiting.setdefault(chat_key, [])
                queue.append((entry["event"], entry["items"]))
                self._arm_merge_timer(chat_key, remain)
                self.logger.info(f"reply merge window holding ({chat_key}, {len(queue)} waiting, {remain:.1f}s left)")
                return
        flow = await self._live_conflict(chat_key, entry["event"], entry["items"])
        if not flow:
            return
        if flow == "side":
            async with self._lock_for(chat_key, side=True):
                await self._process_locked(entry["event"], entry["items"], chat_key, origin, side=True)
            return
        async with self._lock_for(chat_key):
            await self._process_locked(entry["event"], entry["items"], chat_key, origin)

    async def _handle_auto_decision(
        self, chat_key: str, event, items: list, old_live, decision: str, line: str, labeled: str = ""
    ) -> bool | str:
        if decision == "queue":
            self._enqueue_waiting(chat_key, event, items, announce=False)
            return False
        say_style = str(getattr(self.cfg, "interrupt_say_mode", "persona") or "persona")
        if decision == "demote":
            self.logger.info(f"live task keeps running, new message answered in parallel ({chat_key}): mode=auto")
        else:
            current = str(getattr(old_live, "text", "") or "").strip()
            if current:
                self.rt.interrupted_notes[chat_key] = texts.t("interrupted_note", content=utils.truncate(current, 500))
            old_live.cancel()
            self.logger.info(f"live task interrupted for new message ({chat_key}): mode=auto")
        if say_style != "off":
            reply = (
                line
                if (say_style != "plain" and line)
                else texts.t("interrupt_auto_demote" if decision == "demote" else "interrupt_auto_stop")
            )
            if reply:
                delivery = getattr(self, "delivery", None)
                if delivery is not None:
                    await delivery._send_plain(event, reply)
                else:
                    try:
                        await event.reply(reply)
                    except Exception:
                        pass
        return "side" if decision == "demote" else True

    async def _live_conflict(self, chat_key: str, event, items: list) -> bool | str:
        registry = getattr(self, "live_registry", None)
        live = registry.get(chat_key) if registry is not None else None
        if live is None or live.status != "running":
            return True
        incoming_text = " ".join(str(i.get("text") or "") for i in items if isinstance(i, dict) and i.get("text"))
        if _is_stop_phrase(incoming_text):
            current = str(getattr(live, "text", "") or "").strip()
            if current:
                self.rt.interrupted_notes[chat_key] = texts.t("interrupted_note", content=utils.truncate(current, 500))
            live.cancel()
            self.logger.info(f"live task interrupted by stop phrase ({chat_key})")
            return True
        mode = str(getattr(self.cfg, "interrupt_mode", "auto") or "auto")
        if mode == "queue":
            self._enqueue_waiting(chat_key, event, items)
            return False
        if mode == "auto":
            incoming = " ".join(str(i.get("text") or "") for i in items if isinstance(i, dict) and i.get("text"))
            decision, _why, line = await self._auto_interrupt_decide(chat_key, live, incoming)
            return await self._handle_auto_decision(chat_key, event, items, live, decision, line, labeled=incoming)
        current = str(getattr(live, "text", "") or "").strip()
        if current:
            self.rt.interrupted_notes[chat_key] = texts.t("interrupted_note", content=utils.truncate(current, 500))
        live.cancel()
        self.logger.info(f"live task interrupted for new message ({chat_key}): mode={mode}")
        return True

    def _arm_merge_timer(self, chat_key: str, delay: float) -> None:
        if chat_key in self.rt.merge_timers:
            return

        async def _merge_fire() -> None:
            self.rt.merge_timers.pop(chat_key, None)
            self._drain_waiting(chat_key)

        self.rt.merge_timers[chat_key] = self.spawn(_merge_fire())

    async def _maybe_interrupt(self, event, chat_key: str, text: str) -> None:
        if not bool(getattr(self.cfg, "humanize_interrupt", True)):
            return
        delivery = getattr(self, "delivery", None)
        if delivery is None:
            return
        now = time.time()
        sender = str(event.get_user_id() or "")
        gap = None
        if sender:
            last = self.rt.burst_last.get(f"{chat_key}:{sender}")
            if last:
                gap = now - last
            self.rt.burst_last[f"{chat_key}:{sender}"] = now
        in_debounce = chat_key in self.rt.pending
        sending = chat_key in getattr(delivery, "_sending_now", set())
        if not (in_debounce or sending):
            return
        try:
            is_reply = any(isinstance(seg, dict) and seg.get("type") == "reply" for seg in (event.get_message() or []))
        except Exception:
            is_reply = False
        hit, wants_recall = detect_interrupt(
            text,
            bool(event.is_at_message()),
            is_reply,
            gap,
            list(getattr(self.cfg, "humanize_interrupt_signals", []) or []),
        )
        if not hit:
            return
        delivery.interrupt(chat_key)
        self.logger.warning(f"hard interrupt triggered for {chat_key}")
        if wants_recall and bool(getattr(self.cfg, "humanize_recall_message", True)):
            await delivery.recall_last(chat_key)

    async def _record_lurker_message(self, event, chat_key: str, text: str) -> None:
        try:
            sender_id = str(event.get_user_id() or "")
            sender_name = self._sender_name(event)
            sibling_fn = getattr(self, "_is_sibling_bot", None)
            sibling = bool(sibling_fn(event, sender_id)) if callable(sibling_fn) else False
            labeled = self.sessions.label_incoming(
                str(text or ""),
                sender_id=sender_id,
                sender_name=sender_name,
                sender_is_bot=sibling,
            )
            await self.sessions.append_user(
                chat_key,
                labeled,
                sender_id=sender_id,
                sender_name=sender_name,
                sender_is_bot=sibling,
            )
        except Exception as e:
            self.logger.debug(f"lurker message record failed: {e}")
