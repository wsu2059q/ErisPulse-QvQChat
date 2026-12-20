"""定时任务配置
定时任务领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meta import describe, translations
from .skills import SkillsConfig, SkillsI18n

__all__ = ["TaskConfig", "TaskI18n"]


@dataclass
class TaskConfig(SkillsConfig):
    """定时任务配置字段"""

    task_check_interval: int = field(
        default=20, metadata=describe("task_check_interval", "任务轮询间隔（秒）", "task", 1, "number")
    )

    task_use_cron_module: bool = field(
        default=True,
        metadata=describe("task_use_cron_module", "装有 ErisPulse-Cron 时把 cron 任务交给它托管", "task", 2, "switch"),
    )


class TaskI18n(SkillsI18n):
    """定时任务配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    task_check_interval = translations(
        "任务轮询间隔（秒）",
        "任務輪詢間隔（秒）",
        "Task polling interval in seconds",
        "タスクのポーリング間隔（秒）",
        "Интервал опроса задач (сек)",
    )

    task_use_cron_module = translations(
        "装有 ErisPulse-Cron 时把 cron 任务交给它托管",
        "裝有 ErisPulse-Cron 時把 cron 任務交給它託管",
        "Delegate cron tasks to ErisPulse-Cron when installed",
        "ErisPulse-Cron 導入時に cron タスクを委譲",
        "Передавать cron-задачи ErisPulse-Cron при наличии",
    )
