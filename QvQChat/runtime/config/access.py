"""管理员与工具访问配置
管理员与工具访问领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meta import describe, translations
from .participation import ParticipationConfig, ParticipationI18n

__all__ = ["AccessConfig", "AccessI18n"]


@dataclass
class AccessConfig(ParticipationConfig):
    """管理员与工具访问配置字段"""

    view_token: str = field(
        default="", metadata=describe("view_token", "独立访问令牌，留空首次启动自动生成", "access", 1, secret=True)
    )


class AccessI18n(ParticipationI18n):
    """管理员与工具访问配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    view_token = translations(
        "独立访问令牌，留空首次启动自动生成",
        "獨立存取令牌，留空首次啟動自動生成",
        "Standalone access token, generated on first start when empty",
        "単独アクセストークン。空欄なら初回起動時に自動生成",
        "Автономный токен доступа; пусто — создаётся при первом запуске",
    )
