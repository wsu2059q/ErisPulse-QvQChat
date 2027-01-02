"""常用卡片视图。"""

from __future__ import annotations

from ...shared import texts
from .model import Card, CardItem, CardMetric, CardRow, CardSection

__all__ = ["CardViews"]

_RESULT_BADGES = {"ok": "cmd_result_done", "warn": "cmd_result_notice", "err": "cmd_result_failed", "info": "cmd_result_notice"}


class CardViews:
    """构造命令与状态卡片。"""

    @staticmethod
    def home(groups: list[tuple[str, str, str, int]], role: str) -> Card:
        """构造命令中心首页。"""
        items = tuple(
            CardItem(
                title=title,
                body=desc,
                meta=f"/qvq help {key}",
                badge=texts.t("cmd_home_group_count", count=count),
                badge_tone="neutral",
            )
            for key, title, desc, count in groups
        )
        return Card(
            eyebrow="QvQChat",
            title=texts.t("cmd_home_title"),
            subtitle=texts.t("cmd_home_subtitle"),
            badge=role,
            badge_tone="accent",
            sections=(CardSection(title=texts.t("cmd_home_groups"), items=items),),
            footer=texts.t("cmd_home_footer"),
        )

    @staticmethod
    def group(title: str, subtitle: str, items: tuple[CardItem, ...], footer: str = "") -> Card:
        """构造分组帮助卡片。"""
        return Card(
            eyebrow=texts.t("cmd_help_group_eyebrow"),
            title=title,
            subtitle=subtitle,
            sections=(CardSection(title=texts.t("cmd_help_commands"), items=items),),
            footer=footer or texts.t("cmd_help_command_footer"),
        )

    @staticmethod
    def detail(
        *,
        eyebrow: str,
        title: str,
        subtitle: str = "",
        rows: tuple[CardRow, ...] = (),
        metrics: tuple[CardMetric, ...] = (),
        badge: str = "",
        badge_tone: str = "neutral",
        lines: tuple[str, ...] = (),
        items: tuple[CardItem, ...] = (),
        note: str = "",
        sections: tuple[CardSection, ...] = (),
        footer: str = "",
    ) -> Card:
        """构造通用详情卡片。"""
        blocks: list[CardSection] = []
        if rows or metrics or lines or items or note:
            blocks.append(CardSection(rows=rows, metrics=metrics, lines=lines, items=items, note=note))
        blocks.extend(sections)
        return Card(
            eyebrow=eyebrow,
            title=title,
            subtitle=subtitle,
            badge=badge,
            badge_tone=badge_tone,
            sections=tuple(blocks),
            footer=footer,
        )

    @staticmethod
    def result(title: str, message: str, tone: str = "ok") -> Card:
        """构造操作结果卡片。"""
        return Card(
            eyebrow="QvQChat",
            title=title,
            badge=texts.t(_RESULT_BADGES.get(tone, "cmd_result_done")),
            badge_tone=tone,
            sections=(CardSection(lines=tuple(message.splitlines())),),
        )
