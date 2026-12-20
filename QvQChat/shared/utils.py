from __future__ import annotations

import ast
import asyncio
import hashlib
import inspect
import json
import re
import time
import uuid
from datetime import datetime, timedelta
from typing import Any

TEXT_LIMIT = 4000
OUTPUT_LIMIT = 8000

REPLY_PREFERENCE = ("Markdown", "Html", "Text")


_ARMW_LOCKS: dict[str, asyncio.Lock] = {}


async def storage_aupdate(sdk: Any, key: str, fn, default: Any) -> Any:
    """storage 键级读改写：同键串行、跨键并行。

    :param sdk: [Any] SDK 实例
    :param key: [str] 存储键
    :param fn: [Callable[[Any], Any]] 接收当前值并返回新值
    :param default: [Any] 键不存在时的默认值
    :return: Any fn 的返回值
    """
    lock = _ARMW_LOCKS.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _ARMW_LOCKS[key] = lock
    async with lock:
        new = fn(await sdk.storage.aget(key, default))
        await sdk.storage.aset(key, new)
        return new


_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}
_DELAY_RE = re.compile(r"^(\d+)\s*([smhd])$", re.IGNORECASE)
_WEEKDAY_ZH = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")

OUTPUT_TAG_RE = re.compile(r"^\[\[(转发|直发)\]\]\s*")
SKIP_TAG_RE = re.compile(r"^\[\[(?:不回复|skip)\]\]$", re.IGNORECASE)
STRAY_TAG_RE = re.compile(r"^\s*\[\[?(转发|直发)\]\]?\s*", re.MULTILINE)
STRAY_TAG_INLINE_RE = re.compile(r"\[\[(转发|直发)\]\]")


_MARKER_WIDTH_TRANS = str.maketrans(
    {
        "（": "[",
        "）": "]",
        "【": "[",
        "】": "]",
        "［": "[",
        "］": "]",
    }
)


def marker_normalized(text: str) -> str:
    """投递标记识别副本：全角括号归一为半角（等长替换，字符 span 与原文对齐）。"""
    return str(text or "").translate(_MARKER_WIDTH_TRANS)


def similar_text(a: str, b: str) -> bool:
    """判断两段文本是否近似：忽略空白大小写后全等，或短文本被长文本包含且长度占比不低于三分之一。"""
    na = "".join(str(a).lower().split())
    nb = "".join(str(b).lower().split())
    if not na or not nb:
        return False
    if na == nb:
        return True
    return (na in nb and len(na) * 3 >= len(nb)) or (nb in na and len(nb) * 3 >= len(na))


def content_text(content: Any, sep: str = " ") -> str:
    """消息 content（str 或 parts list）→ 纯文本：只取 ``type=="text"`` 的 dict 项。"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return sep.join(str(p.get("text") or "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return str(content or "")


def sub_marker_pattern(pattern, text: str, repl: str = "") -> str:
    """在归一化副本上匹配标记正则，按等长 span 将替换应用到原文。

    :param pattern: [re.Pattern] 标记正则（半角括号形态）
    :param text: [str] 原始文本
    :param repl: [str] 替换内容 (默认: "")
    :return: [str] 处理后的原文
    """
    norm = marker_normalized(text)
    out = text
    for m in reversed(list(pattern.finditer(norm))):
        out = out[: m.start()] + repl + out[m.end() :]
    return out


def is_skip_reply(reply: str) -> bool:
    """整条回复是否为自主跳过标记（[[不回复]]/[[skip]]/空占位，允许首尾空白）。"""
    text = marker_normalized(str(reply or "").strip())
    if text in ("[空]", "(空)"):
        return True
    return bool(SKIP_TAG_RE.match(text))


def strip_output_tag(reply: str) -> tuple[str, bool | None]:
    """剥离开头的 [[转发]]/[[直发]] 标签。"""
    tag = OUTPUT_TAG_RE.match(marker_normalized(reply))
    if not tag:
        return reply, None
    return reply[tag.end() :].strip(), tag.group(1) == "转发"


def strip_stray_tags(text: str) -> str:
    """清扫正文中残留的投递标签（双括号任意位置、单括号独占一行）。"""
    text = sub_marker_pattern(STRAY_TAG_INLINE_RE, str(text or ""))
    text = sub_marker_pattern(STRAY_TAG_RE, text)
    return text.strip()


MEDIA_TAG = r"(?:语音|声音|voice|audio|表情包|贴图|表情|sticker|图片|照片|相片|image|pic|视频|video|文件|file)"
FAKE_MEDIA_PREFIX_RE = re.compile(rf"^\s*[\[［（(【]\s*{MEDIA_TAG}\s*[\]］）)】]\s*[:：]?\s*", re.IGNORECASE)


def strip_fake_media_prefix(reply: str) -> str:
    """剥掉开头的假媒体标记（[语音]/[表情包]/（图片）等），只处理行首形态。"""
    text = str(reply or "")
    prev = None
    while prev != text:
        prev = text
        stripped = sub_marker_pattern(FAKE_MEDIA_PREFIX_RE, text)
        if stripped == text:
            break
        text = stripped
    return text.strip()


FAKE_CLAIM_RE = re.compile(
    rf"^[（(【\[]?\s*{MEDIA_TAG}?\s*"
    r"(合成语音后发送|语音合成后发送|合成语音中|语音合成中|稍后语音发送|录好后再发|"
    r"已发出去|已发送|已发|发送成功|发出去啦|发出去咯|发好了|sent)"
    r"\s*[！!。~～]?\s*[）)】\]]?$",
    re.IGNORECASE,
)
FAKE_LABEL_RE = re.compile(
    rf"^[\[［（(【]\s*{MEDIA_TAG}\s*[\]］）)】]\s*[:：]?[。.!！~～]?\s*$",
    re.IGNORECASE,
)


def strip_fake_media_claims(reply: str) -> str:
    """剥掉整行仅为假媒体声明/裸标记的行（（语音已发）/语音合成中！/[表情包] 等），保留其它内容。"""
    text = str(reply or "")
    prev = None
    while prev != text:
        prev = text
        text = "\n".join(
            line
            for line in text.splitlines()
            if not FAKE_CLAIM_RE.match(line.strip()) and not FAKE_LABEL_RE.match(line.strip())
        )
    return text.strip()


def collapse_spaces(text: str) -> str:
    """规范化文本：剥首尾空白 + 连续空白（含换行/制表/全角空格）压成单空格。"""
    return re.sub(r"\s+", " ", str(text or "")).strip()


META_SECTION_RE = re.compile(
    r"^\s*(回复策略|回复思路|回复方案|分析[：:或]|思考[：:过]|策略[：:]|"
    r"让我(看看|想想|分析)|我(应该|打算|准备|需要)(先|再)?|本喵(先|再)?(看|想|分析))[^\n]{0,40}[：:、]"
)


def strip_meta_section(reply: str) -> str:
    """段级元文本剥离：首段是思考/策略/分析过程而后面还有正文时剥掉首段。"""
    text = str(reply or "").strip()
    if not text or "\n\n" not in text:
        return text
    parts = text.split("\n\n", 1)
    if META_SECTION_RE.match(parts[0]) and parts[1].strip():
        return parts[1].strip()
    return text


def now_ts() -> float:
    return time.time()


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def truncate(text: str, limit: int = TEXT_LIMIT) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n…(truncated, {len(text)} chars total)"


def decode_bytes(data: bytes) -> str:
    for encoding in ("utf-8", "gbk"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def to_text(result: Any, limit: int = TEXT_LIMIT) -> str:
    if result is None:
        return "ok"
    if isinstance(result, str):
        return truncate(result, limit)
    try:
        return truncate(json.dumps(result, ensure_ascii=False, default=str), limit)
    except (TypeError, ValueError):
        return truncate(str(result), limit)


def sanitize_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", str(name)).strip("_")
    if cleaned:
        return cleaned
    return "n" + hashlib.md5(str(name).encode("utf-8")).hexdigest()[:6]


def match_pattern(name: str, rules, star_all: bool = True) -> bool:
    """前缀通配匹配（收编，替代 Main/_match_tool_rules、tools/_allowed/_disabled_match 等重复实现）。"""
    for rule in rules or []:
        rule = str(rule)
        if rule.endswith("*"):
            if rule == "*" and not star_all:
                continue
            if name.startswith(rule[:-1]):
                return True
        elif rule == name:
            return True
    return False


def split_top_level(text: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    quote = ""
    for ch in text:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "'\"":
            quote = ch
            buf.append(ch)
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return [p for p in parts if p]


def _json_type(default: Any, annotation: str | None) -> str:
    if annotation:
        name = annotation.strip()
        if name.endswith("| None"):
            name = name[: -len("| None")].strip()
        elif name.startswith("None |"):
            name = name[len("None |") :].strip()
        if name.startswith("int"):
            return "integer"
        if name.startswith("float"):
            return "number"
        if name.startswith("bool"):
            return "boolean"
        if name.startswith("str"):
            return "string"
        if name.startswith(("list", "tuple", "set")):
            return "array"
        if name.startswith("dict"):
            return "object"
    if isinstance(default, bool):
        return "boolean"
    if isinstance(default, int):
        return "integer"
    if isinstance(default, float):
        return "number"
    if isinstance(default, (list, tuple)):
        return "array"
    if isinstance(default, dict):
        return "object"
    return "string"


def schema_from_signature(signature: str) -> dict:
    sig = signature.strip()
    if sig.startswith("(") and sig.endswith(")"):
        sig = sig[1:-1]
    properties: dict[str, Any] = {}
    required: list[str] = []
    for raw in split_top_level(sig):
        chunks = split_top_level(raw, "=")
        if len(chunks) >= 2:
            left = "=".join(chunks[:-1]).strip()
            has_default = True
            default_raw = chunks[-1].strip()
        else:
            left = raw.strip()
            has_default = False
            default_raw = ""
        type_chunks = split_top_level(left, ":")
        if len(type_chunks) >= 2:
            name_raw = type_chunks[0].strip()
            annotation = ":".join(type_chunks[1:]).strip()
        else:
            name_raw = left
            annotation = None
        if not name_raw or name_raw.startswith(("*", "/")):
            continue
        default: Any = None
        if has_default:
            try:
                default = ast.literal_eval(default_raw)
            except (ValueError, SyntaxError):
                default = default_raw
        name = sanitize_name(name_raw)
        prop: dict[str, Any] = {"type": _json_type(default, annotation)}
        if has_default:
            prop["default"] = default
        else:
            required.append(name)
        properties[name] = prop
    return {"type": "object", "properties": properties, "required": required}


def _cron_field_match(field: str, value: int, low: int, high: int) -> bool:
    for part in field.split(","):
        part = part.strip()
        if not part:
            continue
        step = 1
        if "/" in part:
            part, step_raw = part.split("/", 1)
            try:
                step = max(1, int(step_raw))
            except ValueError:
                continue
        part = part.strip()
        if part in ("*", "?", ""):
            start, end = low, high
        elif "-" in part:
            try:
                a, b = part.split("-", 1)
                start, end = int(a), int(b)
            except ValueError:
                continue
        else:
            try:
                start = int(part)
            except ValueError:
                continue
            end = start
        for candidate in range(start, end + 1, step):
            if candidate == value:
                return True
    return False


def cron_next(expr: str, from_ts: float) -> float:
    fields = expr.split()
    if len(fields) != 5:
        raise ValueError("cron expression needs 5 fields: minute hour day month weekday")
    minute_f, hour_f, dom_f, month_f, dow_f = fields
    day = datetime.fromtimestamp(from_ts).replace(hour=0, minute=0, second=0, microsecond=0)
    dom_restricted = dom_f not in ("*", "?")
    dow_restricted = dow_f not in ("*", "?")
    for _ in range(366 * 4 + 1):
        if _cron_field_match(month_f, day.month, 1, 12) and _day_matches(
            dom_f, dow_f, dom_restricted, dow_restricted, day
        ):
            for hour in range(24):
                if not _cron_field_match(hour_f, hour, 0, 23):
                    continue
                for minute in range(60):
                    if not _cron_field_match(minute_f, minute, 0, 59):
                        continue
                    ts = day.replace(hour=hour, minute=minute).timestamp()
                    if ts > from_ts:
                        return ts
        day = day + timedelta(days=1)
    raise ValueError("cron expression has no trigger within the next 4 years")


def _day_matches(dom_f: str, dow_f: str, dom_restricted: bool, dow_restricted: bool, day) -> bool:
    dom_ok = _cron_field_match(dom_f, day.day, 1, 31)
    dow_ok = _cron_field_match(dow_f, (day.weekday() + 1) % 7, 0, 6)
    if dom_restricted and dow_restricted:
        return dom_ok or dow_ok
    return dom_ok and dow_ok


def parse_schedule(text: str) -> dict:
    raw = text.strip()
    if not raw:
        raise ValueError("schedule is empty")
    low = raw.lower()
    if low.startswith("in:") or low.startswith("in "):
        body = raw[3:].strip()
        match = _DELAY_RE.match(body)
        if not match:
            raise ValueError("in format: in:30m / in:2h / in:1d")
        amount, unit = int(match.group(1)), match.group(2).lower()
        return {"type": "once", "delay": amount * _UNIT_SECONDS[unit]}
    if low.startswith("at:") or low.startswith("at "):
        body = raw[3:].strip()
        try:
            moment = datetime.strptime(body, "%Y-%m-%d %H:%M")
        except ValueError as e:
            raise ValueError("at format: at:2026-10-17 09:00") from e
        return {"type": "once", "at": moment.timestamp()}
    if low.startswith("every:") or low.startswith("every "):
        body = raw[6:].strip()
        match = _DELAY_RE.match(body)
        if not match:
            raise ValueError("every format: every:30m / every:2h / every:1d")
        amount, unit = int(match.group(1)), match.group(2).lower()
        seconds = amount * _UNIT_SECONDS[unit]
        if seconds < 60:
            raise ValueError("interval must be at least 60 seconds")
        return {"type": "interval", "seconds": seconds}
    if low.startswith("cron:") or low.startswith("cron "):
        expr = raw[5:].strip()
        fields = expr.split()
        if len(fields) != 5:
            raise ValueError("cron format: cron:minute hour day month weekday")
        return {"type": "cron", "expr": " ".join(fields)}
    fields = raw.split()
    if len(fields) == 5:
        return {"type": "cron", "expr": raw}
    raise ValueError("supported schedules: cron:m h dom mon dow / at:YYYY-MM-DD HH:MM / in:30m / every:2h")


def schedule_next(schedule: dict, from_ts: float) -> float:
    kind = schedule.get("type")
    if kind == "once":
        if "at" in schedule:
            return float(schedule["at"])
        return from_ts + float(schedule.get("delay", 0))
    if kind == "interval":
        return from_ts + float(schedule.get("seconds", 60))
    if kind == "cron":
        return cron_next(schedule["expr"], from_ts)
    raise ValueError(f"unknown schedule type: {kind}")


def format_ts(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%m-%d %H:%M")


def time_line() -> str:
    moment = datetime.now()
    return f"当前时间：{moment.strftime('%Y-%m-%d %H:%M:%S')}（{_WEEKDAY_ZH[moment.weekday()]}）"


def markdown_to_text(text: str) -> str:
    if not text:
        return text
    s = text
    s = re.sub(r"```[a-zA-Z0-9_-]*\n(.*?)```", lambda m: m.group(1), s, flags=re.S)
    s = re.sub(r"```(.*?)```", lambda m: m.group(1), s, flags=re.S)
    s = re.sub(r"`([^`\n]+)`", r"\1", s)
    s = re.sub(r"^[ \t]*\|?[ \t]*:?-{2,}[-| :]*$", "", s, flags=re.M)
    s = re.sub(r"^[ \t]*\|[ \t]*", "", s, flags=re.M)
    s = re.sub(r"\|[ \t]*$", "", s, flags=re.M)
    s = re.sub(r"^[ \t]*#{1,6}[ \t]*", "", s, flags=re.M)
    s = re.sub(r"\*\*\*([^*]+)\*\*\*", r"\1", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"\*([^*\n]+)\*", r"\1", s)
    s = re.sub(r"__([^_]+)__", r"\1", s)
    s = re.sub(r"~~([^~]+)~~", r"\1", s)
    s = re.sub(r"!?\[([^\]]*)\]\(([^)\s]+)\)", r"\1(\2)", s)
    s = re.sub(r"^[ \t]*>[ \t]?", "", s, flags=re.M)
    s = re.sub(r"^[ \t]*([-*_][ \t]*){3,}$", "", s, flags=re.M)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def split_reply_sections(text: str, max_nodes: int = 12, min_nodes: int = 2) -> list[str]:
    body = text.strip()
    if not body:
        return []
    blocks = re.split(r"\n(?=#{1,6} )", body)
    sections: list[str] = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        if len(block) > 600:
            for chunk in re.split(r"\n{2,}", block):
                piece = chunk.strip()
                if piece:
                    sections.append(piece)
        else:
            sections.append(block)
    if not sections:
        sections = [body]
    if len(sections) < min_nodes:
        only = sections[0]
        parts = [p.strip() for p in re.split(r"\n{2,}", only) if p.strip()]
        if len(parts) >= min_nodes:
            sections = parts
    if len(sections) < min_nodes:
        only = sections[0]
        step = max(200, (len(only) + min_nodes - 1) // min_nodes)
        sections = [only[i : i + step].strip() for i in range(0, len(only), step)]
        sections = [s for s in sections if s]
    if len(sections) > max_nodes:
        merged_tail = "\n\n".join(sections[max_nodes - 1 :])
        sections = sections[: max_nodes - 1] + [merged_tail]
    return sections


def build_forward_nodes(sections: list[str], nickname: str = "", user_id: str = "") -> list[dict]:
    cleaned = [str(s).strip() for s in sections if s and str(s).strip()]
    nodes: list[dict] = []
    for section in cleaned:
        nodes.append(
            {
                "type": "node",
                "data": {
                    "user_id": str(user_id),
                    "nickname": str(nickname),
                    "uin": str(user_id),
                    "nick": str(nickname),
                    "content": [{"type": "text", "data": {"text": section}}],
                },
            }
        )
    return nodes


def account_api_kwarg(adapter) -> str:
    """适配器 call_api 的账户参数名：按签名探测（生态与框架文档不一致）。"""
    try:
        params = inspect.signature(adapter.call_api).parameters
    except (TypeError, ValueError):
        return "account_id"
    if "_account_id" in params:
        return "_account_id"
    return "account_id"


def resolve_account_name(adapter, account_id: str) -> str:
    """把稳定 user_id（数字）映射回账户配置名；映射不到原样返回。"""
    acct = str(account_id or "").strip()
    if not acct:
        return acct
    try:
        accounts = adapter.accounts
        if not isinstance(accounts, dict):
            return acct
        if acct in accounts:
            return acct
        bot_ids = getattr(adapter, "_bot_ids", None)
        if isinstance(bot_ids, dict):
            for name, bot_id in bot_ids.items():
                if str(bot_id or "") == acct:
                    return str(name)
        getter = getattr(adapter, "_get_bot_id", None)
        for name, cfg in accounts.items():
            bot_id = ""
            if callable(getter):
                try:
                    bot_id = str(getter(name) or "")
                except Exception:
                    bot_id = ""
            if not bot_id:
                bot_id = str(getattr(cfg, "bot_id", "") or "")
            if bot_id == acct:
                return str(name)
    except Exception:
        pass
    return acct


async def call_adapter_endpoint(adapter, endpoint: str, account: str = "", **kwargs):
    """按账户绑定调用适配器 API：account 非空时绑账户参数（解析失败回退默认账户）。"""
    acct = str(account or "").strip()
    if not acct:
        return await adapter.call_api(endpoint, **kwargs)
    acct = resolve_account_name(adapter, acct)
    kwarg = account_api_kwarg(adapter)
    try:
        return await adapter.call_api(endpoint, **{kwarg: acct}, **kwargs)
    except (TypeError, ValueError):
        return await adapter.call_api(endpoint, **kwargs)


def _send_failed(result) -> bool:

    return isinstance(result, dict) and str(result.get("status") or "") == "failed"


async def deliver_forward(
    adapter,
    target_type: str,
    target_id: str,
    sections: list,
    sends,
    nickname: str = "",
    user_id: str = "",
    account: str = "",
) -> str:

    cleaned = [str(s).strip() for s in sections if s and str(s).strip()]
    if not cleaned or adapter is None or "MergeForward" not in set(sends or ()):
        return ""
    nodes = build_forward_nodes(cleaned, nickname=nickname, user_id=user_id)
    try:
        chain = adapter.Send
        if account:
            chain = chain.Using(account)
        chain = chain.To(target_type, target_id)
        result = await chain.MergeForward(nodes)
        if not _send_failed(result):
            return "forward"
    except Exception:
        pass
    return ""


def bigrams(text: str) -> set[str]:
    cleaned = re.sub(r"[\s\W_]+", "", str(text).lower())
    if len(cleaned) < 2:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


def overlap_score(query: str, content: str) -> float:
    q = bigrams(query)
    if not q:
        return 0.0
    c = bigrams(content)
    if not c:
        return 0.0
    return len(q & c) / len(q)


def image_data_url(url: str, max_bytes: int = 6 * 1024 * 1024) -> str:
    """本地图片路径 → base64 data URL；http(s)/data: 原样返回。"""
    text = str(url or "").strip()
    if not text or text.startswith(("http://", "https://", "data:")):
        return text
    path = text[7:] if text.startswith("file://") else text
    try:
        from pathlib import Path as _Path

        file = _Path(path)
        if not file.is_file() or file.stat().st_size > max_bytes:
            return text
        import base64 as _base64

        suffix = file.suffix.lower().lstrip(".") or "png"
        if suffix == "jpg":
            suffix = "jpeg"
        return f"data:image/{suffix};base64," + _base64.b64encode(file.read_bytes()).decode()
    except Exception:
        return text


async def run_process(
    args: str | list[str],
    cwd: str | None = None,
    timeout: float = 30.0,
    shell: bool = False,
) -> dict:
    try:
        if shell:
            proc = await asyncio.create_subprocess_shell(
                str(args),
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
        else:
            proc = await asyncio.create_subprocess_exec(
                *args,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
    except (OSError, ValueError) as e:
        return {"code": -1, "output": f"failed to spawn process: {e}"}
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        code = proc.returncode
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        return {"code": -1, "output": f"process timed out after {timeout}s and was terminated"}
    output = decode_bytes(out) if out else ""
    return {"code": code if code is not None else -1, "output": truncate(output, OUTPUT_LIMIT)}


def module_version() -> str:
    """本模块版本号（状态卡显示用）。"""
    from importlib.metadata import version as _v

    try:
        return _v("ErisPulse-QvQChat")
    except Exception:
        from .version import __version__

        return __version__
