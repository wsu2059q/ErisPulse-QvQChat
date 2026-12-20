"""工具配置
工具领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .chat_maintenance import ChatMaintenanceConfig, ChatMaintenanceI18n
from .meta import describe, translations

__all__ = ["ToolsConfig", "ToolsI18n"]


@dataclass
class ToolsConfig(ChatMaintenanceConfig):
    """工具配置字段"""

    tool_timeout: int = field(
        default=120, metadata=describe("tool_timeout", "单次工具调用超时（秒）", "tools", 1, "number")
    )

    max_tool_rounds: int = field(
        default=50,
        metadata=describe(
            "max_tool_rounds",
            "工具循环最大轮数（硬上限；剩 3 轮时自动提醒模型收敛，不会中途强制收尾）",
            "tools",
            2,
            "number",
        ),
    )

    max_tool_calls: int = field(
        default=150, metadata=describe("max_tool_calls", "单次对话工具调用总次数上限", "tools", 3, "number")
    )

    disabled_tools: list[str] = field(
        default_factory=list,
        metadata=describe(
            "disabled_tools", "禁用的工具名列表（支持 eco_/mcp_/插件名. 前缀通配）", "tools", 4, "list", items="tools"
        ),
    )

    tools_fallback: str = field(
        default="strip",
        metadata=describe(
            "tools_fallback",
            "池中无支持工具调用的模型时的降级：strip 去掉工具并在提示词中说明（默认，保证必答）/ strict 直接报错 / off "
            "照常携带工具",
            "tools",
            5,
            "select",
            ["strip", "strict", "off"],
        ),
    )

    tool_self_heal: bool = field(
        default=True,
        metadata=describe(
            "tool_self_heal",
            "工具自愈：同一工具连续两次调用失败时向模型注入一条修正提示（含错误摘要），让它自行调整参数重试；"
            "调用成功即重置计数",
            "tools",
            6,
            "switch",
        ),
    )

    skill_induct: bool = field(
        default=True,
        metadata=describe(
            "skill_induct",
            "技能自动习得：注册 save_skill "
            '工具并在系统提示中说明——用户要求"记住这个做法"时把多步任务的做法保存为可复用技能',
            "tools",
            7,
            "switch",
        ),
    )

    tool_select: str = field(
        default="auto",
        metadata=describe(
            "tool_select",
            "动态工具注入：auto 可见工具数超过阈值时先用廉价模型挑子集 / on 总是挑 / off 关闭（全量注入）。"
            "选择失败或超时自动回退全量",
            "tools",
            8,
            "select",
            ["auto", "on", "off"],
        ),
    )

    tool_select_threshold: int = field(
        default=50,
        metadata=describe(
            "tool_select_threshold",
            "工具数超过该值才启用动态注入（auto 模式）；默认 50——更少的工具全量注入更稳（筛选有选漏与首回合延迟成本），"
            "50 个约 10k+ token 时筛选才开始划算",
            "tools",
            9,
            "number",
        ),
    )

    tool_select_top_k: int = field(
        default=16,
        metadata=describe(
            "tool_select_top_k",
            "动态注入最多保留的工具数（send_message 等核心工具与联网/文档工具始终保留）",
            "tools",
            10,
            "number",
        ),
    )

    tool_select_model: str = field(
        default="",
        metadata=describe(
            "tool_select_model",
            "工具选择用的模型（模型池 id），留空跟随 task_models.toolselect 或池内最便宜模型",
            "tools",
            11,
            "text",
            placeholder="provider:model",
        ),
    )

    tool_select_ttl: int = field(
        default=180,
        metadata=describe(
            "tool_select_ttl",
            "工具选择结果的会话级缓存秒数（同一话题连续回合跳过小模型调用，0 不缓存）",
            "tools",
            12,
            "number",
        ),
    )

    tool_select_timeout: float = field(
        default=3.0,
        metadata=describe("tool_select_timeout", "工具选择调用超时（秒），超时回退全量注入", "tools", 13, "number"),
    )

    tool_inject_mode: str = field(
        default="intelligent",
        metadata=describe(
            "tool_inject_mode",
            "工具注入策略：intelligent 智能注入（按模型与预算自适应）/ retrieval 总是检索注入 / full 总是全量注入 / legacy 旧的小模型选择器",
            "tools",
            25,
            "select",
            ["intelligent", "retrieval", "full", "legacy"],
        ),
    )

    tool_inject_threshold: int = field(
        default=12,
        metadata=describe(
            "tool_inject_threshold",
            "候选工具数不超过该值时直接全量注入，不启用检索与工具查找",
            "tools",
            26,
            "number",
            minimum=0,
            maximum=1000,
        ),
    )

    tool_inject_top_k: int = field(
        default=10,
        metadata=describe(
            "tool_inject_top_k",
            "检索注入每轮最多选取的相关工具数（核心工具与系统提示点名的工具另计）",
            "tools",
            27,
            "number",
            minimum=1,
            maximum=100,
        ),
    )

    tool_inject_budget_tokens: int = field(
        default=4000,
        metadata=describe(
            "tool_inject_budget_tokens",
            "工具 schema 的 token 预算（0 不限）；检索注入按预算裁减，已知上下文长度时再按上下文的 25% 封顶",
            "tools",
            28,
            "number",
            minimum=0,
        ),
    )

    tool_full_inject_models: list[str] = field(
        default_factory=list,
        metadata=describe(
            "tool_full_inject_models",
            "始终全量注入工具的模型名单（glob 通配，如 ollama:*、*:qwen*）；适用于必须一次性提供全部工具的模型",
            "tools",
            29,
            "list",
        ),
    )

    tool_select_always_include: list[str] = field(
        default_factory=list,
        metadata=describe(
            "tool_select_always_include",
            "检索注入时始终保留的工具名或前缀通配（如 eco_QvQMemes_*）",
            "tools",
            30,
            "list",
            items="tools",
        ),
    )

    tool_search_enabled: bool = field(
        default=True,
        metadata=describe(
            "tool_search_enabled",
            "工具查找：注入 tool_search 元工具，模型可搜索未加载工具并在下一轮自动加载",
            "tools",
            31,
            "switch",
        ),
    )

    tool_search_max_results: int = field(
        default=5,
        metadata=describe(
            "tool_search_max_results", "tool_search 单次最多返回并激活的工具数", "tools", 32, "number", minimum=1, maximum=20
        ),
    )

    tool_activate_ttl: int = field(
        default=300,
        metadata=describe(
            "tool_activate_ttl",
            "会话级工具激活缓存秒数：同一会话里通过 tool_search 或直接调用激活过的工具在 TTL 内保持可用（0 关闭）",
            "tools",
            33,
            "number",
            minimum=0,
        ),
    )

    web_tools_enabled: bool = field(
        default=True,
        metadata=describe(
            "web_tools_enabled",
            "内置联网工具：注册 web_search（聚合搜索）与 web_fetch（网页转文本）",
            "tools",
            14,
            "switch",
        ),
    )

    web_timeout: int = field(default=20, metadata=describe("web_timeout", "联网请求超时（秒）", "tools", 15, "number"))

    web_search_engine: str = field(
        default="bing",
        metadata=describe(
            "web_search_engine",
            "web_search 搜索源：bing（默认，国内直连）/ baidu / sogou / so360 / duckduckgo；首选失败或无结果时自动按 "
            "bing→baidu→sogou→duckduckgo 兜底",
            "tools",
            16,
            "text",
        ),
    )

    web_search_results: int = field(
        default=5, metadata=describe("web_search_results", "web_search 返回结果条数", "tools", 17, "number")
    )

    web_fetch_chars: int = field(
        default=6000, metadata=describe("web_fetch_chars", "web_fetch 返回正文最大字符数", "tools", 18, "number")
    )

    multi_agent: bool = field(
        default=True,
        metadata=describe(
            "multi_agent",
            "多智能体：注册 spawn_agent 工具并在提示词中教模型把耗时的抓取/检索/长内容任务派给子智能体，"
            "自己先回复用户进度",
            "tools",
            18,
            "switch",
        ),
    )

    subjob_timeout: int = field(
        default=900,
        metadata=describe(
            "subjob_timeout", "后台子智能体单任务超时秒数（超时按失败回报发起会话；0 不限时）", "tools", 19, "number"
        ),
    )

    subagent_report_forward: bool = field(
        default=False,
        metadata=describe(
            "subagent_report_forward",
            "后台任务回报打包转发卡：关闭时完成/失败通知以普通消息直发（带〔后台任务〕来源行，推荐）；"
            "开启时消化轮恢复合并转发卡（卡内首节点含来源行）",
            "tools",
            19,
            "switch",
        ),
    )

    subagent_progress_on: bool = field(
        default=False,
        metadata=describe(
            "subagent_progress_on",
            "后台任务里程碑播报：运行中每个工具轮次向发起会话发一句轻量进度（同任务 5 分钟至多一条，"
            "默认关——过程可在编排页/子会话页拉取）",
            "tools",
            19,
            "switch",
        ),
    )

    subagent_label_on: bool = field(
        default=True,
        metadata=describe(
            "subagent_label_on",
            "子智能体直发身份头：子智能体直接向用户发消息时首行加「以下为子智能体的进度更新」，让用户知道来源",
            "tools",
            19,
            "switch",
        ),
    )

    file_tools_enabled: bool = field(
        default=True,
        metadata=describe(
            "file_tools_enabled",
            "文件工作区沙箱工具（list/read/write/delete/download/zip + send_message file_path）："
            "所有文件活动框死在本会话工作区内，敏感名（*.env/*.db/config*）拒绝读取，全部走审计",
            "tools",
            19,
            "switch",
        ),
    )

    file_workdir: str = field(
        default="data/QvQChat/work",
        metadata=describe("file_workdir", "文件工作区根目录（每会话一个子目录）", "tools", 20, "text"),
    )

    file_max_read_chars: int = field(
        default=20000, metadata=describe("file_max_read_chars", "read_file 单次返回最大字符数", "tools", 21, "number")
    )

    file_max_write_chars: int = field(
        default=200000,
        metadata=describe("file_max_write_chars", "write_file 单次写入最大字符数", "tools", 22, "number"),
    )

    file_max_download_mb: int = field(
        default=20,
        metadata=describe("file_max_download_mb", "download_file 单文件大小上限（MB）", "tools", 23, "number"),
    )

    file_extra_dirs: list[str] = field(
        default_factory=lambda: ["data"],
        metadata=describe(
            "file_extra_dirs",
            "可发送的额外目录白名单（沙箱外的只读发送来源；默认放行整个 data "
            "树——TTS/表情包等生态模块的产物文件可直接经 send_message 发出）。写入/删除仍严格限会话沙箱",
            "tools",
            24,
            "list",
        ),
    )


class ToolsI18n(ChatMaintenanceI18n):
    """工具配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    tool_timeout = translations(
        "单次工具调用超时（秒）",
        "單次工具呼叫逾時（秒）",
        "Per tool-call timeout in seconds",
        "ツール呼び出しのタイムアウト（秒）",
        "Тайм-аут вызова инструмента (сек)",
    )

    max_tool_rounds = translations(
        "工具循环最大轮数",
        "工具循環最大輪數",
        "Max tool-loop rounds",
        "ツールループの最大回数",
        "Макс. раундов цикла инструментов",
    )

    max_tool_calls = translations(
        "单次对话工具调用总次数上限",
        "單次對話工具呼叫總次數上限",
        "Max total tool calls per conversation",
        "1 回の会話でのツール呼び出し上限",
        "Макс. вызовов инструментов за диалог",
    )

    disabled_tools = translations(
        "禁用的工具名列表（支持 eco_/mcp_ 前缀通配）",
        "停用的工具名列表（支援 eco_/mcp_ 前綴萬用）",
        "Disabled tool names, prefix wildcards allowed",
        "無効化ツール名一覧（eco_/mcp_ 接頭辞ワイルドカード可）",
        "Отключённые инструменты (допустимы префиксы eco_/mcp_)",
    )

    tools_fallback = translations(
        "池中无支持工具调用的模型时的降级：strip 去掉工具并在提示词中说明（默认，保证必答）/ strict 直接报错 / off "
        "照常携带工具",
        "池中无支持工具调用的模型时的降级：strip 去掉工具并在提示词中说明（預設，保证必答）/ strict 直接报错 / off "
        "照常携带工具",
        "When no model supports tool calls: strip = remove tools and note it / strict = raise / off = send tools "
        "anyway",
        "プールにツール呼び出し対応モデルがない場合のフォールバック：strip はツールを外しプロンプトで明示"
        "（既定、必ず回答）/ strict は即エラー / off はツール付きのまま送信",
        "Фолбэк, когда в пуле нет модели с поддержкой вызовов инструментов: strip — убрать инструменты и пояснить в "
        "промпте (по умолчанию, гарантирует ответ) / strict — сразу ошибка / off — всё равно отправлять с "
        "инструментами",
    )

    tool_self_heal = translations(
        "工具自愈：同一工具连续两次调用失败时向模型注入一条修正提示（含错误摘要），让它自行调整参数重试；"
        "调用成功即重置计数",
        "工具自愈：同一工具连续两次调用失敗时向模型注入一条修正提示（含错误摘要），让它自行调整参数重试；"
        "调用成功即重置计数",
        "Inject an error digest after the same tool fails twice so the model can fix arguments and retry",
        "ツール自己修復：同一ツールが 2 回連続で失敗したら修正ヒント（エラー概要付き）をモデルへ注入し、"
        "パラメータを自調整して再試行させる。成功でカウントをリセット",
        "Самолечение инструментов: после двух подряд сбоев одного инструмента модели внедряется подсказка-исправление "
        "(со сводкой ошибки), чтобы она сама поправила аргументы и повторила; успех сбрасывает счётчик",
    )

    skill_induct = translations(
        "技能自动习得：注册 save_skill 工具并在系统提示中说明——用户要求\\",
        "技能自動习得：注册 save_skill 工具并在系统提示中说明——用户要求\\",
        "Skill auto-induction: registers save_skill and notes in the system prompt that when the user asks to "
        '"remember this approach", the multi-step procedure is saved as a reusable skill',
        "スキル自動習得：save_skill ツールを登録し、システムプロンプトで案内——ユーザーが「このやり方を覚えて」と"
        "頼んだら、複数ステップの手順を再利用可能なスキルとして保存",
        "Автоусвоение навыков: регистрирует save_skill и поясняет в системном промпте — когда пользователь просит "
        "«запомни этот подход», многошаговый приём сохраняется как переиспользуемый навык",
    )

    tool_select = translations(
        "动态工具注入：auto 可见工具数超过阈值时先用廉价模型挑子集 / on 总是挑 / off 关闭（全量注入）。"
        "选择失败或超时自动回退全量",
        "動態工具注入：auto 超過閾值時先挑子集 / on 總是挑 / off 關閉（全量注入）。失敗或逾時自動回退全量",
        "Dynamic tool injection: auto picks a subset via a cheap model once the tool count passes the threshold / on "
        "always / off = full list. Failures fail open.",
        "動的ツール注入：auto は閾値超過時に安価モデルでサブセット選択 / on 常に / off は全量。"
        "失敗時は全量にフォールバック",
        "Динамическая инъекция инструментов: auto выбирает подмножество дешёвой моделью после порога / on всегда / off "
        "— весь список. При сбое — откат к полному списку",
    )

    tool_select_threshold = translations(
        "工具数超过该值才启用动态注入（auto 模式）",
        "工具數超過該值才啟用動態注入（auto 模式）",
        "Dynamic injection kicks in only above this tool count (auto mode)",
        "このツール数以上で動的注入を有効化（auto）",
        "Динамическая инъекция включается выше этого числа инструментов (auto)",
    )

    tool_select_top_k = translations(
        "动态注入最多保留的工具数（send_message 等核心工具始终保留）",
        "動態注入最多保留的工具數（核心工具始終保留）",
        "Max tools kept by dynamic injection (core tools like send_message always stay)",
        "動的注入で保持する最大ツール数（send_message などは常に保持）",
        "Максимум инструментов при динамической инъекции (send_message и др. остаются всегда)",
    )

    tool_select_model = translations(
        "工具选择用的模型（模型池 id），留空跟随 task_models.toolselect 或池内最便宜模型",
        "工具選擇用的模型（模型池 id），留空跟隨 task_models.toolselect 或最便宜模型",
        "Model used for tool selection (pool id); empty = task_models.toolselect or the cheapest model",
        "ツール選択に使うモデル（空欄は task_models.toolselect または最安モデル）",
        "Модель для выбора инструментов (id из пула); пусто — task_models.toolselect или самая дешёвая",
    )

    tool_select_ttl = translations(
        "工具选择结果的会话级缓存秒数（同一话题连续回合跳过小模型调用，0 不缓存）",
        "工具選擇結果的會話級快取秒數（0 不快取）",
        "Per-session cache TTL for the tool selection (0 = no cache)",
        "ツール選択結果のセッション内キャッシュ TTL（0 で無効）",
        "TTL кэша выбора инструментов на сессию (0 — без кэша)",
    )

    tool_select_timeout = translations(
        "工具选择调用超时（秒），超时回退全量注入",
        "工具選擇呼叫逾時（秒），逾時回退全量注入",
        "Tool-selection call timeout in seconds; timeout falls back to the full list",
        "ツール選択呼び出しのタイムアウト（秒）。超過時は全量にフォールバック",
        "Тайм-аут вызова выбора инструментов (сек); при превышении — полный список",
    )

    tool_inject_mode = translations(
        "工具注入策略：intelligent 智能注入（按模型与预算自适应）/ retrieval 总是检索注入 / full 总是全量注入 / legacy 旧的小模型选择器",
        "工具注入策略：intelligent 智慧注入（依模型與預算自適應）/ retrieval 總是檢索注入 / full 總是全量注入 / legacy 舊的小模型選擇器",
        "Tool injection strategy: intelligent = adapt per model and budget / retrieval = always retrieval-based / "
        "full = always inject every tool / legacy = old cheap-model selector",
        "ツール注入戦略：intelligent はモデルと予算に応じて自動選択 / retrieval は常に検索注入 / full は常に全量注入 / "
        "legacy は従来の安価モデル選択",
        "Стратегия инъекции инструментов: intelligent — адаптивно по модели и бюджету / retrieval — всегда поиск / "
        "full — всегда весь список / legacy — старый выбор дешёвой моделью",
    )

    tool_inject_threshold = translations(
        "候选工具数不超过该值时直接全量注入，不启用检索与工具查找",
        "候選工具數不超過該值時直接全量注入，不啟用檢索與工具尋找",
        "Inject all candidate tools directly when the count is at or below this value (no retrieval or tool search)",
        "候補ツール数がこの値以下のときは検索やツール探索を使わず全量注入します",
        "Если число инструментов не превышает это значение, внедрять все сразу без поиска и tool_search",
    )

    tool_inject_top_k = translations(
        "检索注入每轮最多选取的相关工具数（核心工具与系统提示点名的工具另计）",
        "檢索注入每輪最多選取的相關工具數（核心工具與系統提示點名的工具另計）",
        "Max relevant tools picked by retrieval per round (core and prompt-mentioned tools are additional)",
        "検索注入で 1 ラウンドに選ぶ関連ツールの最大数（コアとプロンプト明記分は別枠）",
        "Максимум релевантных инструментов, выбираемых поиском за раунд (основные и упомянутые в промпте — сверх этого)",
    )

    tool_inject_budget_tokens = translations(
        "工具 schema 的 token 预算（0 不限）；检索注入按预算裁减，已知上下文长度时再按上下文的 25% 封顶",
        "工具 schema 的 token 預算（0 不限）；檢索注入依預算裁減，已知上下文長度時再以上下文的 25% 封頂",
        "Token budget for tool schemas (0 = unlimited); retrieval trims to fit, and known context lengths cap it at 25% of context",
        "ツール schema のトークン予算（0 は無制限）。検索注入は予算内に収め、既知のコンテキスト長がある場合はその 25% を上限にします",
        "Бюджет токенов для схем инструментов (0 — без лимита); поисковая инъекция урезается под бюджет, а при известной длине контекста — не более 25% контекста",
    )

    tool_full_inject_models = translations(
        "始终全量注入工具的模型名单（glob 通配，如 ollama:*、*:qwen*）；适用于必须一次性提供全部工具的模型",
        "始終全量注入工具的模型名單（glob 萬用，如 ollama:*、*:qwen*）；適用於必須一次提供全部工具的模型",
        "Model patterns that always receive every tool (glob, e.g. ollama:* or *:qwen*); use for models that need the full list at once",
        "常に全ツールを注入するモデル名のパターン（glob 例 ollama:*、*:qwen*）。全量を一度に渡す必要があるモデル向け",
        "Шаблоны моделей, всегда получающих все инструменты (glob, напр. ollama:* или *:qwen*); для моделей, которым нужен полный список сразу",
    )

    tool_select_always_include = translations(
        "检索注入时始终保留的工具名或前缀通配（如 eco_QvQMemes_*）",
        "檢索注入時始終保留的工具名或前綴萬用（如 eco_QvQMemes_*）",
        "Tool names or prefix wildcards always kept during retrieval injection (e.g. eco_QvQMemes_*)",
        "検索注入でも常に残すツール名や接頭辞ワイルドカード（例 eco_QvQMemes_*）",
        "Имена инструментов или префиксы, всегда сохраняемые при поисковой инъекции (напр. eco_QvQMemes_*)",
    )

    tool_search_enabled = translations(
        "工具查找：注入 tool_search 元工具，模型可搜索未加载工具并在下一轮自动加载",
        "工具尋找：注入 tool_search 元工具，模型可搜尋未載入工具並在下一輪自動載入",
        "Tool search: inject the tool_search meta-tool so the model can find hidden tools and load them next round",
        "ツール探索：tool_search メタツールを注入し、未読み込みツールを検索して次ラウンドで自動読み込みできます",
        "Поиск инструментов: внедрить мета-инструмент tool_search, чтобы модель находила скрытые инструменты и подключала их в следующем раунде",
    )

    tool_search_max_results = translations(
        "tool_search 单次最多返回并激活的工具数",
        "tool_search 單次最多回傳並啟用的工具數",
        "Max tools returned and activated by a single tool_search call",
        "1 回の tool_search で返し有効化するツールの最大数",
        "Максимум инструментов, возвращаемых и активируемых за один вызов tool_search",
    )

    tool_activate_ttl = translations(
        "会话级工具激活缓存秒数：同一会话里通过 tool_search 或直接调用激活过的工具在 TTL 内保持可用（0 关闭）",
        "會話級工具啟用快取秒數：同一會話裡透過 tool_search 或直接呼叫啟用過的工具在 TTL 內保持可用（0 關閉）",
        "Per-session TTL in seconds for tools activated by tool_search or direct hidden calls (0 disables)",
        "セッション単位のツール有効化キャッシュ秒数：tool_search や直接呼び出しで有効化されたツールを TTL 内保持します（0 で無効）",
        "Время жизни кэша активации инструментов на сессию в секундах: инструменты, активированные через tool_search или прямым вызовом, остаются доступными в пределах TTL (0 — выключено)",
    )

    web_tools_enabled = translations(
        "内置联网工具：注册 web_search（DuckDuckGo 搜索）与 web_fetch（网页转文本）",
        "內建聯網工具：註冊 web_search 與 web_fetch",
        "Built-in web tools: registers web_search (DuckDuckGo) and web_fetch (page to text)",
        "組み込み Web ツール：web_search と web_fetch を登録",
        "Встроенные веб-инструменты: web_search и web_fetch",
    )

    web_timeout = translations(
        "联网请求超时（秒）",
        "聯網請求逾時（秒）",
        "Web request timeout in seconds",
        "Web リクエストのタイムアウト（秒）",
        "Тайм-аут веб-запросов (сек)",
    )

    web_search_engine = translations(
        "web_search 搜索源：bing（默认，国内直连）/ baidu / sogou / so360 / duckduckgo；首选失败或无结果时自动按 "
        "bing→baidu→sogou→duckduckgo 兜底",
        "web_search 搜尋來源：bing（預設，國內直連）/ baidu / sogou / so360 / duckduckgo；首選失敗或無結果時自動按 "
        "bing→baidu→sogou→duckduckgo 兜底",
        "web_search engine: bing (default, direct in China) / baidu / sogou / so360 / duckduckgo; falls back in order "
        "bing→baidu→sogou→duckduckgo on failure or empty results",
        "web_search の検索元：bing（既定、中国国内直結）/ baidu / sogou / so360 / duckduckgo。失敗や結果なしの場合は "
        "bing→baidu→sogou→duckduckgo の順にフォールバック",
        "Поисковик web_search: bing (по умолчанию, прямой доступ в КНР) / baidu / sogou / so360 / duckduckgo; при сбое "
        "или пустом результате резерв bing→baidu→sogou→duckduckgo",
    )

    web_search_results = translations(
        "web_search 返回结果条数",
        "web_search 回傳結果條數",
        "Number of web_search results",
        "web_search の結果件数",
        "Число результатов web_search",
    )

    web_fetch_chars = translations(
        "web_fetch 返回正文最大字符数",
        "web_fetch 回傳正文最大字元數",
        "Max characters returned by web_fetch",
        "web_fetch が返す最大文字数",
        "Максимум символов от web_fetch",
    )

    multi_agent = translations(
        "多智能体：注册 spawn_agent 工具并在提示词中教模型把耗时的抓取/检索/长内容任务派给子智能体，自己先回复用户进度",
        "多智慧代理：註冊 spawn_agent 工具並教模型把耗時任務派給子代理，先回覆使用者進度",
        "Multi-agent: registers spawn_agent and teaches the model to delegate slow fetch/research subtasks to a "
        "sub-agent while reporting progress to the user first",
        "マルチエージェント：spawn_agent を登録し、時間のかかるタスクをサブエージェントに委譲するよう指示",
        "Мультиагентность: регистрирует spawn_agent и учит модель делегировать долгие подзадачи, сообщая пользователю "
        "прогресс",
    )

    subjob_timeout = translations(
        "后台子智能体单任务超时秒数（超时按失败回报发起会话；0 不限时）",
        "後台子智慧代理單任務逾時秒數（逾時按失敗回報發起會話；0 不限時）",
        "Background sub-agent task timeout in seconds (reported as failure to the parent session; 0 = unlimited)",
        "バックグラウンド子エージェントの 1 タスクのタイムアウト秒数（超過時は失敗として親セッションへ報告、0=無制限）",
        "Тайм-аут фоновой задачи субагента в секундах (по истечении — ошибка в родительскую сессию; 0 = без лимита)",
    )

    subagent_report_forward = translations(
        "后台任务回报打包转发卡：关闭时完成/失败通知以普通消息直发（带〔后台任务〕来源行，推荐）；"
        "开启时消化轮恢复合并转发卡（卡内首节点含来源行）",
        "後台任務回報打包轉發卡：關閉時完成/失敗通知以普通訊息直發（帶〔後台任務〕來源行，推薦）；"
        "開啟時消化輪恢復合併轉發卡（卡內首節點含來源行）",
        "Pack background task reports into a merged-forward card: off sends completion/failure as plain messages with "
        "a [background task] source line (recommended); on restores the card on the digestion turn (source line in "
        "first node)",
        "バックグラウンドタスクの報告をカード化："
        "オフは完了/失敗を通常メッセージで直接送信（〔バックグラウンドタスク〕行付き、推奨）。"
        "オンは消化ターンでカードを復元（先頭ノードに來源行）",
        "Упаковывать отчёты фоновых задач в карточку пересылки: выкл. — обычные сообщения с строкой источника "
        "〔фоновая задача〕 (рекомендуется); вкл. — карточка при ходе усвоения (строка источника в первом узле)",
    )

    subagent_progress_on = translations(
        "后台任务里程碑播报：运行中每个工具轮次向发起会话发一句轻量进度（同任务 5 分钟至多一条，"
        "默认关——过程可在编排页/子会话页拉取）",
        "後台任務里程碑播報：運行中每個工具輪次向發起會話發一句輕量進度（同任務 5 分鐘至多一條，"
        "預設關——過程可在編排頁/子會話頁拉取）",
        "Background task milestone notices: emit one lightweight progress line per tool round to the parent session "
        "(at most one per task per 5 min; off by default — progress is available in orchestration/sub-session pages)",
        "バックグラウンドタスクの進捗通知：実行中にツールラウンドごとに軽い進捗を親セッションへ 1 行（同タスク 5 "
        "分に最大 1 回、既定オフ。進捗は編成/子セッションページで確認可）",
        "Уведомления о вехах фоновых задач: одна лёгкая строка прогресса на круг инструментов в родительскую сессию "
        "(не чаще 1 раза в 5 мин; по умолчанию выкл. — прогресс виден на страницах оркестрации/подсессий)",
    )

    subagent_label_on = translations(
        "子智能体直发身份头：子智能体直接向用户发消息时首行加「以下为子智能体的进度更新」，让用户知道来源",
        "子智慧代理直發身分頭：子智慧代理直接向使用者發訊息時首行加「以下為子智慧代理的進度更新」，讓使用者知道來源",
        'Sub-agent identity header: prepend "Sub-agent progress update" when a sub-agent messages users directly, so '
        "the source is clear",
        "子エージェント直送の身分ヘッダー："
        "子エージェントがユーザーへ直接送るメッセージの先頭に「以下は子エージェントの進捗更新」を付与し、出所を明示",
        "Заголовок субагента: при прямом сообщении пользователю добавлять в первую строку «Обновление от субагента», "
        "чтобы был понятен источник",
    )

    file_tools_enabled = translations(
        "文件工作区沙箱工具（list/read/write/delete/download/zip + send_message file_path）："
        "所有文件活动框死在本会话工作区内，敏感名（*.env/*.db/config*）拒绝读取，全部走审计",
        "檔案工作區沙箱工具（list/read/write/delete/download/zip + send_message file_path）："
        "所有檔案活動框死在本會話工作區內，敏感名（*.env/*.db/config*）拒絕讀取，全部走審計",
        "Workspace sandbox file tools (list/read/write/delete/download/zip + send_message file_path): all file "
        "activity stays inside the session workspace; sensitive names (*.env/*.db/config*) are read-denied; everything "
        "audited",
        "ファイルワークスペースサンドボックスツール（list/read/write/delete/download/zip + send_message file_path）："
        "ファイル操作はセッション作業領域内に限定、機密名（*.env/*.db/config*）は読み取り拒否、全て監査",
        "Песочница файловых инструментов (list/read/write/delete/download/zip + send_message file_path): все операции "
        "внутри рабочей папки сессии, чувствительные имена (*.env/*.db/config*) запрещены к чтению, всё аудируется",
    )

    file_workdir = translations(
        "文件工作区根目录（每会话一个子目录）",
        "檔案工作區根目錄（每會話一個子目錄）",
        "Workspace root directory (one subdirectory per session)",
        "ファイルワークスペースのルートディレクトリ（セッションごとに 1 サブディレクトリ）",
        "Корневой каталог рабочей области (по одному подкаталогу на сессию)",
    )

    file_max_read_chars = translations(
        "read_file 单次返回最大字符数",
        "read_file 單次回傳最大字元數",
        "Max characters returned by read_file",
        "read_file が 1 回に返す最大文字数",
        "Максимум символов, возвращаемых read_file",
    )

    file_max_write_chars = translations(
        "write_file 单次写入最大字符数",
        "write_file 單次寫入最大字元數",
        "Max characters written by write_file",
        "write_file が 1 回に書き込む最大文字数",
        "Максимум символов, записываемых write_file",
    )

    file_max_download_mb = translations(
        "download_file 单文件大小上限（MB）",
        "download_file 單檔案大小上限（MB）",
        "download_file per-file size limit (MB)",
        "download_file の 1 ファイル最大サイズ（MB）",
        "Лимит размера файла для download_file (МБ)",
    )

    file_extra_dirs = translations(
        "可发送的额外目录白名单（沙箱外的只读发送来源；默认放行整个 data 树——TTS/表情包等生态模块的产物文件可直接经 "
        "send_message 发出）。写入/删除仍严格限会话沙箱",
        "可發送的額外目錄白名單（沙箱外的唯讀發送來源；預設放行整個 data 樹——TTS/表情包等生態模組的產物檔案可直接經 "
        "send_message 發出）。寫入/刪除仍嚴格限會話沙箱",
        "Extra directories allowed for sending (read-only sources outside the sandbox; by default the whole data tree "
        "is allowed so TTS/sticker outputs can be sent via send_message). Writes/deletes stay sandbox-only",
        "送信可能な追加ディレクトリのホワイトリスト（サンドボックス外の読み取り専用來源。既定では data "
        "ツリー全体を許可し、TTS/ステッカーなどの出力を send_message で送信可能）。"
        "書き込み/削除はセッションサンドボックス限定",
        "Доп. каталоги для отправки (источники только на чтение вне песочницы; по умолчанию разрешено всё дерево data "
        "— результаты TTS/стикеров можно отправить через send_message). Запись/удаление только в песочнице сессии",
    )
