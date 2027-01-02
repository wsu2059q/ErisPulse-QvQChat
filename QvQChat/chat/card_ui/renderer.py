"""卡片 HTML 与纯文本渲染（对齐控制台液态玻璃视觉）。"""

from __future__ import annotations

import html

from .model import Card, CardItem, CardMetric, CardRow, CardSection
from .theme import LIGHT, CardTheme

__all__ = ["CardRenderer"]

_TONE_KEYS = {
    "ok": "ok",
    "warn": "warn",
    "err": "err",
    "error": "err",
    "danger": "err",
    "info": "info",
    "accent": "accent",
    "primary": "accent",
    "neutral": "neutral",
    "muted": "muted",
}


class CardRenderer:
    """把 :class:`Card` 渲染成控制台同源风格的 HTML 或纯文本。"""

    def __init__(self, theme: CardTheme = LIGHT) -> None:
        self.theme = theme

    def render(self, card: Card) -> str:
        """返回卡片 HTML。

        :param card: [Card] 卡片数据
        :return: str HTML
        """
        t = self.theme
        backdrop = (
            f"radial-gradient(60% 45% at 92% 0%, {t.glow_primary} 0%, rgba(10,99,255,0) 100%), "
            f"radial-gradient(48% 40% at 0% 100%, {t.glow_secondary} 0%, rgba(64,200,255,0) 100%), "
            f"{t.canvas}"
        )
        header = self._header(card)
        sections = "".join(self._section(section) for section in card.sections)
        footer = self._footer(card.footer)
        return (
            f'<div style="background:{backdrop};padding:{t.gutter}px;font-family:{t.font};color:{t.ink};">'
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
                value = f"{metric.label}: {metric.value}"
                if metric.hint:
                    value += f"（{metric.hint}）"
                lines.append(value)
            for row in section.rows:
                value = f"{row.label}: {row.value}" if row.label else row.value
                if row.badge:
                    value = f"{value} [{row.badge}]" if value else f"[{row.badge}]"
                if row.hint:
                    value += f"（{row.hint}）"
                lines.append(value)
            for item in section.items:
                head = item.title
                if item.badge:
                    head += f" [{item.badge}]"
                lines.append(head)
                if item.body:
                    lines.append(f"  {item.body}")
                if item.meta:
                    lines.append(f"  {item.meta}")
            lines.extend(section.lines)
            if section.note:
                lines.append(section.note)
        if card.footer:
            lines.extend(["", card.footer])
        return "\n".join(lines)

    def _header(self, card: Card) -> str:
        t = self.theme
        label = card.eyebrow.strip()
        crumb = ""
        if label and label.lower() != "qvqchat":
            crumb = (
                f'<span style="color:{t.muted};font-size:12px;line-height:16px;">·</span>'
                f'<span style="color:{t.muted};font-size:11px;font-weight:600;letter-spacing:.06em;line-height:16px;">'
                f"{self._esc(label)}</span>"
            )
        top = (
            f'<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:2px 2px 0;">'
            f'<div style="display:flex;align-items:center;gap:8px;min-width:0;">'
            f'<span style="font-size:13px;font-weight:700;color:{t.ink};letter-spacing:-.01em;line-height:16px;">QvQChat</span>'
            f"{crumb}</div>{self._badge(card.badge, card.badge_tone)}</div>"
        )
        title = (
            f'<div style="color:{t.ink};font-size:26px;font-weight:700;letter-spacing:-.02em;line-height:1.24;'
            f'word-break:break-word;">{self._esc(card.title)}</div>'
        )
        subtitle = (
            f'<div style="margin-top:6px;color:{t.secondary};font-size:13.5px;line-height:1.5;word-break:break-word;">'
            f"{self._esc(card.subtitle)}</div>"
            if card.subtitle
            else ""
        )
        body = f'<div style="min-width:0;flex:1;">{title}{subtitle}</div>'
        return f'{top}<div style="margin-top:12px;padding:0 2px;">{body}</div>'

    def _section(self, section: CardSection) -> str:
        t = self.theme
        if not (section.title or section.rows or section.metrics or section.items or section.lines or section.note):
            return ""
        title = ""
        if section.title:
            title = (
                f'<div style="display:flex;align-items:center;gap:8px;padding:12px 0 2px;">'
                f'<span style="flex:0 0 auto;width:3px;height:12px;border-radius:999px;background:{t.accent_grad};"></span>'
                f'<span style="color:{t.muted};font-size:12px;font-weight:600;letter-spacing:.05em;line-height:1.4;">'
                f"{self._esc(section.title)}</span></div>"
            )
        body = (
            self._metrics(section.metrics)
            + self._items(section.items)
            + self._rows(section.rows)
            + self._lines(section.lines)
            + self._note(section.note)
        )
        if not body:
            return ""
        return (
            f'<div style="margin-top:14px;background:linear-gradient(180deg,{t.surface} 0%,{t.surface_end} 100%);'
            f'border:1px solid {t.border};border-radius:{t.card_radius}px;box-shadow:{t.shadow}, inset 0 1px 0 {t.highlight};'
            f'overflow:hidden;padding:4px {t.pad}px 6px;">{title}{body}</div>'
        )

    def _metrics(self, metrics: tuple[CardMetric, ...]) -> str:
        if not metrics:
            return ""
        t = self.theme
        tiles = []
        for metric in metrics:
            fg, _, _ = self._palette(metric.tone or "accent")
            value_color = fg if metric.tone in ("ok", "warn", "err", "error", "info") else t.ink
            progress = ""
            if metric.progress is not None:
                pct = max(0.0, min(100.0, float(metric.progress)))
                fill = fg if metric.tone in ("ok", "warn", "err", "error") else t.accent_grad
                progress = (
                    f'<div style="height:6px;background:{t.track};border-radius:999px;margin-top:10px;overflow:hidden;">'
                    f'<div style="width:{pct:.1f}%;height:6px;background:{fill};border-radius:999px;"></div></div>'
                )
            hint = (
                f'<div style="margin-top:3px;color:{t.muted};font-size:11.5px;line-height:1.4;">'
                f"{self._esc(metric.hint)}</div>"
                if metric.hint
                else ""
            )
            tiles.append(
                f'<div style="flex:1 1 128px;min-width:0;background:{t.soft};border:1px solid {t.hairline};'
                f'border-radius:{t.tile_radius}px;padding:12px 14px;">'
                f'<div style="color:{t.muted};font-size:12px;line-height:1.4;">{self._esc(metric.label)}</div>'
                f'<div style="margin-top:4px;color:{value_color};font-size:23px;font-weight:700;letter-spacing:-.01em;'
                f'line-height:1.25;word-break:break-word;">{self._esc(metric.value)}</div>'
                f"{hint}{progress}</div>"
            )
        return f'<div style="display:flex;flex-wrap:wrap;gap:10px;padding:12px 0 8px;">{"".join(tiles)}</div>'

    def _items(self, items: tuple[CardItem, ...]) -> str:
        if not items:
            return ""
        rows = []
        total = len(items)
        for index, item in enumerate(items):
            rows.append(self._item(item, index == total - 1))
        return "".join(rows)

    def _item(self, item: CardItem, last: bool) -> str:
        t = self.theme
        title_color = t.ink
        if item.tone:
            title_color = self._palette(item.tone)[0]
        font = t.mono if item.mono else t.font
        badge = self._chip(item.badge, item.badge_tone or "neutral")
        title = (
            f'<div style="display:flex;align-items:flex-start;justify-content:space-between;gap:10px;">'
            f'<div style="min-width:0;color:{title_color};font-family:{font};font-size:14px;font-weight:600;'
            f'line-height:1.45;word-break:break-word;">{self._esc(item.title)}</div>{badge}</div>'
        )
        body = (
            f'<div style="margin-top:3px;color:{t.secondary};font-size:12.5px;line-height:1.55;white-space:pre-wrap;'
            f'word-break:break-word;">{self._esc(item.body)}</div>'
            if item.body
            else ""
        )
        meta = (
            f'<div style="margin-top:4px;color:{t.muted};font-family:{t.mono};font-size:11.5px;line-height:1.45;'
            f'word-break:break-word;">{self._esc(item.meta)}</div>'
            if item.meta
            else ""
        )
        sep = "" if last else f"border-bottom:1px solid {t.hairline};"
        return f'<div style="padding:12px 0;{sep}">{title}{body}{meta}</div>'


    def _rows(self, rows: tuple[CardRow, ...]) -> str:
        if not rows:
            return ""
        return "".join(self._row(row, index == len(rows) - 1) for index, row in enumerate(rows))

    def _row(self, row: CardRow, last: bool) -> str:
        t = self.theme
        color = t.ink
        if row.tone:
            color = self._palette(row.tone)[0]
        label = (
            f'<span style="flex:0 0 96px;color:{t.muted};font-size:13px;line-height:1.45;padding-top:1px;">'
            f"{self._esc(row.label)}</span>"
            if row.label
            else ""
        )
        font = t.mono if row.mono else t.font
        value = (
            f'<span style="color:{color};font-family:{font};font-size:14px;font-weight:550;line-height:1.45;'
            f'word-break:break-word;">{self._esc(row.value)}</span>'
            if row.value
            else ""
        )
        badge = self._chip(row.badge, row.badge_tone or "neutral")
        value_line = ""
        if value or badge:
            value_line = f'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">{value}{badge}</div>'
        hint = (
            f'<div style="margin-top:3px;color:{t.muted};font-size:11.5px;line-height:1.45;">'
            f"{self._esc(row.hint)}</div>"
            if row.hint
            else ""
        )
        sep = "" if last else f"border-bottom:1px solid {t.hairline};"
        return (
            f'<div style="display:flex;gap:12px;padding:12px 0;{sep}">{label}'
            f'<div style="min-width:0;flex:1;">{value_line}{hint}</div></div>'
        )

    def _lines(self, lines: tuple[str, ...]) -> str:
        if not lines:
            return ""
        t = self.theme
        body = "".join(
            f'<div style="color:{t.secondary};font-size:13.5px;line-height:1.65;white-space:pre-wrap;'
            f'word-break:break-word;">{self._esc(line)}</div>'
            for line in lines
        )
        return f'<div style="padding:12px 0 8px;">{body}</div>'

    def _note(self, note: str) -> str:
        if not note:
            return ""
        t = self.theme
        return (
            f'<div style="margin:4px 0 10px;padding:10px 12px;border-radius:12px;background:{t.soft};'
            f'border:1px solid {t.hairline};color:{t.secondary};font-size:12px;line-height:1.55;'
            f'word-break:break-word;">{self._esc(note)}</div>'
        )

    def _footer(self, text: str) -> str:
        if not text:
            return ""
        t = self.theme
        return (
            f'<div style="display:flex;align-items:center;gap:7px;padding:14px 6px 2px;color:{t.muted};'
            f'font-size:11.5px;line-height:1.5;word-break:break-word;">'
            f'<span style="flex:0 0 auto;width:4px;height:4px;border-radius:999px;background:{t.muted};"></span>'
            f"{self._esc(text)}</div>"
        )

    def _badge(self, text: str, tone: str) -> str:
        if not text:
            return ""
        fg, bg, border = self._palette(tone or "neutral")
        # Takumi 在 space-between 的 flex 行内不渲染带 auto 外边距的子元素，右对齐只依赖 space-between
        return (
            f'<span style="flex:0 0 auto;padding:5px 11px;border-radius:999px;background:{bg};'
            f'border:1px solid {border};color:{fg};font-size:11.5px;font-weight:600;line-height:1.3;'
            f'white-space:nowrap;">{self._esc(text)}</span>'
        )

    def _chip(self, text: str, tone: str) -> str:
        if not text:
            return ""
        fg, bg, border = self._palette(tone or "neutral")
        return (
            f'<span style="flex:0 0 auto;padding:4px 9px;border-radius:999px;background:{bg};border:1px solid {border};'
            f'color:{fg};font-size:11px;font-weight:600;line-height:1.25;white-space:nowrap;">{self._esc(text)}</span>'
        )

    def _palette(self, tone: str) -> tuple[str, str, str]:
        t = self.theme
        table = {
            "ok": (t.ok, t.ok_bg, t.ok_border),
            "warn": (t.warn, t.warn_bg, t.warn_border),
            "err": (t.err, t.err_bg, t.err_border),
            "error": (t.err, t.err_bg, t.err_border),
            "danger": (t.err, t.err_bg, t.err_border),
            "info": (t.info, t.info_bg, t.info_border),
            "accent": (t.accent, t.accent_soft, t.accent_soft),
            "primary": (t.accent, t.accent_soft, t.accent_soft),
            "neutral": (t.secondary, t.soft, t.border),
            "muted": (t.muted, t.soft, t.border),
        }
        key = _TONE_KEYS.get(tone or "neutral", "neutral")
        return table[key]

    @staticmethod
    def _esc(value: str) -> str:
        return html.escape(str(value or ""))
