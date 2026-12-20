"""安全配置
安全领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meta import describe, translations
from .usage import UsageConfig, UsageI18n

__all__ = ["SecurityConfig", "SecurityI18n"]


@dataclass
class SecurityConfig(UsageConfig):
    """安全配置字段"""

    admins: list[str] = field(
        default_factory=list,
        metadata=describe(
            "admins",
            "管理员用户 id 列表；为空时聊天侧无人拥有管理员权限（Dashboard/本地来源除外）",
            "security",
            1,
            "list",
            dangerous=True,
        ),
    )

    notify_admins: list[str] = field(
        default_factory=list,
        metadata=describe(
            "notify_admins",
            "决策管理员：请求上报/求助通知只发给这些人（按配置顺序，全部都会收到）；留空回落 admins 第一个。"
            "普通挂名管理员不收上报、也不会在权限提示里暴露",
            "security",
            2,
            "list",
            dangerous=True,
        ),
    )

    admin_tools: list[str] = field(
        default_factory=list,
        metadata=describe(
            "admin_tools",
            "强制仅管理员的工具覆盖名单（支持 eco_*/mcp_* 前缀通配）：写在这里的工具即便本身标记为 safe 也仅限管理员",
            "security",
            2,
            "list",
            items="tools",
        ),
    )

    safe_tools: list[str] = field(
        default_factory=list,
        metadata=describe(
            "safe_tools",
            "在基础安全集之外追加给所有人的工具（支持前缀通配，如让所有人可用生图扩展）",
            "security",
            3,
            "list",
            items="tools",
        ),
    )

    safe_commands: list[str] = field(
        default_factory=lambda: ["ping *"],
        metadata=describe(
            "safe_commands", "非管理员也允许执行的简单命令（通配匹配，如 ping *）", "security", 4, "list"
        ),
    )

    security_level: str = field(
        default="standard",
        metadata=describe(
            "security_level",
            "电脑操作安全级别：strict 只读+确认 / standard 白名单+危险确认 / permissive 放开但审计",
            "security",
            5,
            "select",
            ["strict", "standard", "permissive"],
            dangerous=True,
        ),
    )

    trust_agent: bool = field(
        default=False,
        metadata=describe(
            "trust_agent", "完全信任智能体：跳过所有危险操作确认（仍审计）", "security", 6, "switch", dangerous=True
        ),
    )

    work_dirs: list[str] = field(
        default_factory=list,
        metadata=describe(
            "work_dirs", "文件访问白名单目录，留空仅允许当前工作目录", "security", 7, "list", dangerous=True
        ),
    )

    command_timeout: int = field(
        default=60, metadata=describe("command_timeout", "单条命令执行超时（秒）", "security", 8, "number")
    )

    blocked_patterns: list[str] = field(
        default_factory=list, metadata=describe("blocked_patterns", "追加的命令黑名单正则", "security", 9, "list")
    )

    confirm_timeout: int = field(
        default=60, metadata=describe("confirm_timeout", "危险操作聊天内确认超时（秒）", "security", 10, "number")
    )

    sensitive_paths: list[str] = field(
        default_factory=lambda: ["config", ".env", "*.key", "*.pem", "*.db", "*.sqlite*"],
        metadata=describe(
            "sensitive_paths", "敏感文件/目录匹配（非管理员不可读，支持通配）", "security", 11, "list", dangerous=True
        ),
    )

    self_config: bool = field(
        default=True,
        metadata=describe(
            "self_config",
            "允许智能体自我配置：注册 manage_models / manage_mcp / manage_config 工具（仅管理员可用），"
            "配套内置技能教它怎么用；关闭即全部下线",
            "security",
            12,
            "switch",
            dangerous=True,
        ),
    )


class SecurityI18n(UsageI18n):
    """安全配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    admins = translations(
        "管理员用户 id 列表；为空时聊天侧无人拥有管理员权限（Dashboard/本地来源除外）",
        "管理員使用者 id 列表；為空時聊天側無人擁有管理員權限（Dashboard/本地來源除外）",
        "Admin user ids; when empty nobody has admin on chat (Dashboard/local excepted)",
        "管理者ユーザー id 一覧。空欄ではチャット側に管理者なし（Dashboard/ローカル除く）",
        "id администраторов; пусто — на уровне чата админов нет (кроме Dashboard/локально)",
    )

    notify_admins = translations(
        "决策管理员：请求上报/求助通知只发给这些人（按配置顺序，全部都会收到）；留空回落 admins 第一个。"
        "普通挂名管理员不收上报、也不会在权限提示里暴露",
        "決策管理員：請求上報/求助通知只發給這些人（按設定順序，全部都會收到）；留空回落 admins 第一個。"
        "普通掛名管理員不收上報、也不會在權限提示裡暴露",
        "Decision admins: request escalations and help notices go only to these ids (in order, all receive them); "
        "empty falls back to the first admin. Other admins are not notified and are not exposed in permission hints",
        "意思決定管理者：エスカレーション/ヘルプ通知はこの人だけに送信（設定順に全員が受信）。空欄なら admins の最初の "
        "1 人。通常の管理者は通知されず、権限ヒントにも表示されない",
        "Администраторы решений: эскалации и запросы помощи идут только им (по порядку, всем); пусто — первый из "
        "admins. Остальные админы не уведомляются и не раскрываются в подсказках о правах",
    )

    admin_tools = translations(
        "仅管理员可用的工具（支持 eco_*/mcp_* 前缀通配）",
        "僅管理員可用的工具（支援 eco_*/mcp_* 前綴萬用）",
        "Tools restricted to admins (eco_*/mcp_* prefix wildcards allowed)",
        "管理者専用ツール（eco_*/mcp_* 接頭辞ワイルドカード可）",
        "Инструменты только для админов (префиксы eco_*/mcp_*)",
    )

    safe_tools = translations(
        "在基础安全集之外追加给所有人的工具（支持前缀通配，如让所有人可用生图扩展）",
        "在基礎安全集之外追加給所有人的工具（支援前綴萬用，如讓所有人可用生圖擴展）",
        "Extra tools allowed for everyone beyond the base safe set (prefix wildcards, e.g. the image extension)",
        "全員に追加許可するツール（接頭辞ワイルドカード可）",
        "Доп. инструменты для всех (префиксы-маски)",
    )

    safe_commands = translations(
        "非管理员也允许执行的简单命令（通配匹配，如 ping *）",
        "非管理員也允許執行的簡單命令（萬用匹配，如 ping *）",
        "Simple commands allowed for non-admins (wildcard, e.g. ping *)",
        "非管理者も実行可能な簡易コマンド（ワイルドカード）",
        "Простые команды для не-админов (маски, напр. ping *)",
    )

    security_level = translations(
        "电脑操作安全级别：strict 只读+确认 / standard 白名单+危险确认 / permissive 放开但审计",
        "電腦操作安全級別：strict 唯讀+確認 / standard 白名單+危險確認 / permissive 放開但審計",
        "Computer level: strict read-only+confirm / standard allowlist+confirm / permissive audited",
        "PC 操作の安全レベル：strict は読み取り専用+確認 / standard は許可リスト+危険操作確認 / "
        "permissive は解放だが監査付き",
        "Уровень безопасности доступа к ПК: strict — только чтение+подтверждение / standard — белый список+"
        "подтверждение опасных / permissive — без ограничений, но с аудитом",
    )

    trust_agent = translations(
        "完全信任智能体：跳过所有危险操作确认（仍审计）",
        "完全信任智慧代理：跳過所有危險操作確認（仍審計）",
        "Fully trust the agent: skip all danger confirmations (still audited)",
        "エージェントを完全に信頼：危険操作の確認を全てスキップ（監査は記錄）",
        "Полностью доверять агенту: без подтверждений (аудит ведётся)",
    )

    work_dirs = translations(
        "文件访问白名单目录，留空仅允许当前工作目录",
        "檔案存取白名單目錄，留空僅允許目前工作目錄",
        "Allowed file directories, empty for current working dir only",
        "ファイルアクセス許可ディレクトリ。空欄で作業ディレクトリのみ",
        "Разрешённые каталоги; пусто — только рабочая папка",
    )

    command_timeout = translations(
        "单条命令执行超时（秒）",
        "單條命令執行逾時（秒）",
        "Per-command timeout in seconds",
        "コマンドごとのタイムアウト（秒）",
        "Тайм-аут команды (сек)",
    )

    blocked_patterns = translations(
        "追加的命令黑名单正则",
        "追加的命令黑名單正則",
        "Extra blocked command regexes",
        "追加のブロック正規表現",
        "Доп. блокирующие регулярные выражения",
    )

    confirm_timeout = translations(
        "危险操作聊天内确认超时（秒）",
        "危險操作聊天內確認逾時（秒）",
        "In-chat confirmation timeout in seconds",
        "危険操作の確認タイムアウト（秒）",
        "Тайм-аут подтверждения (сек)",
    )

    sensitive_paths = translations(
        "敏感文件/目录匹配（非管理员不可读，支持通配）",
        "敏感檔案/目錄匹配（非管理員不可讀，支援萬用）",
        "Sensitive file/dir patterns (admin-only read, wildcards allowed)",
        "機密ファイル/ディレクトリのパターン（管理者のみ読取可）",
        "Шаблоны чувствительных файлов (чтение только админам)",
    )

    self_config = translations(
        "允许智能体自我配置：注册 manage_models / manage_mcp / manage_config 工具（仅管理员可用），"
        "配套内置技能教它怎么用；关闭即全部下线",
        "允許智能体自我設定：注册 manage_models / manage_mcp / manage_config 工具（仅管理员可用），"
        "配套内置技能教它怎么用；关闭即全部下线",
        "Agent self-configuration: registers the manage_models / manage_mcp / manage_config admin-only tools, with "
        "built-in skills teaching how to use them; off removes them all",
        "エージェントの自己設定を許可：manage_models / manage_mcp / manage_config ツールを登録（管理者のみ）。"
        "付属の内蔵スキルで使い方を教える。オフで全部無効化",
        "Разрешить агенту самому управлять собой: регистрирует инструменты manage_models / manage_mcp / manage_config "
        "(только админы) со встроенными навыками-подсказками; выключение убирает их все",
    )
