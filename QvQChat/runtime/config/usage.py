"""用量配置
用量领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meta import describe, translations
from .task import TaskConfig, TaskI18n

__all__ = ["UsageConfig", "UsageI18n"]


@dataclass
class UsageConfig(TaskConfig):
    """用量配置字段"""

    daily_token_limit: int = field(
        default=0,
        metadata=describe(
            "daily_token_limit",
            "单日模型 token 总量限额（0 不限），超出后非管理员对话被暂停，次日重置",
            "usage",
            1,
            "number",
        ),
    )

    session_budget_default: int = field(
        default=0,
        metadata=describe(
            "session_budget_default",
            "全局默认会话日限额（0 不限）：每个会话默认遵守；会话单独设置过 session_budget 则用其自己的（显式 0 = "
            "该会话不限）",
            "usage",
            2,
            "number",
        ),
    )

    usage_retention_days: int = field(
        default=14, metadata=describe("usage_retention_days", "用量统计数据保留天数", "usage", 2, "number")
    )

    audit_limit: int = field(
        default=5000,
        metadata=describe("audit_limit", "工具审计记录保留条数（面板按需分页加载，0 不限制）", "usage", 3, "number"),
    )

    usage_flow_limit: int = field(
        default=500,
        metadata=describe(
            "usage_flow_limit",
            "单日逐条调用流水保留条数（超出丢最早；0 关闭流水），用量页明细数据源",
            "usage",
            4,
            "number",
        ),
    )


class UsageI18n(TaskI18n):
    """用量配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    daily_token_limit = translations(
        "单日模型 token 总量限额（0 不限），超出后非管理员对话被暂停，次日重置",
        "單日模型 token 總量限額（0 不限），超出後非管理員對話被暫停，次日重置",
        "Daily model token limit (0 unlimited); non-admin chat pauses when exceeded, resets next day",
        "1日のトークン上限（0 無制限）。超過で非管理者の会話を一時停止",
        "Дневной лимит токенов (0 — без лимита); при превышении чат не-админов пауза до следующего дня",
    )

    session_budget_default = translations(
        "全局默认会话日限额（0 不限）：每个会话默认遵守；会话单独设置过 session_budget 则用其自己的（显式 0 = "
        "该会话不限）",
        "全域預設會話日限額（0 不限）：每個會話預設遵守；會話單獨設定過 session_budget 則用其自己的（顯式 0 = "
        "該會話不限）",
        "Global default daily session limit (0 = unlimited): applies to every session; a session with its own "
        "session_budget uses that value (explicit 0 = unlimited for that session)",
        "グローバル既定のセッション日次上限（0=無制限）：各セッションに適用。個別の session_budget "
        "があればそれを優先（明示 0 は無制限）",
        "Глобальный дневной лимит сессии по умолчанию (0 = без лимита): действует для всех; если у сессии задан "
        "session_budget, используется он (явный 0 — без лимита)",
    )

    usage_retention_days = translations(
        "用量统计数据保留天数",
        "用量統計資料保留天數",
        "Usage stats retention in days",
        "使用量統計の保持日数",
        "Хранение статистики использования (дней)",
    )

    audit_limit = translations(
        "工具审计记录保留条数（面板按需分页加载，0 不限制）",
        "工具審計記錄保留條數（面板按需分頁載入，0 不限制）",
        "Tool audit entries to keep (dashboard loads pages on demand; 0 = unlimited)",
        "ツール監査の保持件数（ダッシュボードはページ単位で読み込み。0 で無制限）",
        "Сколько записей аудита хранить (панель грузит страницами; 0 — без лимита)",
    )

    usage_flow_limit = translations(
        "单日逐条调用流水保留条数（超出丢最早；0 关闭流水），用量页明细数据源",
        "單日逐條呼叫流水保留條數（超出丟最早；0 關閉流水），用量頁明細資料源",
        "Per-day call log entries kept (oldest dropped; 0 = disabled); data source for usage details",
        "1 日あたりの呼び出しログ保持件数（超過分は古い順に破棄、0=オフ）。使用量ページ明細のデータ源",
        "Количество записей журнала вызовов за день (старые удаляются; 0 — выкл.); источник детализации на странице "
        "использования",
    )
