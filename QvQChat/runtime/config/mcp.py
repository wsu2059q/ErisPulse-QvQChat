"""MCP配置
MCP领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meta import describe, translations
from .tools import ToolsConfig, ToolsI18n

__all__ = ["McpConfig", "McpI18n"]


@dataclass
class McpConfig(ToolsConfig):
    """MCP配置字段"""

    mcp_timeout: int = field(default=30, metadata=describe("mcp_timeout", "MCP 请求超时（秒）", "mcp", 1, "number"))

    mcp_access: str = field(
        default="admin",
        metadata=describe(
            "mcp_access",
            "MCP 工具默认可见级别：admin 仅管理员 / safe 所有人（含普通群友）",
            "mcp",
            2,
            "select",
            ["admin", "safe"],
        ),
    )

    docs_builtin: bool = field(
        default=True,
        metadata=describe(
            "docs_builtin",
            "内置 ErisPulse 文档检索：注册 search_erispulse_docs 等工具，AI 写模块/查 API 时先查证文档",
            "mcp",
            2,
            "switch",
        ),
    )

    docs_auto_sync: bool = field(
        default=True,
        metadata=describe(
            "docs_auto_sync",
            "文档自动同步：启动时与每日检查，本地文档缺失或版本变化时自动下载文档包（优先 docs-generated 分支包，"
            "网络失败保留旧版，不阻塞）",
            "mcp",
            3,
            "switch",
        ),
    )

    docs_lang: str = field(
        default="zh-CN",
        metadata=describe(
            "docs_lang",
            "文档语言目录（框架仓库 docs/ 下的语言目录，如 zh-CN / en / ja）",
            "mcp",
            4,
            "select",
            ["zh-CN", "zh-TW", "en", "ja", "ru"],
        ),
    )

    docs_dir: str = field(
        default="data/QvQChat/docs", metadata=describe("docs_dir", "文档缓存目录（按 版本/语言 存放）", "mcp", 5)
    )

    docs_source: str = field(
        default="",
        metadata=describe(
            "docs_source",
            "文档来源覆盖：本地 docs 目录（开发环境可指向框架仓库 docs/，零网络）或自定义 zip URL；留空优先 "
            "docs-generated 分支包，tag 包兜底",
            "mcp",
            6,
        ),
    )

    docs_timeout: int = field(
        default=300,
        metadata=describe(
            "docs_timeout",
            "文档下载超时（秒）：默认走 docs-generated 分支包（几百 KB，弱网数十秒内）；tag 兜底包大，弱网建议 ≥300",
            "mcp",
            7,
            "number",
        ),
    )


class McpI18n(ToolsI18n):
    """MCP配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    mcp_timeout = translations(
        "MCP 请求超时（秒）",
        "MCP 請求逾時（秒）",
        "MCP request timeout in seconds",
        "MCP リクエストのタイムアウト（秒）",
        "Тайм-аут запроса MCP (сек)",
    )

    mcp_access = translations(
        "MCP 工具默认可见级别：admin 仅管理员 / safe 所有人（含普通群友）",
        "MCP 工具預設可見級別：admin 僅管理員 / safe 所有人（含普通群友）",
        "Default visibility of MCP tools: admin = admins only / safe = everyone (including regular group members)",
        "MCP ツールの既定公開レベル：admin は管理者のみ / safe は全員（一般メンバー含む）",
        "Видимость инструментов MCP по умолчанию: admin — только админы / safe — все (включая обычных участников)",
    )

    docs_builtin = translations(
        "内置 ErisPulse 文档检索：注册 search_erispulse_docs 等工具，AI 写模块/查 API 时先查证文档",
        "內建 ErisPulse 文件檢索：註冊 search_erispulse_docs 等工具，AI 寫模組/查 API 時先查證文件",
        "Built-in ErisPulse docs search: registers search_erispulse_docs so the agent verifies APIs instead of "
        "guessing",
        "組み込み ErisPulse ドキュメント検索：API を推測せず確認するため search_erispulse_docs を登録",
        "Встроенный поиск по документации ErisPulse: регистрирует search_erispulse_docs, чтобы агент проверял API",
    )

    docs_auto_sync = translations(
        "文档自动同步：启动时与每日检查，本地文档版本与已安装框架版本不一致时自动下载对应 tag "
        "的文档包（网络失败保留旧版，不阻塞）",
        "文件自動同步：啟動時與每日檢查，版本不一致時自動下載對應 tag 的文件包（失敗保留舊版）",
        "Auto-sync docs to the installed framework version at startup and daily (failures keep the old copy)",
        "起動時と毎日、インストール済みフレームワーク版に合わせてドキュメントを自動同期（失敗時は旧版を保持）",
        "Автосинхронизация документации с версией фреймворка при старте и ежедневно (при сбое остаётся старая копия)",
    )

    docs_lang = translations(
        "文档语言目录（框架仓库 docs/ 下的语言目录，如 zh-CN / en / ja）",
        "文件語言目錄（框架倉庫 docs/ 下的語言目錄，如 zh-CN / en / ja）",
        "Docs language directory under the framework repo's docs/ (zh-CN / en / ja …)",
        "ドキュメントの言語ディレクトリ（zh-CN / en / ja など）",
        "Каталог языка документации (zh-CN / en / ja …)",
    )

    docs_dir = translations(
        "文档缓存目录（按 版本/语言 存放）",
        "文件快取目錄（按 版本/語言 存放）",
        "Docs cache directory (stored per version/language)",
        "ドキュメントのキャッシュディレクトリ（版/言語ごと）",
        "Каталог кэша документации (по версии/языку)",
    )

    docs_source = translations(
        "文档来源覆盖：本地 docs 目录（开发环境可指向框架仓库 docs/，零网络）或自定义 zip URL；留空按 GitHub tag 下载",
        "文件來源覆寫：本機 docs 目錄或自訂 zip URL；留空按 GitHub tag 下載",
        "Docs source override: local docs directory or a custom zip URL; empty = download by GitHub tag",
        "ドキュメントのソース上書き：ローカル docs ディレクトリまたは zip URL。空欄は GitHub tag から取得",
        "Переопределение источника документации: локальный каталог docs или свой zip URL; пусто — по GitHub tag",
    )

    docs_timeout = translations(
        "文档下载超时（秒）",
        "文件下載逾時（秒）",
        "Docs download timeout in seconds",
        "ドキュメント取得のタイムアウト（秒）",
        "Тайм-аут загрузки документации (сек)",
    )
