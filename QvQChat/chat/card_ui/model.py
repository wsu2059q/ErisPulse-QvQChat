"""聊天卡片的纯数据模型。"""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["Card", "CardItem", "CardMetric", "CardRow", "CardSection"]


@dataclass(frozen=True)
class CardRow:
    """一行键值信息。"""

    label: str
    value: str
    hint: str = ""
    mono: bool = False
    tone: str = ""
    badge: str = ""
    badge_tone: str = ""


@dataclass(frozen=True)
class CardMetric:
    """一项指标。"""

    label: str
    value: str
    hint: str = ""
    progress: float | None = None
    tone: str = "accent"


@dataclass(frozen=True)
class CardItem:
    """列表项：标题、正文、元信息与尾部胶囊。"""

    title: str
    body: str = ""
    meta: str = ""
    badge: str = ""
    badge_tone: str = ""
    mono: bool = False
    tone: str = ""


@dataclass(frozen=True)
class CardSection:
    """卡片分区。"""

    title: str = ""
    rows: tuple[CardRow, ...] = ()
    metrics: tuple[CardMetric, ...] = ()
    lines: tuple[str, ...] = ()
    note: str = ""
    items: tuple[CardItem, ...] = ()


@dataclass(frozen=True)
class Card:
    """一张聊天卡片。"""

    eyebrow: str
    title: str
    subtitle: str = ""
    badge: str = ""
    badge_tone: str = "neutral"
    sections: tuple[CardSection, ...] = field(default_factory=tuple)
    footer: str = ""
