"""工具目录检索：分词、轻量 BM25 排序、摘要与 token 估算。"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from typing import Any

from ..engine.tokens import count_tokens

TOOL_SEARCH_NAME = "tool_search"

_WORD_RE = re.compile(r"[a-z0-9_]+")
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]+")

# 中文查询词的轻量英文扩展：大多数工具描述以英文为主，
# 本地检索在中文输入下也能命中对应能力。
QUERY_HINTS: dict[str, str] = {
    "截图": "screenshot screen capture",
    "截屏": "screenshot screen capture",
    "屏幕": "screen monitor display screenshot",
    "桌面": "desktop screen computer",
    "鼠标": "mouse click cursor",
    "点击": "click mouse",
    "键盘": "keyboard key press type",
    "输入": "type input text",
    "剪贴板": "clipboard copy paste",
    "发消息": "send message",
    "发送": "send message",
    "消息": "message send",
    "搜索": "search web query",
    "查询": "search query get",
    "联网": "web search fetch",
    "网页": "web fetch page",
    "网址": "web url fetch",
    "天气": "weather forecast",
    "图片": "image picture",
    "画图": "render image draw picture",
    "绘图": "render image draw",
    "表情包": "sticker meme emoji",
    "语音": "tts voice audio speak",
    "音频": "audio voice tts",
    "视频": "video",
    "文件": "file read write list",
    "目录": "directory list files",
    "命令": "command shell run",
    "终端": "command shell terminal",
    "代码": "python code run",
    "定时": "schedule task cron",
    "任务": "task schedule todo",
    "提醒": "reminder schedule task",
    "记忆": "memory recall remember",
    "知识": "knowledge search",
    "文档": "docs documentation search",
    "待办": "todo task",
    "技能": "skill load",
    "流程": "flow workflow",
    "子智能体": "agent spawn subagent",
    "子代理": "agent spawn subagent",
    "翻译": "translate",
    "删除": "delete remove",
    "创建": "create add",
    "编辑": "edit update",
    "读取": "read",
    "保存": "save write",
    "打开": "open",
    "状态": "status info",
}


def schema_name(schema: Any) -> str:
    if not isinstance(schema, dict):
        return ""
    function = schema.get("function")
    if not isinstance(function, dict):
        return ""
    return str(function.get("name") or "")


def schema_description(schema: Any) -> str:
    if not isinstance(schema, dict):
        return ""
    function = schema.get("function")
    if not isinstance(function, dict):
        return ""
    return str(function.get("description") or "")


def schema_parameters(schema: Any) -> dict[str, Any]:
    if not isinstance(schema, dict):
        return {}
    function = schema.get("function")
    if not isinstance(function, dict):
        return {}
    parameters = function.get("parameters")
    if not isinstance(parameters, dict):
        return {}
    properties = parameters.get("properties")
    return properties if isinstance(properties, dict) else {}


def schema_required(schema: Any) -> set[str]:
    if not isinstance(schema, dict):
        return set()
    function = schema.get("function")
    if not isinstance(function, dict):
        return set()
    parameters = function.get("parameters")
    if not isinstance(parameters, dict):
        return set()
    required = parameters.get("required")
    if not isinstance(required, list):
        return set()
    return {str(item) for item in required}


def schema_tokens(schema: Any) -> int:
    try:
        raw = json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        raw = str(schema)
    return int(count_tokens(raw))


def schemas_tokens(schemas: list[dict]) -> int:
    return sum(schema_tokens(schema) for schema in schemas)


def tool_source(name: str) -> str:
    if name.startswith("eco_"):
        return "eco"
    if name.startswith("mcp_"):
        return "mcp"
    if name.startswith(("ext_", "plugin_")):
        return "extension"
    return "builtin"


def tokenize(value: Any) -> list[str]:
    text = str(value or "").lower()
    tokens: list[str] = []
    for word in _WORD_RE.findall(text):
        tokens.append(word)
        if "_" in word:
            for part in word.split("_"):
                if part and part != word:
                    tokens.append(part)
    for run in _CJK_RE.findall(text):
        tokens.extend(list(run))
        if len(run) > 1:
            tokens.extend(run[index : index + 2] for index in range(len(run) - 1))
    return tokens


def expand_query(text: str) -> str:
    raw = str(text or "")
    if not raw:
        return ""
    extras = [words for key, words in QUERY_HINTS.items() if key in raw]
    if not extras:
        return raw
    return raw + " " + " ".join(extras)


def _localized_text(name: str) -> str:
    try:
        from ..shared import texts

        parts: list[str] = []
        for suffix in ("name", "desc"):
            entry = texts.STRINGS.get(f"tool.{name}.{suffix}")
            if isinstance(entry, dict):
                for lang in ("zh-CN", "zh-TW", "en"):
                    value = entry.get(lang)
                    if value:
                        parts.append(str(value))
        return " ".join(parts)
    except Exception:
        return ""


def summarize_tool(schema: Any) -> dict[str, Any]:
    name = schema_name(schema)
    desc = " ".join(schema_description(schema).split())
    summary = desc[:140] + ("…" if len(desc) > 140 else "")
    required = schema_required(schema)
    params = [f"{key}*" if key in required else str(key) for key in list(schema_parameters(schema))[:12]]
    return {"name": name, "summary": summary, "source": tool_source(name), "parameters": params}


class ToolSearchIndex:
    """候选工具 schema 的轻量 BM25 索引（不依赖外部库，中英文查询均可命中）。"""

    def __init__(self, schemas: list[dict]):
        self.by_name: dict[str, dict] = {}
        self._docs: list[tuple[str, Counter[str], int]] = []
        self._df: Counter[str] = Counter()
        for schema in schemas:
            name = schema_name(schema)
            if not name or name == TOOL_SEARCH_NAME or name in self.by_name:
                continue
            self.by_name[name] = schema
            description = schema_description(schema)
            localized = _localized_text(name)
            props = schema_parameters(schema)
            param_parts: list[str] = []
            for pname, pmeta in props.items():
                param_parts.append(str(pname))
                if isinstance(pmeta, dict):
                    param_parts.append(str(pmeta.get("description") or ""))
            counter: Counter[str] = Counter()
            for token in tokenize(name):
                counter[token] += 4
            for token in tokenize(description):
                counter[token] += 1
            for token in tokenize(localized):
                counter[token] += 1
            for token in tokenize(" ".join(param_parts)):
                counter[token] += 2
            length = sum(counter.values())
            self._docs.append((name, counter, length))
            for token in counter:
                self._df[token] += 1
        count = len(self._docs) or 1
        self._idf: dict[str, float] = {
            token: math.log(1.0 + (count - df + 0.5) / (df + 0.5)) for token, df in self._df.items()
        }
        self._avgdl = sum(item[2] for item in self._docs) / count if self._docs else 1.0

    def search(self, query: str, limit: int = 5) -> list[dict]:
        text = str(query or "").strip()
        if not text or not self._docs:
            return []
        query_tokens = Counter(tokenize(expand_query(text)))
        q_lower = text.lower()
        k1, b = 1.2, 0.75
        scored: list[tuple[float, str]] = []
        for name, counter, length in self._docs:
            score = 0.0
            for token, qcount in query_tokens.items():
                tf = counter.get(token, 0)
                if not tf:
                    continue
                idf = self._idf.get(token, 0.0)
                denom = tf + k1 * (1.0 - b + b * length / self._avgdl)
                score += idf * tf * (k1 + 1.0) / denom * (1.0 + min(qcount - 1, 2) * 0.15)
            if not score:
                continue
            name_lower = name.lower()
            if q_lower and q_lower in name_lower:
                score += 6.0 + (4.0 if q_lower == name_lower else 0.0)
            if score > 0:
                scored.append((score, name))
        scored.sort(key=lambda item: (-item[0], item[1]))
        limit = max(1, int(limit or 5))
        return [self.by_name[name] for _, name in scored[:limit]]

    def find(self, name: str) -> dict | None:
        return self.by_name.get(str(name or ""))


def search_tool_catalog(schemas: list[dict], query: str, limit: int = 5) -> list[dict]:
    return ToolSearchIndex(schemas).search(query, limit)


def search_tool_summaries(schemas: list[dict], query: str, limit: int = 5) -> list[dict[str, Any]]:
    return [summarize_tool(schema) for schema in search_tool_catalog(schemas, query, limit)]
