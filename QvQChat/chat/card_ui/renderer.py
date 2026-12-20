"""卡片 HTML 与纯文本渲染。"""

from __future__ import annotations

import html

from .model import Card, CardMetric, CardRow, CardSection
from .theme import LIGHT, CardTheme

__all__ = ["CardRenderer"]


class CardRenderer:
    """把 :class:`Card` 渲染成 Miuix 风格 HTML 或纯文本。"""

    def __init__(self, theme: CardTheme = LIGHT) -> None:
        self.theme = theme
        self._tones = {
            "neutral": theme.muted,
            "muted": theme.muted,
            "accent": theme.accent,
            "ok": theme.ok,
            "warn": theme.warn,
            "err": theme.err,
        }

    def render(self, card: Card) -> str:
        """返回卡片 HTML。

        :param card: [Card] 卡片数据
        :return: str HTML
        """
        t = self.theme
        header = self._header(card)
        sections = "".join(self._section(section) for section in card.sections)
        footer = (
            f'<div style="padding:14px 6px 2px;color:{t.muted};font-size:12px;line-height:1.5;">'
            f"{self._esc(card.footer)}</div>"
            if card.footer
            else ""
        )
        return (
            f'<div style="background:{t.canvas};padding:{t.gutter}px;font-family:{t.font};color:{t.ink};">'
            f"{header}{sections}{footer}</div>"
        )

    def text(self, card: Card) -> str:
        """返回纯文本回退。

        :param card: [Card] 卡片数据
        :return: str 纯文本
        """
        lines = [f"{card.eyebrow} · {card.title}".strip(" ·")]
        if card.subtitle:
            lines.append(card.subtitle)
        for section in card.sections:
            if section.title:
                lines.extend(["", section.title])
            for metric in section.metrics:
                lines.append(f"{metric.label}: {metric.value}")
            for row in section.rows:
                value = f"{row.label}: {row.value}" if row.label else row.value
                if row.hint:
                    value += f"（{row.hint}）"
                lines.append(value)
            lines.extend(section.lines)
            if section.note:
                lines.append(section.note)
        if card.footer:
            lines.extend(["", card.footer])
        return "\n".join(lines)

    def _header(self, card: Card) -> str:
        t = self.theme
        badge = self._badge(card.badge, card.badge_tone)
        subtitle = (
            f'<div style="margin-top:5px;color:{t.secondary};font-size:13px;line-height:1.5;">'
            f"{self._esc(card.subtitle)}</div>"
            if card.subtitle
            else ""
        )
        return (
            f'<div style="display:flex;align-items:flex-start;justify-content:space-between;gap:16px;'
            f'padding:6px 4px 2px;"><div style="min-width:0;">'
            f'<div style="color:{t.muted};font-size:11px;font-weight:600;letter-spacing:.04em;">'
            f"{self._esc(card.eyebrow)}</div>"
            f'<div style="margin-top:5px;color:{t.ink};font-size:24px;font-weight:700;'
            f'letter-spacing:-.02em;line-height:1.25;">{self._esc(card.title)}</div>'
            f"{subtitle}</div>{badge}</div>"
        )

    def _section(self, section: CardSection) -> str:
        t = self.theme
        if not (section.title or section.rows or section.metrics or section.lines or section.note):
            return ""
        title = (
            f'<div style="margin:18px 4px 8px;color:{t.secondary};font-size:13px;font-weight:600;">'
            f"{self._esc(section.title)}</div>"
            if section.title
            else ""
        )
        content = self._metrics(section.metrics)
        rows = self._rows(section.rows)
        lines = self._lines(section.lines)
        note = (
            f'<div style="padding:0 0 14px;color:{t.muted};font-size:12px;line-height:1.5;">'
            f"{self._esc(section.note)}</div>"
            if section.note
            else ""
        )
        if not (content or rows or lines or note):
            return title
        card = (
            f'<div style="background:{t.surface};border:1px solid {t.border};border-radius:{t.card_radius}px;'
            f'overflow:hidden;padding:0 {t.pad}px;">{content}{rows}{lines}{note}</div>'
        )
        return f"{title}{card}"

    def _metrics(self, metrics: tuple[CardMetric, ...]) -> str:
        if not metrics:
            return ""
        t = self.theme
        items = []
        for metric in metrics:
            color = self._tones.get(metric.tone, t.accent)
            progress = ""
            if metric.progress is not None:
                pct = max(0.0, min(100.0, float(metric.progress)))
                progress = (
                    f'<div style="height:6px;background:{t.soft};border-radius:999px;margin-top:9px;overflow:hidden;">'
                    f'<div style="width:{pct:.1f}%;height:100%;background:{color};border-radius:999px;"></div></div>'
                )
            hint = (
                f'<div style="margin-top:3px;color:{t.muted};font-size:11px;">{self._esc(metric.hint)}</div>'
                if metric.hint
                else ""
            )
            items.append(
                f'<div style="flex:1 1 150px;min-width:0;background:{t.soft};border-radius:{t.tile_radius}px;'
                f'padding:12px 13px;">'
                f'<div style="color:{t.muted};font-size:11px;">{self._esc(metric.label)}</div>'
                f'<div style="margin-top:4px;color:{color};font-size:20px;font-weight:700;line-height:1.25;'
                f'word-break:break-word;">{self._esc(metric.value)}</div>'
                f"{hint}{progress}</div>"
            )
        return f'<div style="display:flex;flex-wrap:wrap;gap:9px;padding:14px 0 6px;">{"".join(items)}</div>'

    def _rows(self, rows: tuple[CardRow, ...]) -> str:
        if not rows:
            return ""
        return "".join(self._row(row, index == len(rows) - 1) for index, row in enumerate(rows))

    def _row(self, row: CardRow, last: bool) -> str:
        t = self.theme
        color = self._tones.get(row.tone, t.ink)
        label = (
            f'<span style="flex:0 0 104px;color:{t.muted};font-size:12px;line-height:1.5;">'
            f"{self._esc(row.label)}</span>"
            if row.label
            else ""
        )
        font = t.mono if row.mono else t.font
        hint = (
            f'<div style="margin-top:3px;color:{t.muted};font-size:11px;line-height:1.45;">{self._esc(row.hint)}</div>'
            if row.hint
            else ""
        )
        border = "" if last else f"border-bottom:1px solid {t.border};"
        return (
            f'<div style="display:flex;gap:12px;padding:12px 0;{border}">{label}'
            f'<div style="min-width:0;flex:1;">'
            f'<div style="color:{color};font-family:{font};font-size:14px;line-height:1.5;word-break:break-word;">'
            f"{self._esc(row.value)}</div>{hint}</div></div>"
        )

    def _lines(self, lines: tuple[str, ...]) -> str:
        if not lines:
            return ""
        t = self.theme
        body = "".join(
            f'<div style="color:{t.secondary};font-size:13px;line-height:1.6;white-space:pre-wrap;">'
            f"{self._esc(line)}</div>"
            for line in lines
        )
        return f'<div style="padding:14px 0;">{body}</div>'

    def _badge(self, text: str, tone: str) -> str:
        if not text:
            return ""
        t = self.theme
        color = self._tones.get(tone, t.muted)
        background = t.accent_soft if tone == "accent" else t.soft
        return (
            f'<span style="flex:0 0 auto;border-radius:999px;background:{background};color:{color};'
            f'font-size:11px;font-weight:600;white-space:nowrap;padding:6px 10px;">{self._esc(text)}</span>'
        )

    @staticmethod
    def _esc(value: str) -> str:
        return html.escape(str(value or ""))
