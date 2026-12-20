"""配置 API：界面文本翻译。"""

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
    TRANSLATE_MAX_OUTPUT_TOKENS,
)
from ...engine.base import ChatRequest, TaskSpec
from ...extensions.host import POLICY_CONFIG_KEYS
from .common import TRANSLATE_CACHE_PREFIX, TRANSLATE_LANGUAGES


class TranslateApiMixin(DashboardHost):
    async def translate_items(self, request):
        """把界面文本翻译到指定语言；按内容摘要缓存，未变化的文本不重复翻译。"""
        body = await request.json()
        lang = str((body or {}).get("lang") or "")
        items = (body or {}).get("items")
        if not isinstance(items, list):
            return ({"error": "items required"}, 400)
        originals: dict[str, str] = {}
        cleaned: list[tuple[str, str]] = []
        for item in items[:TRANSLATE_ITEMS_MAX]:
            if not isinstance(item, dict):
                continue
            ident = str(item.get("id") or "")
            text = str(item.get("text") or "").strip()[:TRANSLATE_TEXT_MAX_CHARS]
            if not ident or not text:
                continue
            originals[ident] = text
            cleaned.append((ident, text))
        language = TRANSLATE_LANGUAGES.get(lang)
        if not language or not bool(getattr(self.main.cfg, "ui_auto_translate", True)):
            return {"ok": True, "enabled": False, "translations": originals}
        cache_key = TRANSLATE_CACHE_PREFIX + lang
        cache = await self.sdk.storage.aget(cache_key, {})
        if not isinstance(cache, dict):
            cache = {}
        translations: dict[str, str] = {}
        pending: list[tuple[str, str, str]] = []
        for ident, text in cleaned:
            digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]
            cached = cache.get(digest)
            if isinstance(cached, str) and cached:
                translations[ident] = cached
            else:
                pending.append((ident, digest, text))
        if pending:
            unique = {digest: text for _, digest, text in pending}
            translated = await self._translate_batch(language, unique)
            for ident, digest, text in pending:
                value = translated.get(digest) or text
                translations[ident] = value
                if translated.get(digest):
                    cache[digest] = value
            if len(cache) > TRANSLATE_CACHE_MAX:
                cache = dict(list(cache.items())[-TRANSLATE_CACHE_MAX:])
            await self.sdk.storage.aset(cache_key, cache)
        return {"ok": True, "enabled": True, "translations": translations}

    async def _translate_batch(self, language: str, items: dict[str, str]) -> dict[str, str]:
        pool = getattr(self.main, "pool", None)
        if pool is None or not items:
            return {}
        request = ChatRequest(
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"Translate the string values of the JSON object into {language}. "
                        "Keep code identifiers, tool names, URLs and placeholders unchanged. "
                        "Return ONLY a JSON object with the same keys and translated values."
                    ),
                },
                {"role": "user", "content": json.dumps(items, ensure_ascii=False)},
            ],
            temperature=0.1,
            max_tokens=TRANSLATE_MAX_OUTPUT_TOKENS,
        )
        try:
            async def invoke():
                dispatch = getattr(pool, "dispatch", None)
                if callable(dispatch):
                    return await asyncio.wait_for(
                        dispatch(TaskSpec(kind="translate", prefer="cheap"), request),
                        timeout=TRANSLATE_TIMEOUT_SECS,
                    )
                return await asyncio.wait_for(pool.chat(request), timeout=TRANSLATE_TIMEOUT_SECS)

            execution = getattr(self.main, "execution", None)
            if execution is not None:
                response = await execution.run_auxiliary(
                    invoke,
                    origin="dashboard",
                    kind="translate",
                    text=f"界面翻译: {language}",
                )
            else:
                response = await invoke()
            return self._extract_translation_json(getattr(response, "content", "") or "")
        except Exception as e:
            self.main.logger.debug(f"translate failed: {e}")
            return {}

    @staticmethod
    def _extract_translation_json(text: str) -> dict[str, str]:
        raw = str(text or "").strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
        start = raw.find("{")
        end = raw.rfind("}")
        if start < 0 or end <= start:
            return {}
        try:
            data = json.loads(raw[start : end + 1])
        except json.JSONDecodeError:
            return {}
        if not isinstance(data, dict):
            return {}
        return {
            str(key): str(value)
            for key, value in data.items()
            if isinstance(key, str) and isinstance(value, str) and value.strip()
        }
