"""消息入口：媒体与文件。"""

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


class MediaMixin(ChatHost):
    @staticmethod
    def _to_model_image(url: str, max_bytes: int = 5 * 1024 * 1024) -> str:
        if not url or url.startswith(("http://", "https://", "data:")):
            return url
        raw = url[7:] if url.startswith("file://") else url
        try:
            path = Path(raw).expanduser()
            if not path.is_file() or path.stat().st_size > max_bytes:
                return ""
            mime = mimetypes.guess_type(str(path))[0] or "image/png"
            data = base64.b64encode(path.read_bytes()).decode()
            return f"data:{mime};base64,{data}"
        except Exception:
            return ""

    async def _quote_content(self, event, limit: int = 300) -> str:
        platform = str(event.get_platform() or "")
        mid = ""
        try:
            for segment in event.get_message() or []:
                if not isinstance(segment, dict) or segment.get("type") != "reply":
                    continue
                data = segment.get("data") or {}
                raw = str(data.get("text") or "").strip()
                if not raw:
                    content = data.get("content")
                    if isinstance(content, list):
                        raw = "".join(
                            str(seg.get("data", {}).get("text") or "") if isinstance(seg, dict) else str(seg)
                            for seg in content
                        ).strip()
                    elif content:
                        raw = str(content).strip()
                if raw:
                    return raw[:limit]
                mid = str(data.get("id") or data.get("message_id") or "")
                break
        except Exception:
            return ""
        if not mid:
            return ""
        self_ids = self._self_identity_ids(event)
        try:
            transcript = getattr(self.sdk, "transcript", None)
            if transcript is not None and hasattr(transcript, "get"):
                rows = []
                key_fn = getattr(transcript, "session_key_from_event", None)
                if callable(key_fn):
                    try:
                        key = key_fn(event)
                        rows = await asyncio.wait_for(asyncio.to_thread(transcript.get, key, 200), timeout=2.0) or []
                    except Exception:
                        rows = []
                for row in reversed(rows):
                    if not isinstance(row, dict):
                        continue
                    if str(row.get("event_id") or "") != mid:
                        continue
                    text = str(row.get("text") or "").strip()
                    if not text:
                        break
                    role = str(row.get("role") or "")
                    if role in ("bot", "assistant"):
                        sender = str(row.get("sender") or "")
                        if not sender:
                            meta = row.get("meta") if isinstance(row.get("meta"), dict) else {}
                            sender = str(meta.get("self_id") or "")
                        if not sender or sender in self_ids:
                            return texts.t("quote_is_own_prev", content=utils.truncate(text, limit))
                        name = self._bot_name(platform, sender)
                        label = f"{name}({sender})[bot]" if name else f"({sender})[bot]"
                        return utils.truncate(f"{label}: {text}", limit)
                    return text[:limit]
        except Exception as e:
            self.logger.debug(f"quote local lookup failed: {e}")
        if platform:
            try:
                adapter = self.sdk.adapter.get(platform)
                result = None
                if adapter is not None and hasattr(adapter, "call_api"):
                    kwargs = {"message_id": mid}
                    try:
                        account = str(event.get_self_account_id() or "")
                    except Exception:
                        account = ""
                    if account:
                        kwargs["_account_id"] = account
                    result = await adapter.call_api("get_msg", **kwargs)
                payload = result if isinstance(result, dict) else {}
                msg = payload.get("message")
                sender = payload.get("sender") or {}
                nick = ""
                if isinstance(sender, dict):
                    nick = str(sender.get("nickname") or sender.get("card") or "")
                if isinstance(msg, list):
                    text = "".join(
                        str(s.get("data", {}).get("text") or "") if isinstance(s, dict) else str(s) for s in msg
                    ).strip()
                else:
                    text = str(msg or "").strip()
                if not text:
                    text = str(payload.get("raw_message") or "").strip()
                if text:
                    return (f"{nick}：{text}" if nick else text)[:limit]
            except Exception as e:
                self.logger.debug(f"quote fetch failed: {e}")
        return ""

    @staticmethod
    def _has_reply_segment(event) -> bool:
        try:
            return any(isinstance(seg, dict) and seg.get("type") == "reply" for seg in (event.get_message() or []))
        except Exception:
            return False

    async def _quote_targets_me(self, event) -> bool:
        platform = str(event.get_platform() or "")
        self_ids = self._self_identity_ids(event)
        mid = ""
        try:
            for segment in event.get_message() or []:
                if not isinstance(segment, dict) or segment.get("type") != "reply":
                    continue
                data = segment.get("data") or {}
                sender = data.get("sender")
                if isinstance(sender, dict):
                    uid = str(sender.get("user_id") or sender.get("id") or "")
                    if uid:
                        return uid in self_ids
                mid = str(data.get("id") or data.get("message_id") or "")
                if mid:
                    break
        except Exception:
            return False
        if not mid or not platform or not self_ids:
            return False
        try:
            adapter = self.sdk.adapter.get(platform)
            if adapter is None or not hasattr(adapter, "call_api"):
                return False
            result = await adapter.call_api("get_msg", message_id=mid)
            payload = result if isinstance(result, dict) else {}
            sender = payload.get("sender")
            uid = ""
            if isinstance(sender, dict):
                uid = str(sender.get("user_id") or "")
            if not uid:
                uid = str(payload.get("user_id") or "")
            return bool(uid) and uid in self_ids
        except Exception as e:
            self.logger.debug(f"quote sender fetch failed: {e}")
            return False

    @staticmethod
    def _extract_images(event) -> list[str]:
        urls: list[str] = []
        try:
            for segment in event.get_message() or []:
                if not isinstance(segment, dict) or segment.get("type") != "image":
                    continue
                data = segment.get("data") or {}
                url = str(data.get("url") or data.get("file") or "")
                if url.startswith(("http://", "https://", "file://", "base64://")):
                    urls.append(url)
        except Exception:
            urls = []
        return urls[:3]

    async def _resolve_event_images(self, event) -> list[str]:
        """图片源：优先消息段直传 URL/路径；仅含 file_id 的段经事件文件模型解析成本地路径。"""
        urls: list[str] = []
        segments: list = []
        missing = False
        try:
            segments = [
                segment
                for segment in (event.get_message() or [])
                if isinstance(segment, dict) and segment.get("type") == "image"
            ]
        except Exception:
            segments = []
        for segment in segments:
            data = segment.get("data") or {}
            url = str(data.get("url") or data.get("file") or "")
            if url.startswith(("http://", "https://", "file://", "base64://")):
                urls.append(url)
            else:
                missing = True
        if missing and len(urls) < min(3, max(1, len(segments))):
            getter = getattr(event, "get_files", None)
            if callable(getter):
                try:
                    records = await asyncio.wait_for(getter(type="path"), timeout=12.0)
                except Exception as e:
                    self.logger.debug(f"image file resolve failed: {e}")
                    records = []
                image_records = [
                    record
                    for record in (records if isinstance(records, list) else [])
                    if isinstance(record, dict) and record.get("segment_type") == "image"
                ]
                if len(image_records) == len(segments):
                    slots: list[str] = []
                    for segment, record in zip(segments, image_records):
                        data = segment.get("data") or {}
                        url = str(data.get("url") or data.get("file") or "")
                        if url.startswith(("http://", "https://", "file://", "base64://")):
                            slots.append(url)
                            continue
                        path = str(record.get("path") or "") if not record.get("error") else ""
                        if path:
                            slots.append(path)
                    urls = slots
                else:
                    for record in image_records:
                        path = str(record.get("path") or "") if not record.get("error") else ""
                        if path and path not in urls:
                            urls.append(path)
        return [url for url in dict.fromkeys(urls) if url][:3]

    async def _ingest_event_files(self, event, chat_key: str) -> str:
        try:
            raw_files = getattr(event, "files", None) or []
        except Exception:
            raw_files = []
        getter = getattr(event, "get_files", None)
        if not raw_files or not callable(getter):
            return ""
        try:
            records = await asyncio.wait_for(getter(type="path"), timeout=12.0)
        except Exception as e:
            self.logger.debug(f"attachment resolve failed: {e}")
            return ""
        if not isinstance(records, list):
            return ""
        from ...tools_builtin.files import _ensure_quota, sandbox_root

        ctx = ToolContext(main=self, config=self.cfg, chat_key=chat_key)
        root = sandbox_root(ctx) / "uploads"
        root.mkdir(parents=True, exist_ok=True)
        saved: list[str] = []
        for record in records[:8]:
            if not isinstance(record, dict) or record.get("error"):
                continue
            name = str(record.get("name") or "attachment")
            safe = re.sub(r"[^A-Za-z0-9._\-\u4e00-\u9fff]+", "_", name).strip("._") or "attachment"
            source = Path(str(record.get("path") or ""))
            if not source.is_file():
                continue
            target = root / safe
            index = 2
            while target.exists():
                target = root / f"{Path(safe).stem}-{index}{Path(safe).suffix}"
                index += 1
            try:
                content = await asyncio.to_thread(source.read_bytes)
                _ensure_quota(ctx, len(content), target=target)
                await asyncio.to_thread(target.write_bytes, content)
            except Exception as e:
                self.logger.debug(f"attachment copy failed ({name}): {e}")
                continue
            file_id = str(record.get("file_id") or "")
            saved.append(f"- {name} -> uploads/{target.name}" + (f" (file_id={file_id})" if file_id else ""))
        if not saved:
            return ""
        return texts.t("attachment_sandbox_note", files="\n".join(saved))

    def _collect_segments(self, segs, texts: list, targets: list, depth: int = 0) -> None:
        if depth > 4:
            return
        for seg in segs or []:
            if not isinstance(seg, dict):
                continue
            stype = seg.get("type")
            data = seg.get("data") if isinstance(seg.get("data"), dict) else {}
            if stype in ("mention", "at"):
                uid = str(data.get("user_id") or data.get("qq") or "")
                if uid:
                    targets.append(uid)
            elif stype == "text":
                txt = str(data.get("text") or "")
                if txt.strip():
                    texts.append(txt.strip())
            inner = data.get("content")
            if isinstance(inner, list):
                self._collect_segments(inner, texts, targets, depth + 1)
            elif isinstance(inner, str) and inner.strip() and stype in ("forward", "node"):
                texts.append(inner.strip())

    def _forward_payload(self, event) -> tuple[str, list]:
        texts: list = []
        targets: list = []
        try:
            self._collect_segments(event.get_message() or [], texts, targets)
        except Exception:
            return "", []
        return chr(10).join(texts), list(dict.fromkeys(targets))
