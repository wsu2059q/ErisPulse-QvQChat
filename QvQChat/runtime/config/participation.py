"""群聊参与配置
群聊参与领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meta import describe, translations
from .security import SecurityConfig, SecurityI18n

__all__ = ["ParticipationConfig", "ParticipationI18n"]


@dataclass
class ParticipationConfig(SecurityConfig):
    """群聊参与配置字段"""

    participation_enabled: bool = field(
        default=False,
        metadata=describe(
            "participation_enabled",
            "群聊参与决策：未被 @/前缀命中时问询生态插件的 qvq_decision 服务判断是否插话（默认关闭，需自行开启）",
            "participation",
            1,
            "switch",
            dangerous=True,
        ),
    )

    participation_groups: list[str] = field(
        default_factory=list,
        metadata=describe(
            "participation_groups",
            "参与决策生效的群白名单（群号或 platform:group:gid，支持通配），留空表示全部群",
            "participation",
            2,
            "list",
        ),
    )

    participation_groups_exclude: list[str] = field(
        default_factory=list,
        metadata=describe(
            "participation_groups_exclude", "参与决策排除的群黑名单，优先级高于白名单", "participation", 3, "list"
        ),
    )

    participation_hourly_limit: int = field(
        default=8,
        metadata=describe(
            "participation_hourly_limit",
            "每群每小时机器人主动发言上限（插话+主动开口，0 不限），超出后本小时静默",
            "participation",
            4,
            "number",
        ),
    )

    participation_cooldown_seconds: int = field(
        default=300,
        metadata=describe(
            "participation_cooldown_seconds",
            "同群两次发言的最小间隔秒数（0 不限），冷却期内不再插话",
            "participation",
            5,
            "number",
        ),
    )

    participation_proactive_daily_limit: int = field(
        default=3,
        metadata=describe(
            "participation_proactive_daily_limit",
            "全局每日主动发言（speak 服务）上限（0 不限），插话不计入",
            "participation",
            6,
            "number",
        ),
    )

    participation_quiet_hours: str = field(
        default="",
        metadata=describe(
            "participation_quiet_hours",
            "夜间静默窗（如 23:00-07:00，跨零点可用）：窗口内参与决策与主动发言直接静默（用户 @ 或命令不受影响）。"
            "留空关闭",
            "participation",
            7,
            "text",
            placeholder="23:00-07:00",
        ),
    )


class ParticipationI18n(SecurityI18n):
    """群聊参与配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    participation_enabled = translations(
        "群聊参与决策：未被 @/前缀命中时问询生态插件的 qvq_decision 服务判断是否插话（默认关闭，需自行开启）",
        "群聊參與决策：未被 @/前缀命中时问询生态外掛的 qvq_decision 服务判断是否插話（預設关闭，需自行开启）",
        "Group participation: when not hit by @/prefix, ask ecosystem plugins' qvq_decision service whether to chime "
        "in (off by default, enable manually)",
        "グループ参加判定：@/前方一致で命中しないとき、エコシステムプラグインの qvq_decision サービスに"
        "差し込むか問い合わせ（既定オフ、自分で有効化する必要あり）",
        "Решения об участии в группах: когда @/префикс не сработал, спрашивать у сервиса qvq_decision плагинов "
        "экосистемы, стоит ли вставить слово (по умолчанию выкл., включать самостоятельно)",
    )

    participation_groups = translations(
        "参与决策生效的群白名单（群号或 platform:group:gid，支持通配），留空表示全部群",
        "參與决策生效的群白名單（群号或 platform:group:gid，支持通配），留空表示全部群",
        "Group whitelist for participation decisions (group id or platform:group:gid, wildcards supported); "
        "empty = all groups",
        "参加判定を適用するグループのホワイトリスト（グループ番号または platform:group:gid、ワイルドカード可）。"
        "空欄で全部のグループ",
        "Белый список групп для решений об участии (номер группы или platform:group:gid, маски поддерживаются); "
        "пусто — все группы",
    )

    participation_groups_exclude = translations(
        "参与决策排除的群黑名单，优先级高于白名单",
        "參與决策排除的群黑名單，优先级高于白名單",
        "Groups excluded from participation decisions (overrides whitelist)",
        "参加判定から除外するグループのブラックリスト。ホワイトリストより優先",
        "Чёрный список групп, исключённых из решений об участии; приоритетнее белого списка",
    )

    participation_hourly_limit = translations(
        "每群每小时机器人主动发言上限（插话+主动开口，0 不限），超出后本小时静默",
        "每群每小时机器人主动發言上限（插話+主动开口，0 不限），超出后本小时静默",
        "Max bot speeches per group per hour (interjections + proactive; 0 = unlimited); silent for the rest of the "
        "hour once exceeded",
        "グループごと 1 時間のボット発言上限（差し込み+自発、0 無制限）。超過するとその時間内は沈黙",
        "Лимит реплик бота на группу в час (вставки + проактивные; 0 — без лимита); после превышения молчит до конца "
        "часа",
    )

    participation_cooldown_seconds = translations(
        "同群两次发言的最小间隔秒数（0 不限），冷却期内不再插话",
        "同群两次發言的最小间隔秒数（0 不限），冷卻期内不再插話",
        "Minimum seconds between speeches in the same group (0 = unlimited)",
        "同じグループで 2 回の発言の最小間隔秒（0 無制限）。クールダウン中は差し込まない",
        "Минимальный интервал в секундах между репликами в одной группе (0 — без лимита); во время кулдауна не "
        "вставляет",
    )

    participation_proactive_daily_limit = translations(
        "全局每日主动发言（speak 服务）上限（0 不限），插话不计入",
        "全局每日主动發言（speak 服务）上限（0 不限），插話不计入",
        "Global daily cap for proactive speak via the speak service (0 = unlimited; interjections don't count)",
        "全体の 1 日あたり自発発言（speak サービス）上限（0 無制限）。差し込みは算入しない",
        "Глобальный дневной лимит проактивных реплик через сервис speak (0 — без лимита), вставки не считаются",
    )

    participation_quiet_hours = translations(
        "夜间静默窗（如 23:00-07:00，跨零点可用）：窗口内参与决策与主动发言直接静默（用户 @ 或命令不受影响）。留空关闭",
        "夜間靜默窗（如 23:00-07:00，跨零點可用）：視窗內參與決策與主動發言直接靜默（使用者 @ 或命令不受影響）。"
        "留空關閉",
        "Quiet hours (e.g. 23:00-07:00, may cross midnight): participation decisions and proactive speech stay silent "
        "in the window (user @ or commands unaffected). Empty = off",
        "夜間静寂時間（例 23:00-07:00、日付またぎ可）：時間内は参加判断と自発発言を無言にする（ユーザー @ "
        "やコマンドは影響なし）。空欄でオフ",
        "Тихие часы (напр. 23:00–07:00, можно через полночь): решения об участии и проактивные сообщения молчат в окне "
        "(@ и команды не затрагиваются). Пусто — выкл.",
    )
