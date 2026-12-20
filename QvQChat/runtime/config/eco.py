"""生态桥配置
生态桥领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .mcp import McpConfig, McpI18n
from .meta import describe, translations

__all__ = ["EcoConfig", "EcoI18n"]


@dataclass
class EcoConfig(McpConfig):
    """生态桥配置字段"""

    eco_exclude: list[str] = field(
        default_factory=lambda: ["QvQChat"],
        metadata=describe("eco_exclude", "不桥接服务目录的模块名单", "eco", 1, "list"),
    )

    eco_include: list[str] = field(
        default_factory=list, metadata=describe("eco_include", "仅桥接这些模块的服务，留空表示全部", "eco", 2, "list")
    )

    eco_prompt_exclude: list[str] = field(
        default_factory=list,
        metadata=describe(
            "eco_prompt_exclude",
            "使用建议不注入系统提示的模块名单（首启引导面板写这里；工具照常桥接，AI 仍可经工具列表发现能力）",
            "eco",
            3,
            "list",
        ),
    )

    eco_safe: list[str] = field(
        default_factory=list,
        metadata=describe(
            "eco_safe",
            "运营方覆盖：强制对所有人开放的服务（「模块:服务」，支持通配）。默认留空——正常由模块经 qvq_access "
            "约定服务自声明；此配置用于抬高未声明服务的权限",
            "eco",
            4,
            "list",
            items="tools",
            dangerous=True,
        ),
    )

    eco_admin: list[str] = field(
        default_factory=list,
        metadata=describe(
            "eco_admin",
            "运营方覆盖：强制仅管理员可用的服务（「模块:服务」，支持通配）。优先级最高——用于否决模块的 safe 自声明",
            "eco",
            5,
            "list",
            items="tools",
            dangerous=True,
        ),
    )

    eco_default_access: str = field(
        default="safe",
        metadata=describe(
            "eco_default_access",
            "未自声明服务的默认访问档：safe 全员可用（默认——TTS/表情包等表达型工具不再对普通成员隐藏）/ admin "
            "仅管理员。改 admin 会把未声明的生态工具整体藏起来，普通用户会话将无法发语音/表情",
            "eco",
            6,
            "select",
            ["safe", "admin"],
        ),
    )

    eco_call_timeout: int = field(
        default=90,
        metadata=describe(
            "eco_call_timeout", "生态服务调用超时（秒，0 不限）：超时向模型如实报错，不挂起回合", "eco", 7, "number"
        ),
    )

    extension_approval: str = field(
        default="installed",
        metadata=describe(
            "extension_approval",
            "扩展审批模式：installed 声明即授予（默认）；approved "
            "声明了敏感权限的第三方扩展需在控制台的扩展页批准后才激活",
            "eco",
            8,
            "select",
            ["installed", "approved"],
        ),
    )

    extension_approved: list[str] = field(
        default_factory=list,
        metadata=describe("extension_approved", "已批准的扩展 id 名单；在控制台批准扩展时写入", "eco", 9, "list"),
    )

    extension_denied: dict[str, list[str]] = field(
        default_factory=dict,
        metadata=describe(
            "extension_denied",
            "按扩展 id 拒绝的权限：{扩展 id: [权限名, ...]}，权限名写 * 表示拒绝该扩展的全部权限",
            "eco",
            10,
            "json",
            dangerous=True,
        ),
    )

    extension_disabled: list[str] = field(
        default_factory=list,
        metadata=describe("extension_disabled", "已停用的扩展 id 名单；在控制台停用扩展时写入", "eco", 11, "list"),
    )


class EcoI18n(McpI18n):
    """生态桥配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    eco_exclude = translations(
        "不桥接服务目录的模块名单",
        "不橋接服務目錄的模組名單",
        "Modules excluded from the service bridge",
        "サービスブリッジから除外するモジュール",
        "Модули, исключённые из моста служб",
    )

    eco_include = translations(
        "仅桥接这些模块的服务，留空表示全部",
        "僅橋接這些模組的服務，留空表示全部",
        "Only bridge these modules, empty for all",
        "これらのモジュールのみブリッジ。空欄で全て",
        "Мостить только эти модули; пусто — все",
    )

    eco_prompt_exclude = translations(
        "使用建议不注入系统提示的模块名单（首启引导面板写这里；工具照常桥接，AI 仍可经工具列表发现能力）",
        "使用建議不注入系統提示的模組名單（首啟引導面板寫這裡；工具照常橋接，AI 仍可經工具列表發現能力）",
        "Modules whose usage hints are excluded from the system prompt (set by the onboarding panel; tools stay "
        "bridged and discoverable in the tool list)",
        "使用ヒントをシステムプロンプトに注入しないモジュール一覧（初回案内パネルが書き込む。"
        "ツールは通常どおりブリッジされ一覧で発見可能）",
        "Модули, чьи подсказки не добавляются в системный промпт (заполняет панель онбординга; инструменты по-прежнему "
        "доступны в списке)",
    )

    eco_safe = translations(
        "运营方覆盖：强制对所有人开放的服务（「模块:服务」，支持通配）。默认留空——正常由模块经 qvq_access "
        "约定服务自声明安全调用",
        "營運方覆寫：強制對所有人開放的服務（「模組:服務」，支援萬用）。預設留空——由模組經 qvq_access 自宣告",
        "Operator override: force these services open to everyone (module:service, wildcards). Empty by default — "
        "modules self-declare via qvq_access",
        "運用者による上書き：全員に開放するサービス（module:service、ワイルドカード可）。通常はモジュールが qvq_access "
        "で自己宣言",
        "Переопределение оператора: принудительно открыть сервисы всем (модуль:сервис, маски). Обычно модули сами "
        "объявляют через qvq_access",
    )

    eco_admin = translations(
        "运营方覆盖：强制仅管理员可用的服务（「模块:服务」，支持通配）。优先级最高，用于否决模块的 safe 自声明",
        "營運方覆寫：強制僅管理員可用的服務（支援萬用）。優先級最高，用於否決模組的 safe 自宣告",
        "Operator override: force these services admin-only (module:service, wildcards). Highest priority — vetoes a "
        "module's safe declaration",
        "運用者による上書き：管理者専用を強制（ワイルドカード可）。モジュールの safe 宣言を否決",
        "Переопределение оператора: принудительно только для админов (маски). Отменяет объявление safe модулем",
    )

    eco_default_access = translations(
        "未自声明服务的默认访问档：safe 全员可用（默认——TTS/表情包等表达型工具不再对普通成员隐藏）/ admin 仅管理员。改 "
        "admin 会把未声明的生态工具整体藏起来，普通用户会话将无法发语音/表情",
        "未自宣告服務的預設存取檔：safe 全員可用（預設——TTS/表情包等表達型工具不再對普通成員隱藏）/ admin 僅管理員。改 "
        "admin 會把未宣告的生態工具整體藏起來，普通使用者會話將無法發語音/表情",
        "Default access for services without their own declaration: safe = everyone (default; expressive tools like "
        "TTS/stickers are visible to members) / admin = admins only. Setting admin hides undeclared ecosystem tools "
        "and ordinary users lose voice/stickers",
        "自己宣言のないサービスの既定アクセス：safe 全員（既定。TTS/ステッカーなど表現系ツールを一般メンバーにも開放）"
        "/ admin 管理者のみ。admin にすると未宣言のエコツールが隠れ、一般ユーザーは音声/ステッカーを送れなくなる",
        "Доступ по умолчанию для сервисов без собственного объявления: safe — всем (по умолчанию; TTS/стикеры видны "
        "обычным участникам) / admin — только админам. При admin необъявленные инструменты скрываются, обычные "
        "пользователи теряют голос/стикеры",
    )

    eco_call_timeout = translations(
        "生态服务调用超时（秒，0 不限）：超时向模型如实报错，不挂起回合",
        "生態服務呼叫逾時（秒，0 不限）：逾時向模型如實報錯，不掛起回合",
        "Ecosystem service call timeout in seconds (0 = unlimited): on timeout report the error to the model instead "
        "of hanging the turn",
        "エコサービス呼び出しのタイムアウト（秒、0=無制限）：超過時はモデルにエラーを返し、ターンを止めない",
        "Тайм-аут вызова сервисов экосистемы (сек, 0 = без лимита): при превышении вернуть ошибку модели, не "
        "подвешивая ход",
    )

    extension_approval = translations(
        "扩展审批模式：installed 声明即授予（默认）；approved 声明了敏感权限的第三方扩展需在控制台的扩展页批准后才激活",
        "擴展審批模式：installed 宣告即授予（預設）；approved 宣告了敏感權限的第三方擴展需在控制台的擴展頁批准後才啟動",
        "Extension approval mode: installed = grant on declaration (default); approved = third-party extensions "
        "declaring sensitive permissions stay inactive until approved on the console extensions page",
        "拡張承認モード：installed は宣言で即許可（既定）/ approved "
        "は機密権限を宣言した第三者の拡張がコンソールの拡張ページで承認されるまで無効",
        "Режим одобрения расширений: installed — выдавать права по объявлению (по умолчанию); approved — сторонние "
        "расширения с чувствительными правами активируются только после одобрения на странице расширений",
    )

    extension_approved = translations(
        "已批准的扩展 id 名单；在控制台批准扩展时写入",
        "已批准的擴展 id 名單；在控制台批准擴展時寫入",
        "Approved extension ids; written when approving an extension in the console",
        "承認済み拡張 id 一覧。コンソールで拡張を承認したときに書き込まれる",
        "Список одобренных id расширений; заполняется при одобрении в консоли",
    )

    extension_denied = translations(
        "按扩展 id 拒绝的权限：{扩展 id: [权限名, ...]}，权限名写 * 表示拒绝该扩展的全部权限",
        "按擴展 id 拒絕的權限：{擴展 id: [權限名, ...]}，權限名寫 * 表示拒絕該擴展的全部權限",
        'Denied permissions by extension id: {extension_id: [permission, ...]}; "*" denies all permissions of that '
        "extension",
        "拡張 id 別に拒否する権限：{拡張 id: [権限名, ...]}。権限名に * を書くとその拡張の全権限を拒否",
        "Запрещённые права по id расширения: {id: [право, ...]}; «*» запрещает все права этого расширения",
    )

    extension_disabled = translations(
        "已停用的扩展 id 名单；在控制台停用扩展时写入",
        "已停用的擴展 id 名單；在控制台停用擴展時寫入",
        "Disabled extension ids; written when disabling an extension in the console",
        "無効化された拡張 id 一覧。コンソールで無効化したときに書き込まれる",
        "Список отключённых id расширений; заполняется при отключении в консоли",
    )
