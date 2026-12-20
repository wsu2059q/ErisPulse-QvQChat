"""消息入口：上下文装配与冷启动。"""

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


class ContextMixin(ChatHost):
    def _chat_key_of(self, event) -> str:
        platform = event.get_platform() or ""
        suffix = _account_suffix_for(self.cfg, self.sdk, event)
        if event.is_group_message():
            gid = str(event.get_group_id() or "")
            if getattr(self.cfg, "group_isolation", False):
                uid = str(event.get_user_id() or "")
                if uid:
                    return make_chat_key(platform, "group", f"{gid}:u{uid}") + suffix
            return make_chat_key(platform, "group", gid) + suffix
        return make_chat_key(platform, "private", str(event.get_user_id() or "")) + suffix

    def _chat_ctx(self, event, chat_key: str, origin: str = "chat", scene_note: str = "") -> ToolContext:
        from ...conversation.service import strip_account as _strip_account

        platform, detail_type, target_id = parse_chat_key(_strip_account(strip_isolation(chat_key)))
        session_key = ""
        try:
            session_key = self.sdk.interaction.make_key(event)
        except Exception:
            session_key = ""
        self_id = ""
        try:
            self_id = str(event.get_self_account_id() or "") if event is not None else ""
        except Exception:
            self_id = ""
        return ToolContext(
            main=self,
            sdk=self.sdk,
            config=self.cfg,
            chat_key=chat_key,
            session_key=session_key,
            platform=platform,
            detail_type=detail_type,
            target_id=target_id,
            user_id=str(event.get_user_id() or "") if event is not None else "",
            event=event,
            origin=origin,
            confirmer=self._chat_confirmer,
            scene_note=scene_note,
            self_id=self_id,
        )

    async def _scene_context(self, event, items, chat_key: str, origin: str):
        ctx = self._chat_ctx(event, chat_key, origin)
        is_group = event.is_group_message() or (
            not event.is_private_message() and bool(str(event.get_group_id() or ""))
        )
        sender_id = str(event.get_user_id() or "")
        sender_name = self._sender_name(event)
        group_id = str(event.get_group_id() or "") if is_group else ""
        platform = str(event.get_platform() or "")
        self_ids = self._self_identity_ids(event)
        if getattr(self.cfg, "owner_only", False) and not self.is_admin(sender_id, "chat", platform):
            await event.reply(texts.t("owner_only_msg"))
            return
        scene = ""
        if is_group:
            group_name = await self._resolve_group_name(event, chat_key, group_id)
            if group_name:
                scene = texts.t("scene_group", name=group_name, id=group_id)
            elif group_id:
                scene = texts.t("scene_group_noid", id=group_id)
            if getattr(self.cfg, "scene_platform_prefix", True):
                scene = texts.t("scene_platform_line", platform=platform) + scene
            scene += texts.t("scene_speaker_note")
            if origin == "plugin":
                scene += texts.t("scene_plugin_trigger", name=sender_name or sender_id, id=sender_id)
            else:
                scene += texts.t("scene_group_attribution", name=sender_name or sender_id, id=sender_id)
                if event.is_at_message():
                    scene += texts.t("scene_at_direct")
                else:
                    scene += texts.t("scene_at_narrate")
                if self._is_sibling_bot(event, sender_id):
                    scene += texts.t("scene_current_bot", name=sender_name or sender_id, id=sender_id)
            if any(isinstance(seg, dict) and seg.get("type") == "reply" for seg in (event.get_message() or [])):
                quoted = await self._quote_content(event)
                if quoted:
                    scene += texts.t("scene_quote_content", content=quoted)
                else:
                    scene += texts.t("scene_quote_note")
            ctx.scene_note = scene
            group_style = await self.sessions.group_style_of(chat_key)
            if group_style:
                scene += texts.t("scene_group_style", style=group_style)
            roster = await self._group_roster(
                chat_key, platform, str(group_id or ""), exclude_ids=self_ids
            )
            if roster:
                scene += texts.t("scene_roster", roster=roster)
            mentions = self._mention_ids(event)
            if mentions:
                mention_items = await self._mention_labels(platform, str(group_id or ""), mentions, self_ids)
                if mention_items:
                    scene += texts.t("scene_mentions", items="、".join(mention_items))
            if getattr(self.cfg, "group_isolation", False):
                scene += texts.t("scene_isolation_note")
        else:
            if sender_name:
                scene = texts.t("scene_private", name=sender_name, id=sender_id)
        mutes_note = await self._mutes_note(chat_key)
        if mutes_note:
            scene += mutes_note
        reunion = await self._reunion_note(chat_key)
        if reunion:
            scene += reunion
        memo = await self._scene_memo_pop(chat_key)
        if memo:
            scene += memo
        ev_type = ""
        try:
            ev_type = str(event.get_type() or "")
        except Exception:
            ev_type = ""
        if ev_type and ev_type != "message":
            scene += texts.t("scene_notice_trigger", summary=self._event_summary(event, ev_type))
            ctx.scene_note = scene
        self_uid, self_acct, self_nick = self._self_identity_parts(event, platform)
        if self_uid or self_acct:
            scene += texts.t(
                "scene_self_identity", user_id=self_uid or "-", nickname=self_nick or "-", account=self_acct or "-"
            )
        if is_group and len(items) > 1:
            speakers = {str(i.get("sender_id") or "") for i in items if isinstance(i, dict) and i.get("sender_id")}
            if len(speakers) > 1:
                scene += texts.t("scene_multi_speakers", n=len(speakers))
        ctx.scene_note = scene
        return ctx, is_group, sender_id, sender_name, scene

    async def _emit_and_label(
        self, event, items: list, chat_key: str, is_group: bool, sender_id: str, sender_name: str
    ) -> tuple:
        combined_text = "\n".join(str(i.get("text") or "") for i in items if i.get("text"))
        try:
            self._emit_bg(
                "qvq.message",
                {
                    "chat_key": chat_key,
                    "platform": event.get_platform() or "",
                    "sender_id": sender_id,
                    "sender_name": sender_name,
                    "text": combined_text,
                    "is_group": is_group,
                    "merged": len(items) > 1,
                },
            )
        except Exception as e:
            self.logger.debug(f"emit qvq.message failed: {e}")
        labeled_parts = []
        all_images: list = []
        for item in items:
            item_text = str(item.get("text") or "")
            if item_text:
                labeled_parts.append(
                    self.sessions.label_incoming(
                        item_text,
                        sender_id=item["sender_id"] if is_group else "",
                        sender_name=item["sender_name"] if is_group else "",
                        sender_is_bot=bool(item.get("sender_is_bot")) if is_group else False,
                    )
                )
            for image in item.get("images") or []:
                if len(all_images) < 3:
                    all_images.append(image)
        labeled = "\n".join(labeled_parts)
        attachment_note = await self._ingest_event_files(event, chat_key)
        if attachment_note:
            labeled = (labeled + "\n\n" + attachment_note).strip()
        images = [converted for raw in all_images for converted in [self._to_model_image(raw)] if converted]
        return labeled, images, combined_text

    async def _seed_history(self, event, chat_key: str = "") -> list:
        limit = int(getattr(self.cfg, "history_seed", 20) or 0)
        if limit <= 0:
            return []
        try:
            rows = self._transcript_rows(event, limit)
        except Exception as e:
            self.logger.debug(f"transcript rows fetch failed: {e}")
            rows = []
        current_mid = ""
        current_text = ""
        try:
            current_mid = str(event.get("message_id") or "") if hasattr(event, "get") else ""
        except Exception:
            current_mid = ""
        try:
            current_text = str(event.get_alt_message() or "").strip()
        except Exception:
            current_text = ""
        if current_mid or current_text:
            filtered = []
            for row in rows:
                if not isinstance(row, dict):
                    continue
                meta = row.get("meta") if isinstance(row.get("meta"), dict) else {}
                if current_mid and str(meta.get("message_id") or "") == current_mid:
                    continue
                if current_text and str(row.get("text") or "").strip() == current_text:
                    continue
                filtered.append(row)
            rows = filtered
        rows = _seed_dedupe(rows, await self.sessions.get_contexts(chat_key)) if chat_key else rows
        if not rows:
            try:
                history = await event.history(limit)
            except Exception:
                return []
            rows = [
                {"role": str(e.get("role") or ""), "text": str(e.get("text") or ""), "sender": ""}
                for e in (history or [])
                if isinstance(e, dict)
                if str(e.get("text") or "").strip() != current_text
            ]
        return await self._label_seed_rows(event, rows)

    def _transcript_rows(self, event, limit: int) -> list:
        transcript = getattr(self.sdk, "transcript", None)
        recent = getattr(transcript, "recent", None)
        if not callable(recent):
            return []
        platform = str(event.get_platform() or "")
        try:
            is_group = event.is_group_message()
        except Exception:
            is_group = False
        target = str(event.get_group_id() or "") if is_group else str(event.get_user_id() or "")
        if not platform or not target:
            return []
        base_key = f"{platform}:{'group' if is_group else 'private'}:{target}"
        try:
            rows = recent(7 * 24 * 3600, limit=max(500, limit * 25))
        except Exception:
            return []
        picked = [r for r in (rows or []) if isinstance(r, dict) and r.get("session_key") == base_key]
        normalized: list[dict] = []
        for row in picked:
            item = dict(row)
            if item.get("role") == "bot" and not item.get("sender"):
                meta = item.get("meta") if isinstance(item.get("meta"), dict) else {}
                item["sender"] = str(meta.get("self_id") or "")
            normalized.append(item)
        return normalized[-limit:] if len(normalized) > limit else normalized

    async def _label_seed_rows(self, event, rows: list) -> list:
        unknown_note = texts.t("seed_unknown_speaker")
        try:
            is_group = event.is_group_message()
        except Exception:
            is_group = False
        platform = str(event.get_platform() or "")
        self_ids = self._self_identity_ids(event)
        bot_ids = _cached_platform_bots(self.sdk, platform) if platform else set()
        adapter = self.sdk.adapter.get(platform) if platform else None
        senders: list[str] = []
        for row in rows:
            sid = str(row.get("sender") or "")
            if not sid and row.get("role") == "bot":
                meta = row.get("meta") if isinstance(row.get("meta"), dict) else {}
                sid = str(meta.get("self_id") or "")
            if row.get("role") in ("user", "bot") and sid and sid not in senders:
                senders.append(sid)
        names: dict[str, str] = {}
        if is_group and senders:
            names = await self._group_nicknames(
                platform, str(event.get_group_id() or ""), senders[:12]
            )
        for sid in senders:
            if sid in names or not platform:
                continue
            bot_name_fn = getattr(self, "_bot_name", None)
            bot_name = str(bot_name_fn(platform, sid) or "") if callable(bot_name_fn) else ""
            if bot_name:
                names[sid] = bot_name
        seeded: list = []
        for row in rows:
            text = str(row.get("text") or "")
            if not text:
                continue
            role = str(row.get("role") or "")
            if role == "bot":
                sid = str(row.get("sender") or "")
                if not sid:
                    meta = row.get("meta") if isinstance(row.get("meta"), dict) else {}
                    sid = str(meta.get("self_id") or "")
                if not sid or sid in self_ids:
                    seeded.append({"role": "assistant", "content": text})
                    continue
                name = str(names.get(sid) or "")
                if not name and adapter is not None:
                    resolved = str(utils.resolve_account_name(adapter, sid) or "")
                    name = resolved if resolved and resolved != sid else ""
                label = f"{name}({sid})[bot]" if name else f"({sid})[bot]"
                seeded.append({"role": "user", "content": f"{label}: {text}"})
            elif role == "user":
                sid = str(row.get("sender") or "")
                if sid:
                    name = str(names.get(sid) or "")
                    label = f"{name}({sid})" if name else f"({sid})"
                    if sid in bot_ids and sid not in self_ids:
                        label += "[bot]"
                    seeded.append({"role": "user", "content": f"{label}: {text}"})
                else:
                    seeded.append({"role": "user", "content": f"[{unknown_note}] {text}"})
            else:
                seeded.append({"role": "assistant", "content": text})
        return seeded

    async def _scene_memo_push(self, chat_key: str, text: str) -> None:
        if not chat_key or not text:
            return
        key = "QvQChat:scene_memo:" + chat_key
        items = await self.sdk.storage.aget(key, [])
        items = [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []
        now = time.time()
        items = [x for x in items if now - float(x.get("ts") or 0) < 600]
        items.append({"text": text, "ts": now})
        await self.sdk.storage.aset(key, items)

    async def _scene_memo_pop(self, chat_key: str) -> str:
        key = "QvQChat:scene_memo:" + chat_key
        items = await self.sdk.storage.aget(key, [])
        await self.sdk.storage.adelete(key)
        now = time.time()
        fresh = (
            [x for x in items if isinstance(x, dict) and now - float(x.get("ts") or 0) < 600]
            if isinstance(items, list)
            else []
        )
        return "".join(str(x.get("text") or "") for x in fresh)

    async def _reunion_note(self, chat_key: str) -> str:
        try:
            hours = float(getattr(self.cfg, "scene_reunion_hours", 12.0) or 0)
        except (TypeError, ValueError):
            hours = 0.0
        if hours <= 0:
            return ""
        state = await self.sdk.storage.aget("QvQChat:conv:" + chat_key, None)
        last = float(state.get("updated") or 0) if isinstance(state, dict) else 0.0
        if not last:
            return ""
        gap = utils.now_ts() - last
        if gap < hours * 3600:
            return ""
        if gap >= 30 * 86400:
            dur = f"{int(gap // (30 * 86400))} 个月"
        elif gap >= 86400:
            dur = f"{int(gap // 86400)} 天"
        elif gap >= 3600:
            dur = f"{int(gap // 3600)} 小时"
        else:
            dur = f"{max(1, int(gap // 60))} 分钟"
        return texts.t("scene_reunion", dur=dur)

    async def _group_roster(
        self,
        chat_key: str,
        platform: str,
        group_id: str,
        exclude_ids: set[str] | None = None,
    ) -> str:
        max_n = int(getattr(self.cfg, "scene_roster_max", 20) or 0)
        if not max_n or not platform or not group_id:
            return ""
        excluded = {str(item) for item in (exclude_ids or set()) if str(item)}
        bot_ids = _cached_platform_bots(self.sdk, platform)
        entries: list[tuple[str, str]] = []
        adapter = self.sdk.adapter.get(platform)
        if adapter is not None:
            try:
                raw = await asyncio.wait_for(adapter.call_api("get_group_member_list", group_id=group_id), 5)
                payload = raw if isinstance(raw, dict) else {}
                data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
                members = data.get("list") if isinstance(data, dict) else None
                if isinstance(members, list):
                    for member in members:
                        if len(entries) >= max_n:
                            break
                        if not isinstance(member, dict):
                            continue
                        uid = str(member.get("user_id") or "")
                        name = str(member.get("card") or member.get("nickname") or "")
                        if uid and uid not in excluded:
                            entries.append((uid, name))
            except Exception:
                entries = []
        if not entries:
            try:
                contexts = await self.sessions.get_contexts(chat_key)
            except Exception:
                contexts = []
            seen: list[str] = []
            for context in reversed(contexts):
                if len(seen) >= max_n:
                    break
                if not isinstance(context, dict) or context.get("role") != "user":
                    continue
                uid = str(context.get("sender") or "")
                if uid and uid not in seen and uid not in excluded:
                    seen.append(uid)
            nick = await self._group_nicknames(platform, group_id, seen)
            bot_name_fn = getattr(self, "_bot_name", None)
            for uid in seen:
                name = str(nick.get(uid) or "")
                if not name and callable(bot_name_fn):
                    name = str(bot_name_fn(platform, uid) or "")
                entries.append((uid, name))
        if not entries:
            return ""
        parts = []
        for uid, name in entries[:max_n]:
            label = f"{name}({uid})" if name else f"({uid})"
            if uid in bot_ids:
                label += "[bot]"
            parts.append(label)
        return "、".join(parts)

    def _self_identity_ids(self, event) -> set[str]:
        ids: set[str] = set()
        for probe in (
            lambda: event.get_self_user_id(),
            lambda: event.get_self_account_id(),
            lambda: event.get("self_id") if hasattr(event, "get") else "",
            lambda: (event.get("self") or {}).get("user_id") if hasattr(event, "get") else "",
            lambda: (event.get("self") or {}).get("account_id") if hasattr(event, "get") else "",
        ):
            try:
                value = probe()
            except Exception:
                value = None
            if value:
                ids.add(str(value))
        try:
            info_getter = getattr(event, "get_self_info", None)
            if callable(info_getter):
                info = info_getter()
                if isinstance(info, dict):
                    for key in ("user_id", "account_id"):
                        if info.get(key):
                            ids.add(str(info[key]))
        except Exception:
            pass
        try:
            platform = str(event.get_platform() or "")
            adapter = self.sdk.adapter.get(platform)
            if adapter is not None:
                for sid in list(ids):
                    name = str(utils.resolve_account_name(adapter, sid) or "")
                    if name:
                        ids.add(name)
                bot_ids = getattr(adapter, "_bot_ids", None)
                if isinstance(bot_ids, dict):
                    for name, bot_id in bot_ids.items():
                        if str(name) in ids or str(bot_id) in ids:
                            if name:
                                ids.add(str(name))
                            if bot_id:
                                ids.add(str(bot_id))
        except Exception:
            pass
        return {item for item in ids if item}

    def _self_identity_parts(self, event, platform: str) -> tuple[str, str, str]:
        self_uid = ""
        self_acct = ""
        self_nick = ""
        try:
            getter = getattr(event, "get_self_user_id", None)
            if callable(getter):
                self_uid = str(getter() or "")
        except Exception:
            self_uid = ""
        try:
            self_acct = str(event.get_self_account_id() or "")
        except Exception:
            self_acct = ""
        try:
            raw_self = event.get("self") if hasattr(event, "get") else None
            if isinstance(raw_self, dict):
                if not self_uid:
                    self_uid = str(raw_self.get("user_id") or "")
                if not self_acct:
                    self_acct = str(raw_self.get("account_id") or "")
                self_nick = str(raw_self.get("nickname") or raw_self.get("user_name") or raw_self.get("name") or "")
            info_getter = getattr(event, "get_self_info", None)
            if callable(info_getter):
                info = info_getter()
                if isinstance(info, dict):
                    if not self_uid:
                        self_uid = str(info.get("user_id") or "")
                    if not self_acct:
                        self_acct = str(info.get("account_id") or "")
                    if not self_nick:
                        self_nick = str(info.get("nickname") or info.get("user_name") or info.get("name") or "")
        except Exception:
            pass
        if not self_uid and not self_acct:
            ids = self._self_identity_ids(event)
            numeric = sorted(item for item in ids if item.isdigit())
            self_uid = numeric[0] if numeric else ""
            self_acct = next((item for item in ids if item != self_uid), "")
        if not self_nick:
            try:
                adapter = self.sdk.adapter.get(platform)
                self_nick = self._self_bot_nickname(platform, self._self_identity_ids(event))
                if not self_nick and adapter is not None and self_uid:
                    resolved = str(utils.resolve_account_name(adapter, self_uid) or "")
                    if resolved and resolved != self_uid:
                        self_nick = resolved
            except Exception:
                self_nick = ""
        if not self_nick:
            self_nick = self_acct or self_uid or "-"
        return self_uid, self_acct, self_nick

    def _self_bot_nickname(self, platform: str, ids: set[str]) -> str:
        if not platform or not ids:
            return ""
        try:
            bots = self.sdk.adapter.list_bots(platform) or {}
            per = bots.get(platform, bots) if isinstance(bots, dict) else {}
            if not isinstance(per, dict):
                return ""
            for key, item in per.items():
                info = item.get("info") if isinstance(item, dict) and isinstance(item.get("info"), dict) else {}
                candidates = {
                    str(key),
                    str(item.get("user_id") or "") if isinstance(item, dict) else "",
                    str(item.get("account_id") or "") if isinstance(item, dict) else "",
                    str(info.get("user_id") or ""),
                    str(info.get("account_id") or ""),
                }
                if not (candidates & ids):
                    continue
                nickname = str(
                    info.get("nickname") or info.get("user_name") or info.get("name")
                    or (item.get("nickname") if isinstance(item, dict) else "")
                    or (item.get("user_name") if isinstance(item, dict) else "")
                    or ""
                )
                if nickname:
                    return nickname
        except Exception:
            return ""
        return ""

    def _bot_name(self, platform: str, uid: str) -> str:
        target = str(uid or "")
        if not platform or not target:
            return ""
        try:
            adapter = self.sdk.adapter.get(platform)
            if adapter is not None:
                resolved = str(utils.resolve_account_name(adapter, target) or "")
                if resolved and resolved != target:
                    return resolved
        except Exception:
            pass
        return self._self_bot_nickname(platform, {target})

    @staticmethod
    def _mention_ids(event) -> list[str]:
        ids: list[str] = []
        try:
            getter = getattr(event, "get_mentions", None)
            values = getter() if callable(getter) else []
            for value in values or []:
                if value and str(value) not in ids:
                    ids.append(str(value))
        except Exception:
            ids = []
        if not ids:
            try:
                for segment in event.get_message() or []:
                    if not isinstance(segment, dict) or segment.get("type") not in ("mention", "at"):
                        continue
                    data = segment.get("data") if isinstance(segment.get("data"), dict) else {}
                    uid = str(data.get("user_id") or data.get("qq") or "")
                    if uid and uid not in ids:
                        ids.append(uid)
            except Exception:
                ids = []
        return ids

    async def _mention_labels(self, platform: str, group_id: str, mentions: list[str], self_ids: set[str]) -> list[str]:
        others = [uid for uid in mentions if uid not in self_ids]
        names = await self._group_nicknames(platform, group_id, others) if others and group_id else {}
        bot_ids = _cached_platform_bots(self.sdk, platform) if platform else set()
        labels: list[str] = []
        for uid in mentions:
            if uid in self_ids:
                labels.append(texts.t("scene_mention_self", id=uid))
                continue
            name = str(names.get(uid) or self._bot_name(platform, uid) or "")
            label = f"{name}({uid})" if name else f"({uid})"
            if uid in bot_ids:
                label += "[bot]"
            labels.append("@" + label)
        return labels

    async def _group_nicknames(self, platform: str, group_id: str, uids: list) -> dict:
        if not platform or not group_id or not uids:
            return {}
        cache_key = f"QvQChat:nick:{platform}:{group_id}"
        cache = await self.sdk.storage.aget(cache_key, {})
        cache = cache if isinstance(cache, dict) else {}
        now = time.time()
        names: dict[str, str] = {}
        missing: list[str] = []
        for uid in uids:
            hit = cache.get(uid)
            if isinstance(hit, dict) and hit.get("name") and now - float(hit.get("ts") or 0) < 7 * 24 * 3600:
                names[uid] = str(hit["name"])
            else:
                missing.append(uid)
        adapter = self.sdk.adapter.get(platform) if missing else None
        if adapter is not None:

            async def fetch(uid: str) -> tuple[str, str]:
                try:
                    info = await asyncio.wait_for(
                        adapter.call_api("get_group_member_info", group_id=group_id, user_id=uid), 5
                    )
                    payload = info if isinstance(info, dict) else {}
                    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
                    return uid, str(data.get("card") or data.get("nickname") or "")
                except Exception:
                    return uid, ""

            for uid, name in await asyncio.gather(*[fetch(uid) for uid in missing]):
                if name:
                    names[uid] = name
                    cache[uid] = {"name": name, "ts": now}
            await self.sdk.storage.aset(cache_key, cache)
        return names

    @staticmethod
    def _sender_name(event) -> str:
        try:
            name = event.get_user_nickname()
            if name:
                return str(name)
        except Exception:
            pass
        try:
            sender = event.get_sender()
            if isinstance(sender, dict):
                return str(sender.get("nickname") or sender.get("card") or "")
        except Exception:
            pass
        return ""

    async def _resolve_group_name(self, event, chat_key: str, group_id: str) -> str:
        if not group_id:
            return ""
        name = str(event.get("group_name") or "")
        if name:
            await self.sessions.set_group_name(chat_key, name)
            return name
        cached = await self.sessions.group_name_of(chat_key)
        if cached:
            return cached
        adapter = self.sdk.adapter.get(event.get_platform() or "")
        if adapter is None:
            return ""
        try:
            info = await adapter.call_api("get_group_info", group_id=group_id)
            payload = info if isinstance(info, dict) else {}
            data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
            name = str(data.get("group_name") or "")
        except Exception as e:
            self.logger.debug(f"get_group_info failed: {e}")
            name = ""
        if name:
            await self.sessions.set_group_name(chat_key, name)
        return name

    def _platform_bots(self, platform: str) -> set[str]:
        cache = getattr(self, "_bots_cache", None)
        if cache is None:
            cache = self._bots_cache = {}
        now = time.time()
        hit = cache.get(platform)
        if hit and now - hit[0] < 60:
            return hit[1]
        ids = _cached_platform_bots(self.sdk, platform)
        cache[platform] = (now, ids)
        return ids

    def _is_sibling_bot(self, event, sender_id: str) -> bool:
        sender = str(sender_id or "")
        if not sender:
            return False
        try:
            if sender in self._self_identity_ids(event):
                return False
            platform = str(event.get_platform() or "")
            return sender in self._platform_bots(platform)
        except Exception:
            return False
