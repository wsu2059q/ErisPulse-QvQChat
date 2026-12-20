"""聊天命令的通用参数与卡片样式部件。"""

from __future__ import annotations

from ...shared import texts, utils


def command_args_text(args) -> str:
    """命令参数归一化：适配器可能返回 str 或 list（拆好的参数表）。"""
    if isinstance(args, (list, tuple)):
        return " ".join(str(a).strip() for a in args).strip()
    return str(args or "").strip()


_INK = "#1f2329"
_PAPER_BG = "#f7f8fa"
_PAPER_CHIP = "#ffffff"
_ACC_RED = "#d94b4b"
_ACC_BLUE = "#3a8fce"
_ACC_ORANGE = "#d9902f"
_ACC_PURPLE = "#8b6bb5"
_SHADOW_BIG = "0 10px 30px rgba(17,24,39,.08)"
_FONT_SANS = "system-ui,'Segoe UI',sans-serif"
_FONT_MONO = "ui-monospace,'Cascadia Mono',Consolas,monospace"


def _cut_tag(text: str, bg: str) -> str:
    return (
        f'<span style="display:inline-flex;align-items:center;height:22px;padding:0 8px;'
        f"border:1px solid {bg};border-radius:999px;background:{_PAPER_CHIP};color:{bg};"
        f'font-family:{_FONT_SANS};font-size:11px;font-weight:600;white-space:nowrap;">{text}</span>'
    )


def _torn_card(inner: str) -> str:
    return (
        f'<div style="background:{_PAPER_CHIP};border:1px solid #e6e8ee;border-radius:18px;'
        f'box-shadow:{_SHADOW_BIG};overflow:hidden;">{inner}</div>'
    )


def _perm_tag(level: str) -> str:
    table = {
        "master": (_ACC_RED, "MASTER 主人"),
        "admin": (_ACC_BLUE, "ADMIN 管理员"),
        "member": (_ACC_ORANGE, "MEMBER 成员"),
    }
    bg, label = table.get(level, table["member"])
    return _cut_tag(label, bg)


def _escape(text: str) -> str:
    import html as _html

    return _html.escape(str(text or ""))
