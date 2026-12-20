"""难度感知模型路由。"""

from __future__ import annotations

import re
from typing import NamedTuple

SHORT_MAX = 60
LONG_MIN = 300


class RouteDecision(NamedTuple):
    prefer: str
    reason: str


_SMALLTALK = {
    "嗯",
    "哦",
    "噢",
    "啊",
    "哦豁",
    "em",
    "e",
    "嗯哼",
    "哈",
    "嘿",
    "嘻",
    "呵",
    "草",
    "泪",
    "乐",
    "绷不住",
    "好",
    "好的",
    "好呀",
    "好嘞",
    "好哦",
    "好滴",
    "好哒",
    "好叭",
    "木有",
    "没问题",
    "ok",
    "okay",
    "k",
    "o了",
    "yes",
    "no",
    "yeah",
    "yep",
    "nope",
    "ya",
    "对",
    "对的",
    "对啦",
    "是",
    "是的",
    "是呀",
    "是滴",
    "行",
    "行吧",
    "可以",
    "收到",
    "知道了",
    "知道啦",
    "明白",
    "明白啦",
    "懂了",
    "懂啦",
    "谢谢",
    "多谢",
    "感谢",
    "thx",
    "thanks",
    "thankyou",
    "3q",
    "晚安",
    "早安",
    "午安",
    "拜拜",
    "白白",
    "再见",
    "bye",
    "byby",
    "hi",
    "hello",
    "hey",
    "yo",
    "在吗",
    "在",
    "6",
    "9",
    "23",
    "666",
    "233",
    "hhh",
    "hh",
    "lol",
    "xswl",
}

_UPGRADE_KEYWORDS = (
    "为什么",
    "怎么回事",
    "怎么办",
    "如何",
    "分析",
    "总结",
    "归纳",
    "概括",
    "对比",
    "权衡",
    "评审",
    "优化",
    "重构",
    "排查",
    "写",
    "实现",
    "设计",
    "翻译",
    "润色",
    "证明",
    "推导",
    "debug",
    "报错",
    "异常",
    "堆栈",
    "崩溃",
    "traceback",
    "why",
    "analyze",
    "analysis",
    "summarize",
    "summary",
    "implement",
    "refactor",
    "review",
    "optimize",
    "fix",
    "error",
    "exception",
    "crash",
)

_TOOL_HINTS = (
    "查",
    "搜",
    "打开",
    "找",
    "检索",
    "翻一下",
    "看下",
    "看一下",
    "装",
    "安装",
    "卸载",
    "部署",
    "升级",
    "更新",
    "下载",
    "上传",
    "打包",
    "解压",
    "发送",
    "发给",
    "发到",
    "迁移",
    "备份",
    "还原",
    "恢复",
    "同步",
    "拉取",
    "克隆",
    "运行",
    "执行",
    "重启",
    "启动",
    "创建",
    "新建",
    "删除",
    "清理",
    "修改",
    "改成",
    "修复",
    "生成",
    "调用",
    "配置",
    "设置",
    "写个",
    "写一个",
    "做个",
    "做一下",
    "跑一下",
    "试试",
    "帮我",
    "麻烦",
    "search",
    "find",
    "look up",
    "lookup",
    "open",
    "check",
    "install",
    "uninstall",
    "deploy",
    "download",
    "upload",
    "run",
    "execute",
    "restart",
    "create",
    "delete",
    "remove",
    "update",
    "upgrade",
    "package",
    "zip",
    "unzip",
    "send",
    "migrate",
    "backup",
    "restore",
    "sync",
    "clone",
    "build",
    "generate",
)

_EMOJI_RE = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\u2b00-\u2bff\ufe0f\u200d\u303d\u3297\u3299]+")
_PUNCT_RE = re.compile(r"[\s!-/:-@\[-`{-~。，、；：？！…—～·“”‘’《》【】「」『』]+")


def _strip_emoji_punct(text: str) -> str:
    return _PUNCT_RE.sub("", _EMOJI_RE.sub("", text))


def _has_code_marker(text: str) -> bool:
    return "```" in text or text.count("`") >= 2


def classify(text: str) -> RouteDecision:
    """对单条用户消息做难度分级，返回 (prefer, reason)。启发式打分："""
    raw = str(text or "").strip()
    if not raw:
        return RouteDecision("cheap", "empty message")
    cleaned = _strip_emoji_punct(raw).lower()
    if not cleaned:
        return RouteDecision("cheap", "emoji/punctuation only")
    collapsed = re.sub(r"(.)\1+", r"\1", cleaned)
    if cleaned in _SMALLTALK or collapsed in _SMALLTALK:
        return RouteDecision("cheap", "small talk / short acknowledgment")

    lowered = raw.lower()
    score = 0
    parts: list[str] = []
    if len(raw) < SHORT_MAX:
        score -= 2
        parts.append("short message")
    elif len(raw) > LONG_MIN:
        score += 2
        parts.append("long message")
    if _has_code_marker(raw):
        score += 4
        parts.append("code block/inline code present")
    hits: list[str] = []
    for keyword in _UPGRADE_KEYWORDS:
        if keyword in lowered and keyword not in hits:
            hits.append(keyword)
    if hits:
        score += min(2 * len(hits), 4)
        parts.append("analysis keywords: " + ",".join(hits))
    if any(hint in lowered for hint in _TOOL_HINTS):
        if score < 0:
            score = 0
        parts.append("tool-task hint")
    if ("？" in raw or "?" in raw) and score < 0:
        score = 0
        parts.append("question")

    if score <= -1:
        return RouteDecision("cheap", "; ".join(parts) or "plain message")
    if score >= 2:
        return RouteDecision("quality", "; ".join(parts))
    return RouteDecision("balanced", "; ".join(parts) or "plain message")
