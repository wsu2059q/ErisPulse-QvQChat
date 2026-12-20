"""聊天卡片主题令牌。"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["DARK", "LIGHT", "CardTheme"]


@dataclass(frozen=True)
class CardTheme:
    """一套卡片视觉令牌。"""

    canvas: str
    surface: str
    soft: str
    ink: str
    secondary: str
    muted: str
    border: str
    accent: str
    accent_soft: str
    ok: str
    warn: str
    err: str
    font: str
    mono: str
    card_radius: int = 24
    tile_radius: int = 16
    gutter: int = 12
    pad: int = 16


LIGHT = CardTheme(
    canvas="#f2f3f5",
    surface="#ffffff",
    soft="#f7f8fa",
    ink="#111111",
    secondary="#5f6368",
    muted="#8b8f95",
    border="rgba(0,0,0,0.07)",
    accent="#3482ff",
    accent_soft="rgba(52,130,255,0.10)",
    ok="#2e7d32",
    warn="#a05a00",
    err="#c62828",
    font="-apple-system,BlinkMacSystemFont,'SF Pro Text','Segoe UI','PingFang SC','Microsoft YaHei',sans-serif",
    mono="ui-monospace,SFMono-Regular,'Cascadia Mono',Consolas,monospace",
)

DARK = CardTheme(
    canvas="#000000",
    surface="#1c1c1e",
    soft="#2c2c2e",
    ink="#f5f5f7",
    secondary="#c7c7cc",
    muted="#8e8e93",
    border="rgba(255,255,255,0.09)",
    accent="#4c9aff",
    accent_soft="rgba(76,154,255,0.16)",
    ok="#30d158",
    warn="#ff9f0a",
    err="#ff453a",
    font="-apple-system,BlinkMacSystemFont,'SF Pro Text','Segoe UI','PingFang SC','Microsoft YaHei',sans-serif",
    mono="ui-monospace,SFMono-Regular,'Cascadia Mono',Consolas,monospace",
)
