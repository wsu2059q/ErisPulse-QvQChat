"""聊天卡片主题令牌（对齐控制台设计令牌）。"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["DARK", "LIGHT", "CardTheme"]


@dataclass(frozen=True)
class CardTheme:
    """一套卡片视觉令牌。"""

    canvas: str
    surface: str
    surface_end: str
    soft: str
    track: str
    ink: str
    secondary: str
    muted: str
    border: str
    hairline: str
    accent: str
    accent_soft: str
    accent_grad: str
    glow_primary: str
    glow_secondary: str
    ok: str
    ok_bg: str
    ok_border: str
    warn: str
    warn_bg: str
    warn_border: str
    err: str
    err_bg: str
    err_border: str
    info: str
    info_bg: str
    info_border: str
    shadow: str
    highlight: str
    font: str
    mono: str
    card_radius: int = 24
    tile_radius: int = 16
    row_radius: int = 18
    gutter: int = 18
    pad: int = 18


_FONT = (
    "'Noto Sans SC','PingFang SC','Microsoft YaHei','SF Pro Text','Segoe UI',Roboto,sans-serif"
)
_MONO = "'Source Code Pro','Cascadia Mono',Consolas,ui-monospace,monospace"

LIGHT = CardTheme(
    canvas="#f5f5f7",
    surface="#ffffff",
    surface_end="#fbfbfd",
    soft="rgba(0,0,0,0.035)",
    track="rgba(0,0,0,0.06)",
    ink="#1d1d1f",
    secondary="#424245",
    muted="#86868b",
    border="rgba(0,0,0,0.07)",
    hairline="rgba(0,0,0,0.06)",
    accent="#2f6bff",
    accent_soft="rgba(63,134,255,0.10)",
    accent_grad="linear-gradient(180deg,#7fb4ff 0%,#4a8eff 55%,#3f86ff 100%)",
    glow_primary="rgba(10,99,255,0.18)",
    glow_secondary="rgba(64,200,255,0.20)",
    ok="#1f8a3b",
    ok_bg="rgba(52,199,89,0.14)",
    ok_border="rgba(52,199,89,0.32)",
    warn="#a85a00",
    warn_bg="rgba(255,149,0,0.14)",
    warn_border="rgba(255,149,0,0.34)",
    err="#d70015",
    err_bg="rgba(255,59,48,0.12)",
    err_border="rgba(255,59,48,0.30)",
    info="#0066d6",
    info_bg="rgba(10,132,255,0.10)",
    info_border="rgba(10,132,255,0.30)",
    shadow="0 8px 24px rgba(15,23,42,0.07)",
    highlight="rgba(255,255,255,0.9)",
    font=_FONT,
    mono=_MONO,
)

DARK = CardTheme(
    canvas="#0e0e10",
    surface="#1a1a1c",
    surface_end="#161618",
    soft="rgba(255,255,255,0.06)",
    track="rgba(255,255,255,0.10)",
    ink="#f5f5f7",
    secondary="#c7c7cc",
    muted="#86868b",
    border="rgba(255,255,255,0.10)",
    hairline="rgba(255,255,255,0.08)",
    accent="#7cb8ff",
    accent_soft="rgba(63,134,255,0.16)",
    accent_grad="linear-gradient(180deg,#8cc0ff 0%,#5595ff 55%,#3f86ff 100%)",
    glow_primary="rgba(63,134,255,0.22)",
    glow_secondary="rgba(64,200,255,0.12)",
    ok="#4cd964",
    ok_bg="rgba(52,199,89,0.18)",
    ok_border="rgba(52,199,89,0.36)",
    warn="#ffb340",
    warn_bg="rgba(255,149,0,0.18)",
    warn_border="rgba(255,149,0,0.36)",
    err="#ff6961",
    err_bg="rgba(255,59,48,0.18)",
    err_border="rgba(255,59,48,0.36)",
    info="#7cc0f7",
    info_bg="rgba(10,132,255,0.22)",
    info_border="rgba(10,132,255,0.36)",
    shadow="0 8px 24px rgba(0,0,0,0.45)",
    highlight="rgba(255,255,255,0.12)",
    font=_FONT,
    mono=_MONO,
)
