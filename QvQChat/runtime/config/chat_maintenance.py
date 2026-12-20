"""存储与维护配置
存储与维护领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .chat_handover import ChatHandoverConfig, ChatHandoverI18n
from .meta import describe, translations

__all__ = ["ChatMaintenanceConfig", "ChatMaintenanceI18n"]


@dataclass
class ChatMaintenanceConfig(ChatHandoverConfig):
    """存储与维护配置字段（设置页分组 `chat`）"""

    ui_auto_translate: bool = field(
        default=True,
        metadata=describe(
            "ui_auto_translate", "工具名与描述按界面语言翻译；结果按内容缓存，关闭显示原文", "chat", 104, "switch"
        ),
    )

    ui_page_size: int = field(
        default=100,
        metadata=describe(
            "ui_page_size", "控制台列表每次加载条数（20-500）", "chat", 105, "number", minimum=20, maximum=500
        ),
    )

    log_debug: bool = field(
        default=False,
        metadata=describe(
            "log_debug",
            "调试日志：并发闸门等待/负载分流/后台任务跳过/引用决策等关键路径输出 debug 日志",
            "chat",
            85,
            "switch",
        ),
    )

    usage_warn_at: int = field(
        default=80,
        metadata=describe(
            "usage_warn_at",
            "今日用量达到 daily_token_limit 的该百分比时提示一次（100% 再提示一次）；0 关闭。仅设了 daily_token_limit "
            "时生效",
            "chat",
            84,
            "number",
        ),
    )

    storage_auto_maintain: bool = field(
        default=True,
        metadata=describe(
            "storage_auto_maintain",
            "每日自动存储维护：rounds/trace 双写去重、回收站与文件工作区过期清理",
            "chat",
            81,
            "switch",
        ),
    )

    storage_maintain_hours: int = field(
        default=24,
        metadata=describe("storage_maintain_hours", "存储自动维护间隔（小时），0 关闭定时维护", "chat", 96, "number"),
    )

    trash_retention_days: int = field(
        default=14,
        metadata=describe(
            "trash_retention_days", "回收站保留天数（过期自动清理；撤销按钮在此期限内有效）", "chat", 82, "number"
        ),
    )

    work_retention_days: int = field(
        default=30,
        metadata=describe(
            "work_retention_days", "文件工作区会话目录保留天数（按最后修改时间；0 不清理）", "chat", 83, "number"
        ),
    )


class ChatMaintenanceI18n(ChatHandoverI18n):
    """存储与维护配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    ui_auto_translate = translations(
        "工具名与描述按界面语言翻译；结果按内容缓存，关闭显示原文",
        "工具名稱與描述按介面語言翻譯；結果按內容快取，關閉顯示原文",
        "Translate tool names and descriptions into the UI language; results are cached by content; off shows "
        "originals",
        "ツール名と説明を UI 言語に翻訳。結果は内容ごとにキャッシュ、オフで原文表示",
        "Переводить названия и описания инструментов на язык интерфейса; результаты кэшируются по содержимому; выкл — "
        "оригинал",
    )

    ui_page_size = translations(
        "控制台列表每次加载条数（20-500）",
        "控制台列表每次載入條數（20-500）",
        "Rows loaded per console list page (20-500)",
        "コンソール一覧の1回あたり読み込み件数（20-500）",
        "Строк за один запрос списка в консоли (20-500)",
    )

    log_debug = translations(
        "调试日志：并发闸门等待/负载分流/后台任务跳过/引用决策等关键路径输出 debug 日志",
        "除錯日誌：併發閘門等待/負載分流/後台任務跳過/引用決策等關鍵路徑輸出 debug 日誌",
        "Debug logging: emit debug logs for concurrency gate waits, load steering, skipped background tasks, quote "
        "decisions, etc.",
        "デバッグログ：同時実行ゲート待機/負荷分散/バックグラウンドタスクのスキップ/引用判定などの主要経路に debug "
        "ログを出力",
        "Отладочные логи: вывод debug для ожидания в воротах параллелизма, распределения нагрузки, пропуска фоновых "
        "задач, решений о цитировании и т.п.",
    )

    usage_warn_at = translations(
        "今日用量达到 daily_token_limit 的该百分比时提示一次（100% 再提示一次）；0 关闭。仅设了 daily_token_limit "
        "时生效",
        "今日用量達到 daily_token_limit 的該百分比時提示一次（100% 再提示一次）；0 關閉。僅設了 daily_token_limit "
        "時生效",
        "Warn once when today's usage reaches this percentage of daily_token_limit (and once more at 100%); 0 = off. "
        "Only applies when daily_token_limit is set",
        "今日の使用量が daily_token_limit のこの割合に達したら 1 回通知（100% でもう 1 回）。0=オフ。daily_token_limit "
        "設定時のみ有効",
        "Однократное предупреждение при достижении этого процента от daily_token_limit (и ещё раз на 100%); 0 — выкл. "
        "Действует только при заданном daily_token_limit",
    )

    storage_auto_maintain = translations(
        "每日自动存储维护：rounds/trace 双写去重、回收站与文件工作区过期清理",
        "每日自動儲存維護：rounds/trace 雙寫去重、回收站與檔案工作區過期清理",
        "Daily storage maintenance: dedupe duplicate rounds/trace writes and purge expired trash and file workspaces",
        "毎日の自動ストレージ保守：rounds/trace の二重書き込み重複排除、ゴミ箱とファイルワークスペースの期限切れ清理",
        "Ежедневное обслуживание хранилища: дедупликация двойных записей rounds/trace, очистка просроченной корзины и "
        "рабочих областей",
    )

    storage_maintain_hours = translations(
        "存储自动维护间隔（小时），0 关闭定时维护",
        "儲存自動維護間隔（小時），0 關閉定時維護",
        "Storage auto-maintenance interval in hours; 0 disables scheduled maintenance",
        "ストレージ自動保守の間隔（時間）、0 で定期保守オフ",
        "Интервал автообслуживания хранилища (часы); 0 отключает плановое обслуживание",
    )

    trash_retention_days = translations(
        "回收站保留天数（过期自动清理；撤销按钮在此期限内有效）",
        "回收站保留天數（過期自動清理；撤銷按鈕在此期限內有效）",
        "Trash retention days (auto-purged after expiry; undo buttons work within this period)",
        "ゴミ箱の保留日数（期限切れで自動清理、元に戻すボタンはこの期間内有効）",
        "Срок хранения корзины в днях (по истечении очищается; отмена работает в этот срок)",
    )

    work_retention_days = translations(
        "文件工作区会话目录保留天数（按最后修改时间；0 不清理）",
        "檔案工作區會話目錄保留天數（按最後修改時間；0 不清理）",
        "File workspace session directory retention days (by last modified time; 0 = never clean)",
        "ファイルワークスペースのセッションディレクトリ保留日数（最終更新時刻基準、0 は清理しない）",
        "Срок хранения каталогов сессий рабочей области в днях (по времени изменения; 0 — не очищать)",
    )
