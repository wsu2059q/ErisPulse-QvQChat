"""记忆与画像配置
记忆与画像领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .eco import EcoConfig, EcoI18n
from .meta import describe, translations

__all__ = ["MemoryConfig", "MemoryI18n"]


@dataclass
class MemoryConfig(EcoConfig):
    """记忆与画像配置字段"""

    memory_max: int = field(
        default=200, metadata=describe("memory_max", "每会话长期记忆条数上限", "memory", 1, "number")
    )

    memory_recall: int = field(
        default=6, metadata=describe("memory_recall", "每次对话注入的相关记忆条数上限", "memory", 2, "number")
    )

    memory_forget: bool = field(
        default=True,
        metadata=describe(
            "memory_forget",
            "记忆遗忘曲线：自动记忆（上下文压缩抽出的）按重要度分级淡出（1-2 级 14 天 / 3 级 60 天 / 4 级 180 天 / 5 "
            "级与人工记忆永不过期），跨天懒清理",
            "memory",
            3,
            "switch",
        ),
    )

    profile_enabled: bool = field(
        default=True,
        metadata=describe(
            "profile_enabled",
            "跨会话用户画像：定时聚合该用户各会话 facts/长期记忆，提炼为 traits/preferences 并注入系统提示",
            "memory",
            4,
            "switch",
        ),
    )

    profile_consolidate_hours: int = field(
        default=6,
        metadata=describe(
            "profile_consolidate_hours", "画像固化定时任务间隔（小时），0 关闭定时固化", "memory", 5, "number"
        ),
    )

    profile_inject: int = field(
        default=8, metadata=describe("profile_inject", "注入系统提示的画像条数上限", "memory", 6, "number")
    )

    profile_max: int = field(
        default=20,
        metadata=describe("profile_max", "画像每类（特点/偏好/事实）条数上限，超限保最新", "memory", 7, "number"),
    )

    profile_decay_days: int = field(
        default=30,
        metadata=describe(
            "profile_decay_days",
            "画像特点衰减天数：超过该天数未被任何会话新事实强化的条目淘汰（0 关闭衰减）",
            "memory",
            8,
            "number",
        ),
    )


class MemoryI18n(EcoI18n):
    """记忆与画像配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    memory_max = translations(
        "每会话长期记忆条数上限",
        "每會話長期記憶條數上限",
        "Max long-term memory entries per session",
        "セッションあたりの長期記憶上限",
        "Лимит долговременной памяти на сессию",
    )

    memory_recall = translations(
        "每次对话注入的相关记忆条数上限",
        "每次對話注入的相關記憶條數上限",
        "Max relevant memories injected per turn",
        "毎ターン注入する関連記憶の上限",
        "Лимит релевантных воспоминаний за ход",
    )

    memory_forget = translations(
        "记忆遗忘曲线：自动记忆（上下文压缩抽出的）按重要度分级淡出（1-2 级 14 天 / 3 级 60 天 / 4 级 180 天 / 5 "
        "级与人工记忆永不过期），跨天懒清理",
        "記憶遺忘曲線：自動記憶（上下文壓縮抽出的）按重要度分級淡出（1-2 級 14 天 / 3 級 60 天 / 4 級 180 天 / 5 "
        "級與人工記憶永不過期），跨天懶清理",
        "Memory forgetting curve: auto-extracted memories fade by importance (level 1-2: 14d / 3: 60d / 4: 180d / "
        "level 5 and manual memories never expire), lazily pruned across days",
        "記憶忘却曲線：自動記憶（文脈圧縮由来）を重要度別に減衰（1-2 級 14 日 / 3 級 60 日 / 4 級 180 日 / 5 "
        "級と手動記憶は無期限）、日またぎで遅延整理",
        "Кривая забывания: авто-воспоминания (из сжатия) угасают по важности (1-2: 14 дн / 3: 60 дн / 4: 180 дн / 5 и "
        "ручные — бессрочно), ленивая чистка по дням",
    )

    profile_enabled = translations(
        "跨会话用户画像：定时聚合该用户各会话 facts/长期记忆，提炼为 traits/preferences 并注入系统提示",
        "跨会话用户畫像：定时聚合该用户各会话 facts/长期记忆，提炼为 traits/preferences 并注入系统提示",
        "Cross-session user profile: aggregates facts into traits/preferences injected into the system prompt",
        "セッション横断ユーザープロファイル：定期的に各セッションの facts/長期記憶を集約し、"
        "traits/preferences へ整理してシステムプロンプトへ注入",
        "Кросс-сессионный профиль пользователя: периодически собирает facts/долговременную память всех сессий "
        "пользователя, сводит в traits/preferences и внедряет в системный промпт",
    )

    profile_consolidate_hours = translations(
        "画像固化定时任务间隔（小时），0 关闭定时固化",
        "畫像固化定时任务间隔（小时），0 关闭定时固化",
        "Profile consolidation interval in hours (0 disables)",
        "プロファイル固化の定期タスク間隔（時間）。0 で定時固化を無効",
        "Интервал фоновой консолидации профиля (часы), 0 — отключить",
    )

    profile_inject = translations(
        "注入系统提示的画像条数上限",
        "注入系统提示的畫像条数上限",
        "Max profile lines injected into the system prompt",
        "システムプロンプトへ注入するプロファイル項目数の上限",
        "Лимит строк профиля, внедряемых в системный промпт",
    )

    profile_max = translations(
        "画像每类（特点/偏好/事实）条数上限，超限保最新",
        "畫像每类（特点/偏好/事实）条数上限，超限保最新",
        "Max entries per profile category (oldest dropped beyond)",
        "プロファイルのカテゴリ別（特徴/好み/事実）項目数上限。超過時は最新を残す",
        "Лимит записей на категорию профиля (черты/предпочтения/факты), при превышении сохраняются новейшие",
    )

    profile_decay_days = translations(
        "画像特点衰减天数：超过该天数未被任何会话新事实强化的条目淘汰（0 关闭衰减）",
        "畫像特点衰減天数：超过该天数未被任何会话新事实强化的條目淘汰（0 关闭衰減）",
        "Trait decay days: unreinforced entries are dropped after this many days (0 disables)",
        "プロファイル特徴の減衰日数：この日数を超えて新事実で強化されなかった項目を淘汰（0 で減衰無効）",
        "Дни затухания черт профиля: записи, не подкреплённые новыми фактами дольше этого срока, выбрасываются "
        "(0 — выключить)",
    )
