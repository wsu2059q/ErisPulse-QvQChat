"""常用卡片视图。"""

from __future__ import annotations

from ...shared import texts
from .model import Card, CardMetric, CardRow, CardSection

__all__ = ["CardViews"]


class CardViews:
    """构造命令与状态卡片。"""

    @staticmethod
    def home(groups: list[tuple[str, str, str, int]], role: str) -> Card:
        """构造命令中心首页。"""
        rows = tuple(
            CardRow(label=title, value=desc, hint=f"/qvq help {key}  ·  {count}") for key, title, desc, count in groups
        )
        return Card(
            eyebrow="QvQChat",
            title=texts.t("cmd_home_title"),
            subtitle=texts.t("cmd_home_subtitle"),
            badge=role,
            badge_tone="accent",
            sections=(CardSection(title=texts.t("cmd_home_groups"), rows=rows),),
            footer=texts.t("cmd_home_footer"),
        )

    @staticmethod
    def group(title: str, subtitle: str, rows: tuple[CardRow, ...], footer: str = "") -> Card:
        """构造分组帮助卡片。"""
        return Card(
            eyebrow=texts.t("cmd_help_group_eyebrow"),
            title=title,
            subtitle=subtitle,
            sections=(CardSection(title=texts.t("cmd_help_commands"), rows=rows),),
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
        footer: str = "",
    ) -> Card:
        """构造通用详情卡片。"""
        section = CardSection(rows=rows, metrics=metrics, lines=lines)
        return Card(eyebrow, title, subtitle, badge, badge_tone, (section,), footer)

    @staticmethod
    def result(title: str, message: str, tone: str = "ok") -> Card:
        """构造操作结果卡片。"""
        return Card(
            eyebrow="QvQChat",
            title=title,
            badge=texts.t("cmd_result_done"),
            badge_tone=tone,
            sections=(CardSection(lines=tuple(message.splitlines())),),
        )
