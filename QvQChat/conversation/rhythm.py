"""投递节奏引擎与结构感知信号。"""

from __future__ import annotations

import random
import re

SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？!?…~])")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
TABLE_RE = re.compile(r"^\s*\|.*\|\s*$")
OLIST_RE = re.compile(r"^\s*\d+\.\s*")
HEAD_RE = re.compile(r"^#{1,6}\s")
REPORT_TONE_RE = re.compile(r"(综上|总结|汇总|如下|以上|报告完毕|一览|概览|清单)")

STRUCTURE_FORWARD_RATIO = 0.4

_TOOL_SIGNAL_CAP = 0.15
_TOOL_SIGNAL_STEP = 0.03
_LONG_TEXT_SIGNAL = 0.10
_LONG_TEXT_CHARS = 600
_REPORT_TONE_SIGNAL = 0.10

DEFAULT_PROFILE: dict = {
    "sentence_split": False,
    "sentence_max": 80,
    "typing_speed": 25.0,
    "split_jitter": 0.35,
    "total_delay_cap": 20.0,
    "base_delay": 1.2,
    "min_delay": 0.5,
    "max_delay": 6.0,
    "min_length": 120,
    "max_parts": 6,
    "humanize": True,
    "pause_chance": 0.12,
    "burst_chance": 0.15,
    "short_reply_chars": 60,
    "short_reply_scale": 0.6,
}


def as_float(value, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def as_int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def split_sentences(paragraph: str, sentence_max: int) -> list[str]:
    """按句末标点（。！？!?…~）切句并贪心打包成不超过 sentence_max 的段。"""
    paragraph = str(paragraph or "")
    if not paragraph:
        return []
    if sentence_max <= 0 or len(paragraph) <= sentence_max:
        return [paragraph]
    pieces = [p for p in SENTENCE_SPLIT_RE.split(paragraph) if p]
    chunks: list[str] = []
    buf = ""
    for piece in pieces:
        if buf and len(buf) + len(piece) > sentence_max:
            chunks.append(buf)
            buf = piece
        else:
            buf += piece
    if buf:
        chunks.append(buf)
    return chunks


def plan_segments(
    text: str, profile: dict | None = None, rng=random, allow_short_burst: bool = False
) -> list[tuple[str, float]]:
    """把回复切成 (文本, 发送前延迟) 序列，模拟真人分段节奏。"""
    cfg = dict(DEFAULT_PROFILE)
    cfg.update(dict(profile or {}))
    text = str(text or "")
    min_length = as_int(cfg.get("min_length"), 120)
    max_parts = max(1, as_int(cfg.get("max_parts"), 6))
    sentence_max = as_int(cfg.get("sentence_max"), 80)
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    if not paragraphs:
        return []
    merged: list[str] = []
    for part in paragraphs:
        if merged and len(merged[-1]) < min_length:
            merged[-1] += "\n\n" + part
        else:
            merged.append(part)
    if sum(len(p) for p in merged) < min_length:
        if not allow_short_burst:
            return []
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if len(lines) < 2 or len(lines) > max_parts or any(len(ln) > 60 for ln in lines):
            return []
        segments: list[tuple[str, float]] = [(lines[0], 0.0)]
        for line in lines[1:]:
            segments.append((line, max(0.3, min(1.6, rng.uniform(0.3, 1.6)))))
        return segments
    chunks: list[str] = []
    if bool(cfg.get("sentence_split")) and sentence_max > 0:
        for para in merged:
            chunks.extend(split_sentences(para, sentence_max))
    else:
        chunks = list(merged)
    if len(chunks) < 2:
        return []
    if len(chunks) > max_parts:
        head = chunks[: max_parts - 1]
        head.append("\n\n".join(chunks[max_parts - 1 :]))
        chunks = head

    base = as_float(cfg.get("base_delay"), 1.2)
    typing_speed = as_float(cfg.get("typing_speed"), 25.0)
    min_delay = as_float(cfg.get("min_delay"), 0.5)
    max_delay = as_float(cfg.get("max_delay"), 6.0)
    jitter = min(1.0, max(0.0, as_float(cfg.get("split_jitter"), 0.35)))
    cap = as_float(cfg.get("total_delay_cap"), 20.0)
    humanize = bool(cfg.get("humanize", True))
    pause_chance = min(1.0, max(0.0, as_float(cfg.get("pause_chance"), 0.12)))
    burst_chance = min(1.0, max(0.0, as_float(cfg.get("burst_chance"), 0.15)))
    short_chars = as_int(cfg.get("short_reply_chars"), 60)
    short_scale = max(0.1, as_float(cfg.get("short_reply_scale"), 0.6))
    if min_delay > max_delay:
        min_delay, max_delay = max_delay, min_delay

    def raw_delay(seg: str) -> float:
        typing = len(seg) / typing_speed if typing_speed > 0 else 0.0
        return min(max(base + typing, min_delay), max_delay)

    short_reply = humanize and short_chars > 0 and sum(len(c) for c in chunks) < short_chars

    segments: list[tuple[str, float]] = [(chunks[0], 0.0)]
    for seg in chunks[1:]:
        delay = raw_delay(seg) * rng.uniform(1.0 - jitter, 1.0 + jitter)
        if short_reply:
            delay *= short_scale
        elif humanize:
            roll = rng.uniform(0.0, 1.0)
            if len(seg) < 30 and roll < burst_chance:
                delay *= 0.25
            elif roll < pause_chance:
                delay *= rng.uniform(2.2, 3.5)
        segments.append((seg, max(0.0, delay)))
    if cap > 0:
        total = sum(d for _, d in segments)
        if total > cap:
            scale = cap / total
            segments = [(t, round(d * scale, 6)) for t, d in segments]
    return segments


def structure_signals(rounds: list | None, reply: str) -> dict:
    """结构感知信号分析（纯函数）。"""
    text = str(reply or "")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    structured = 0
    in_fence = False
    has_code = False
    has_table = False
    for ln in lines:
        if FENCE_RE.match(ln):
            in_fence = not in_fence
            has_code = True
            structured += 1
            continue
        if in_fence:
            structured += 1
            continue
        if TABLE_RE.match(ln):
            structured += 1
            has_table = True
        elif HEAD_RE.match(ln) or OLIST_RE.match(ln):
            structured += 1
    ratio = (structured / len(lines)) if lines else 0.0
    tool_rounds = 0
    parts = 0
    for round_data in rounds or []:
        if not isinstance(round_data, dict):
            continue
        tool_rounds += len([e for e in (round_data.get("tools") or []) if isinstance(e, dict)])
        if str(round_data.get("text") or "").strip():
            parts += 1
    report_tone = bool(lines) and bool(REPORT_TONE_RE.search(lines[-1]))
    score = ratio
    if tool_rounds:
        score += min(_TOOL_SIGNAL_CAP, _TOOL_SIGNAL_STEP * tool_rounds)
    if len(text) > _LONG_TEXT_CHARS:
        score += _LONG_TEXT_SIGNAL
    if report_tone:
        score += _REPORT_TONE_SIGNAL
    return {
        "ratio": round(ratio, 6),
        "score": round(min(1.0, score), 6),
        "has_code": has_code,
        "has_table": has_table,
        "parts": parts,
        "tool_rounds": tool_rounds,
        "length": len(text),
        "report_tone": report_tone,
    }


def forward_score(rounds: list | None, reply: str) -> float:
    """结构感知转发的综合信号分（0~1），达到 STRUCTURE_FORWARD_RATIO 视为结构化内容。"""
    return structure_signals(rounds, reply)["score"]


PARROT_THRESHOLD = 0.62
PARROT_MIN_CHARS = 6
QUESTION_TAIL_RE = re.compile(r"[？?]\s*$")
QUESTION_RATIO_MAX = 0.5


def _bigrams(text: str) -> set:
    cleaned = re.sub(r"[\s\W_]+", "", str(text).lower())
    if len(cleaned) < 2:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


def parrot_score(reply: str, last_user: str) -> float:
    """回复与上一条用户消息的重合度（0~1）。"""
    q = _bigrams(last_user)
    if not q:
        return 0.0
    c = _bigrams(reply)
    if not c:
        return 0.0
    return len(q & c) / len(q)


def filter_reply(reply: str, last_user: str, max_sentences: int = 3) -> tuple[str, str]:
    """返回 (过滤后回复, 动作)。"""
    text = str(reply or "").strip()
    if not text:
        return reply, "pass"
    action = "pass"
    if (
        max_sentences > 0
        and len(text) >= PARROT_MIN_CHARS
        and parrot_score(text, str(last_user or "")) >= PARROT_THRESHOLD
    ):
        return text, "parrot"
    if max_sentences > 0:
        sentences = [s for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
        if len(sentences) > max_sentences:
            text = "".join(sentences[:max_sentences]).strip()
            action = "trimmed"
    if QUESTION_TAIL_RE.search(text):
        sentences = [s for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
        if len(sentences) > 1:
            questions = sum(1 for s in sentences if QUESTION_TAIL_RE.search(s))
            if questions / len(sentences) > QUESTION_RATIO_MAX:
                text = "".join(sentences[:-1]).strip()
                action = "trimmed"
    if not text:
        return str(reply or ""), "pass"
    return text, action
