"""会话 API 共用常量与辅助。"""

from __future__ import annotations

from pathlib import Path

from ...shared.constants import UI_DEFAULTS_KEY

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
SHARES_KEY = "QvQChat:shares"


def _sub_decoration(chat_key: str) -> dict:
    key = str(chat_key or "")
    if not key.startswith("sub:"):
        return {}
    rest = key[4:]
    kind = "sub"
    if rest.startswith("handover:"):
        kind, rest = "handover", rest[len("handover:") :]
    if ":demote:" in rest:
        parent = rest.rsplit(":demote:", 1)[0]
    else:
        head, _, tail = rest.rpartition(":")
        if len(tail) != 8:
            return {"kind": kind}
        parent = head
    return {"kind": kind, "sub_of": parent}
