"""配置域 API 共用定义。"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import re
import zipfile
from dataclasses import fields as dc_fields
from pathlib import Path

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

_SENSITIVE_KEY_RE = re.compile(r"api[_-]?key|apikey|secret|token|password|authorization", re.I)
_SENSITIVE_MARK = "«removed»"
TRANSLATE_CACHE_PREFIX = "QvQChat:translate:"
TRANSLATE_LANGUAGES = {"zh-CN": "简体中文", "zh-TW": "繁體中文", "ja": "日本語", "ru": "Русский"}


def _sanitize_value(value):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if isinstance(k, str) and _SENSITIVE_KEY_RE.search(k) and v not in (None, "", [], {}):
                out[k] = _SENSITIVE_MARK
            else:
                out[k] = _sanitize_value(v)
        return out
    if isinstance(value, list):
        return [_sanitize_value(v) for v in value]
    return value


def _sanitize_payload(payload: dict) -> dict:
    return _sanitize_value(payload)
