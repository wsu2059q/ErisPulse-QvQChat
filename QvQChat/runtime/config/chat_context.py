"""上下文与压缩配置
上下文与压缩领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meta import describe, translations
from .trigger import TriggerConfig, TriggerI18n

__all__ = ["ChatContextConfig", "ChatContextI18n"]


@dataclass
class ChatContextConfig(TriggerConfig):
    """上下文与压缩配置字段（设置页分组 `chat`）"""

    context_limit: int = field(
        default=30, metadata=describe("context_limit", "每会话携带对话上下文条数上限", "chat", 1, "number")
    )

    turn_input_token_limit: int = field(
        default=0,
        metadata=describe(
            "turn_input_token_limit",
            "单回合输入 token 上限（0 不限）：system+历史+本条消息合计估超后拒绝回答并提示；会话可单独覆盖（policy."
            "turn_input_limit），管理员豁免",
            "chat",
            101,
            "number",
        ),
    )

    max_output_tokens: int = field(
        default=0,
        metadata=describe(
            "max_output_tokens",
            "单次回复输出上限（0 跟随人格/模型配置）：对所有请求强制钳制，人格或模型配了更大的值也以这里为准",
            "chat",
            102,
            "number",
        ),
    )

    history_seed: int = field(
        default=20, metadata=describe("history_seed", "冷启动时从会话收件箱回填的历史条数", "chat", 2, "number")
    )

    context_strategy: str = field(
        default="auto",
        metadata=describe(
            "context_strategy",
            "上下文压缩策略：auto 超限旧轮摘要为要点 / truncate 直接丢弃旧轮 / off 只做工具输出瘦身不压缩历史",
            "chat",
            3,
            "select",
            ["auto", "truncate", "off"],
        ),
    )

    keep_ratio: float = field(
        default=0.25,
        metadata=describe(
            "keep_ratio",
            "压缩时保留最近对话的比例（0.1-0.5），其余轮次被摘要或丢弃",
            "chat",
            4,
            "slider",
            minimum=0.1,
            maximum=0.5,
            step=0.05,
        ),
    )

    compact_every_turns: int = field(
        default=10,
        metadata=describe(
            "compact_every_turns",
            "预防性压缩：每 N 轮对话主动压缩一次（0 关闭，仅超阈值时才压缩）",
            "chat",
            5,
            "number",
        ),
    )

    compact_model: str = field(
        default="",
        metadata=describe(
            "compact_model",
            "压缩摘要使用的模型（模型池 id），留空用当前默认模型",
            "chat",
            6,
            "text",
            placeholder="provider:model",
        ),
    )

    max_context_turns: int = field(
        default=0,
        metadata=describe(
            "max_context_turns",
            "每请求最多携带最近 N 轮对话（发送级裁剪，不修改存储历史），0 不限",
            "chat",
            7,
            "number",
        ),
    )

    tool_output_keep: int = field(
        default=300,
        metadata=describe(
            "tool_output_keep", "历史中旧工具输出的保留字符数，超出截断瘦身（0 关闭）", "chat", 8, "number"
        ),
    )

    context_compress_tokens: int = field(
        default=0,
        metadata=describe(
            "context_compress_tokens",
            "上下文压缩阈值（估算 token）。0 = 自动：按当前模型 context_length × context_reserve × 0.5 "
            "推导（未上报则按 32000）；填正数则用固定阈值；填 -1 关闭阈值压缩（仍保留轮次压缩）。想要更早压缩把它调小，"
            "并配合 compact_every_turns",
            "chat",
            9,
            "number",
        ),
    )

    context_budget_mode: str = field(
        default="off",
        metadata=describe(
            "context_budget_mode",
            "上下文预算装填：auto 按选中模型的 context_length 装填 / tokens 按下方默认长度装填 / off 关闭（默认，"
            "功能灰度中）",
            "chat",
            10,
            "select",
            ["auto", "tokens", "off"],
        ),
    )

    default_context_length: int = field(
        default=0,
        metadata=describe(
            "default_context_length",
            "预算模式=tokens 时的默认上下文长度（模型未上报 context_length 时兜底），0 不启用兜底",
            "chat",
            11,
            "number",
        ),
    )

    context_reserve: float = field(
        default=0.85,
        metadata=describe(
            "context_reserve",
            "上下文预算保留比例：可用预算 = context_length × 该比例（预留给输出与安全边际）",
            "chat",
            12,
            "number",
            minimum=0.5,
            maximum=0.95,
        ),
    )

    summary_cap: int = field(
        default=1500,
        metadata=describe("summary_cap", "每会话历史摘要的字符总量上限，超过时触发合并压缩", "chat", 13, "number"),
    )

    compact_transcript_chars: int = field(
        default=400,
        metadata=describe(
            "compact_transcript_chars", "压缩时每条历史消息进入转写的最大字符数（0 不截断）", "chat", 14, "number"
        ),
    )

    compact_input_chars: int = field(
        default=12000,
        metadata=describe("compact_input_chars", "压缩请求送入模型的转写最大字符数（0 不截断）", "chat", 15, "number"),
    )

    prompt_part_order: list[str] = field(
        default_factory=lambda: [
            "persona",
            "persona_extra",
            "capability",
            "roster",
            "chat_rules",
            "identity_note",
            "permission",
            "skill_offer",
            "inbox_note",
            "eco_hint",
            "eco_prompt",
            "media_markers",
            "scene",
            "summary",
            "facts",
            "todo",
            "profile",
            "skill_full",
            "skill_list",
            "extra",
            "kb",
        ],
        metadata=describe(
            "prompt_part_order",
            "系统提示词部件拼接顺序（部件名列表）；未列出的保持原序排在最后；预算装填时仍按优先级取舍",
            "chat",
            103,
            "list",
        ),
    )

    facts_extract: bool = field(
        default=True,
        metadata=describe(
            "facts_extract", "对话中自动抽取长期事实要点（用户偏好/约定等），注入后续会话", "chat", 17, "switch"
        ),
    )

    facts_max: int = field(
        default=100, metadata=describe("facts_max", "每会话保留的事实要点条数上限（超限保最新）", "chat", 18, "number")
    )

    compact_to_memory: bool = field(
        default=True,
        metadata=describe(
            "compact_to_memory",
            "压缩沉淀：上下文压缩时抽出的关键事实同步写入长期记忆（source=auto，随遗忘曲线淡出），跨天仍可被回忆检索",
            "chat",
            16,
            "switch",
        ),
    )

    persist_thinking: bool = field(
        default=True,
        metadata=describe(
            "persist_thinking",
            "历史消息保留思考块（前端显示为可展开的「已思考」，流式期间为「思考中…」）；关闭可省存储",
            "chat",
            73,
            "switch",
        ),
    )

    think_prefill_text: str = field(
        default="",
        metadata=describe(
            "think_prefill_text",
            "思考前置词：内联思考模型（Qwen3/GLM 系）回复前注入 <think> 并接续此文本，"
            '思考流开头即人设口吻（如"我的宝宝在"）；原生 reasoning 模型（DeepSeek 系）经系统提示尽力引导；留空关闭',
            "chat",
            97,
            "text",
        ),
    )


class ChatContextI18n(TriggerI18n):
    """上下文与压缩配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    context_limit = translations(
        "每会话携带对话上下文条数上限",
        "每會話攜帶對話上下文條數上限",
        "Max context messages per session",
        "セッションあたりのコンテキスト上限",
        "Лимит сообщений контекста на сессию",
    )

    turn_input_token_limit = translations(
        "单回合输入 token 上限（0 不限）：system+历史+本条消息合计估超后拒绝回答并提示；会话可单独覆盖（policy."
        "turn_input_limit），管理员豁免",
        "單回合輸入 token 上限（0 不限）：system+歷史+本條訊息合計估超後拒絕回答並提示；會話可單獨覆蓋（policy."
        "turn_input_limit），管理員豁免",
        "Per-turn input token limit (0 = unlimited): refuse and explain when system + history + message exceeds the "
        "estimate; sessions can override (policy.turn_input_limit); admins are exempt",
        "1 ターンの入力トークン上限（0=無制限）：system+履歴+本文の推定超過で回答を拒否し通知。"
        "セッション単位で上書き可（policy.turn_input_limit）、管理者は免除",
        "Лимит входных токенов на ход (0 = без лимита): при превышении system+история+сообщение запрос отклоняется с "
        "пояснением; сессия может переопределить (policy.turn_input_limit), админы не ограничены",
    )

    max_output_tokens = translations(
        "单次回复输出上限（0 跟随人格/模型配置）：对所有请求强制钳制，人格或模型配了更大的值也以这里为准",
        "單次回覆輸出上限（0 跟隨人格/模型設定）：對所有請求強制鉗制，人格或模型配了更大的值也以這裡為準",
        "Max output tokens per reply (0 = follow persona/model config): hard-capped for all requests, overriding "
        "larger persona or model values",
        "1 回の出力トークン上限（0=ペルソナ/モデル設定に従う）：全リクエストに強制適用し、"
        "ペルソナやモデルのより大きい値も上書き",
        "Максимум выходных токенов на ответ (0 = по настройкам персоны/модели): жёсткий предел для всех запросов, даже "
        "если персона или модель задают больше",
    )

    history_seed = translations(
        "冷启动时从会话收件箱回填的历史条数",
        "冷啟動時從會話收件匣回填的歷史條數",
        "History entries seeded from the transcript inbox",
        "コールドスタート時に受信箱から補完する履歴数",
        "История из входящей ленты при холодном старте",
    )

    context_strategy = translations(
        "上下文压缩策略：auto 超限旧轮摘要为要点 / truncate 直接丢弃旧轮 / off 只做工具输出瘦身不压缩历史",
        "上下文壓縮策略：auto 超限旧轮摘要为要点 / truncate 直接丢弃旧轮 / off 只做工具輸出瘦身不壓縮歷史",
        "Context strategy: auto = summarize over-limit old turns into key points / truncate = drop old turns / "
        "off = only slim tool output, no history compaction",
        "コンテキスト圧縮戦略：auto は超過分の古いターンを要点に要約 / truncate は古いターンを直接破棄 / "
        "off はツール出力のスリム化のみで履歴は圧縮しない",
        "Стратегия сжатия контекста: auto — суммировать старые ходы при превышении / truncate — просто отбрасывать "
        "старые ходы / off — только урезание вывода инструментов без сжатия истории",
    )

    keep_ratio = translations(
        "压缩时保留最近对话的比例（0.1-0.5），其余轮次被摘要或丢弃",
        "壓縮时保留最近对话的比例（0.1-0.5），其余轮次被摘要或丢弃",
        "Ratio of recent conversation kept when compressing (0.1-0.5); the rest is summarized or dropped",
        "圧縮時に保持する最近の会話の割合（0.1-0.5）。残りのターンは要約または破棄",
        "Доля недавнего диалога, сохраняемая при сжатии (0.1-0.5); остальные ходы суммируются или отбрасываются",
    )

    compact_every_turns = translations(
        "预防性压缩：每 N 轮对话主动压缩一次（0 关闭，仅超阈值时才压缩）",
        "预防性壓縮：每 N 轮对话主动壓縮一次（0 关闭，仅超閾值时才壓縮）",
        "Preventive compaction: proactively compact every N turns (0 = off, compact only when over threshold)",
        "予防的圧縮：N ターンごとに能動的に圧縮（0 で無効、しきい値超過時のみ圧縮）",
        "Профилактическое сжатие: сжимать превентивно каждые N ходов (0 — выкл., сжатие только при превышении порога)",
    )

    compact_model = translations(
        "压缩摘要使用的模型（模型池 id），留空用当前默认模型",
        "壓縮摘要使用的模型（模型池 id），留空用当前預設模型",
        "Model for the compaction summary (model pool id); empty = current default model",
        "圧縮要約に使うモデル（モデルプール id）。空欄で現在の既定モデル",
        "Модель для сжимающей сводки (id из пула моделей); пусто — текущая модель по умолчанию",
    )

    max_context_turns = translations(
        "每请求最多携带最近 N 轮对话（发送级裁剪，不修改存储历史），0 不限",
        "每请求最多携带最近 N 轮对话（发送级裁剪，不修改存储歷史），0 不限",
        "Max recent turns carried per request (send-level trimming; stored history untouched); 0 = unlimited",
        "1 リクエストで運ぶ直近ターン数の上限（送信時にだけ切り詰め、保存履歴は変更しない）。0 で無制限",
        "Максимум недавних ходов в одном запросе (обрезка только при отправке, сохранённая история не меняется); "
        "0 — без ограничений",
    )

    tool_output_keep = translations(
        "历史中旧工具输出的保留字符数，超出截断瘦身（0 关闭）",
        "歷史中旧工具輸出的保留字符数，超出截断瘦身（0 关闭）",
        "Characters of old tool output kept in history, truncated beyond (0 disables)",
        "履歴に残す旧ツール出力の文字数。超過分は切り詰め（0 で無効）",
        "Сколько символов старого вывода инструментов хранить в истории, лишнее обрезается (0 — выкл.)",
    )

    context_compress_tokens = translations(
        "上下文压缩阈值（估算 token，约为字符数/2，偏保守）：超过时自动把旧对话压缩为摘要后再请求，0 关闭。默认 "
        "128000（估算口径偏保守，实际约对应 200k+ 上下文）；小上下文模型可调低",
        "上下文壓縮閾值（估算 token，約為字元數/2，偏保守）：超過時自動把舊對話壓縮為摘要後再請求，0 關閉。預設 "
        "128000（估算口徑偏保守，實際約對應 200k+ 上下文）；小上下文模型可調低",
        "Context compression threshold (estimated tokens, roughly chars/2, conservative): older messages are "
        "auto-summarized before the request when exceeded; 0 disables. Default 128000 (conservative estimate, roughly "
        "200k+ real context); lower it for small-context models",
        "コンテキスト圧縮しきい値（推定トークン、約文字数/2、保守的）：超過で古い対話を要約してからリクエスト。0 "
        "で無効。既定 128000（保守的な推定で、実質 200k+ 相当）。小さいモデルでは下げてください",
        "Порог сжатия контекста (оценка токенов, ~символов/2, консервативно): при превышении старые сообщения "
        "сжимаются в сводку; 0 — выкл. По умолчанию 128000 (консервативная оценка, ~200k+ реального контекста); для "
        "маленьких контекстов снизьте",
    )

    context_budget_mode = translations(
        "上下文预算装填：auto 按选中模型的 context_length 装填 / tokens 按下方默认长度装填 / off 关闭（默认，"
        "功能灰度中）",
        "上下文預算装填：auto 按选中模型的 context_length 装填 / tokens 按下方預設长度装填 / off 关闭（預設，"
        "功能灰度中）",
        "Context budget loading: auto = pack by the selected model's context_length / tokens = pack by the default "
        "length below / off = disabled (default; feature rolling out)",
        "コンテキスト予算の装填：auto は選択モデルの context_length で装填 / tokens は下の既定長で装填 / "
        "off は無効（既定、機能は段階展開中）",
        "Загрузка по бюджету контекста: auto — по context_length выбранной модели / tokens — по длине по умолчанию "
        "ниже / off — выключено (по умолчанию; функция в постепенном развёртывании)",
    )

    default_context_length = translations(
        "预算模式=tokens 时的默认上下文长度（模型未上报 context_length 时兜底），0 不启用兜底",
        "預算模式=tokens 时的預設上下文长度（模型未上报 context_length 时兜底），0 不启用兜底",
        "Default context length when budget mode=tokens (fallback when the model reports no context_length); "
        "0 disables the fallback",
        "予算モード=tokens 時の既定コンテキスト長（モデルが context_length を報告しない場合のフォールバック）。"
        "0 でフォールバック無効",
        "Длина контекста по умолчанию в режиме budget=tokens (запас на случай, когда модель не сообщает "
        "context_length); 0 отключает запас",
    )

    context_reserve = translations(
        "上下文预算保留比例：可用预算 = context_length × 该比例（预留给输出与安全边际）",
        "上下文預算保留比例：可用預算 = context_length × 该比例（预留给輸出与安全边际）",
        "Context budget reserve ratio: usable budget = context_length × this ratio (reserved for output and safety "
        "margin)",
        "コンテキスト予算の保留比率：利用可能予算 = context_length × この比率（出力と安全マージンに確保）",
        "Резервная доля бюджета контекста: доступный бюджет = context_length × эта доля (резерв под вывод и "
        "запас безопасности)",
    )

    summary_cap = translations(
        "每会话历史摘要的字符总量上限，超过时触发合并压缩",
        "每会话歷史摘要的字符总量上限，超过时觸發合并壓縮",
        "Total character cap on a session's history summaries; exceeding it triggers merge compaction",
        "セッション履歴要約の合計文字数上限。超過で統合圧縮を起動",
        "Предел суммарных символов сводок истории сессии; превышение запускает объединяющее сжатие",
    )

    compact_transcript_chars = translations(
        "压缩时每条历史消息进入转写的最大字符数（0 不截断）",
        "壓縮时每条歷史訊息进入轉寫的最大字符数（0 不截断）",
        "Max characters per history message entering the transcript during compaction (0 = no truncation)",
        "圧縮時に 1 件の履歴メッセージが転写へ入る最大文字数（0 で切り詰めなし）",
        "Максимум символов на сообщение истории, попадающее в транскрипт при сжатии (0 — не обрезать)",
    )

    compact_input_chars = translations(
        "压缩请求送入模型的转写最大字符数（0 不截断）",
        "壓縮请求送入模型的轉寫最大字符数（0 不截断）",
        "Max characters of the transcript sent to the model in a compaction request (0 = no truncation)",
        "圧縮リクエストでモデルへ送る転写の最大文字数（0 で切り詰めなし）",
        "Максимум символов транскрипта, отправляемых модели в запросе сжатия (0 — не обрезать)",
    )

    prompt_part_order = translations(
        "系统提示词部件拼接顺序（部件名列表）；未列出的保持原序排在最后；预算装填时仍按优先级取舍",
        "系統提示詞部件拼接順序（部件名列表）；未列出的保持原序排在最後；預算裝填時仍按優先級取捨",
        "Order of system prompt parts (list of part names); unlisted parts keep their original order at the end; "
        "budget packing still applies its priorities",
        "システムプロンプト部品の連結順（部品名のリスト）。未指定の部品は元の順序で末尾に配置され、"
        "予算装填時は優先度が優先されます",
        "Порядок частей системного промпта (список имён); не указанные части сохраняют исходный порядок в конце; при "
        "бюджетной упаковке приоритеты сохраняются",
    )

    facts_extract = translations(
        "对话中自动抽取长期事实要点（用户偏好/约定等），注入后续会话",
        "对话中自動抽取长期事实要点（用户偏好/约定等），注入后续会话",
        "Automatically extract long-term facts from conversations (user preferences/agreements etc.) and inject them "
        "into later sessions",
        "会話から長期ファクト（ユーザーの好み/取り決めなど）を自動抽出し、以後のセッションへ注入",
        "Автоматически извлекать долгосрочные факты из диалогов (предпочтения/договорённости пользователя и т.п.) и "
        "внедрять в последующие сессии",
    )

    facts_max = translations(
        "每会话保留的事实要点条数上限（超限保最新）",
        "每会话保留的事实要点条数上限（超限保最新）",
        "Max facts kept per session (keep newest beyond)",
        "セッションごとに保持するファクト上限（超過時は最新を残す）",
        "Максимум хранимых фактов на сессию (при превышении сохраняются новейшие)",
    )

    compact_to_memory = translations(
        "压缩沉淀：上下文压缩时抽出的关键事实同步写入长期记忆（source=auto，随遗忘曲线淡出），跨天仍可被回忆检索",
        "壓縮沉澱：上下文壓縮時抽出的關鍵事實同步寫入長期記憶（source=auto，隨遺忘曲線淡出），跨天仍可被回憶檢索",
        "Compaction deposit: key facts extracted during context compaction are also written to long-term memory "
        "(source=auto, fades by the forgetting curve) and remain searchable across days",
        "圧縮の堆積：文脈圧縮で抽出した重要事実を長期記憶にも書き込み（source=auto、忘却曲線に従い減衰）、"
        "日をまたいでも想起検索可能",
        "Осаждение при сжатии: ключевые факты из сжатия контекста записываются в долговременную память (source=auto, "
        "угасают по кривой забывания) и доступны для поиска",
    )

    persist_thinking = translations(
        "历史消息保留思考块（前端显示为可展开的「已思考」，流式期间为「思考中…」）；关闭可省存储",
        "歷史訊息保留思考塊（前端顯示為可展開的「已思考」，串流期間為「思考中…」）；關閉可省儲存",
        'Keep thinking blocks in history (shown as expandable "Thought" in the UI, "Thinking..." while streaming); off '
        "saves storage",
        "履歴に思考ブロックを保持（UI では展開可能な「思考済み」、ストリーム中は「思考中…」）。オフで保存量を節約",
        "Хранить блоки размышлений в истории (в UI — раскрываемое «Размышления», при потоке «Думает…»); выкл. экономит "
        "место",
    )

    think_prefill_text = translations(
        "思考前置词：内联思考模型（Qwen3/GLM 系）回复前注入 <think> 并接续此文本，"
        '思考流开头即人设口吻（如"我的宝宝在"）；原生 reasoning 模型（DeepSeek 系）经系统提示尽力引导；留空关闭',
        "思考前置詞：內聯思考模型（Qwen3/GLM 系）回覆前注入 <think> 並接續此文本，"
        '思考流開頭即人設口吻（如"我的寶寶在"）；原生 reasoning 模型（DeepSeek 系）經系統提示盡力引導；留空關閉',
        "Thinking prefill: for inline-thinking models (Qwen3/GLM), inject <think> followed by this text so the "
        'thinking stream starts in persona voice (e.g. "my baby is here"); native reasoning models (DeepSeek) are '
        "guided via system prompt as best effort; empty = off",
        "思考プリフィル：インライン思考モデル（Qwen3/GLM 系）の返信前に <think> とこのテキストを注入し、"
        "思考の冒頭からペルソナ口調にする（例「私の赤ちゃんがいる」）。ネイティブ reasoning モデル（DeepSeek 系）"
        "はシステムプロンプトで誘導。空欄でオフ",
        "Префилл размышлений: для встроенно думающих моделей (Qwen3/GLM) перед ответом вставляется <think> и этот "
        "текст, чтобы поток размышлений начинался голосом персоны (напр. «мой малыш здесь»); нативные reasoning-модели "
        "(DeepSeek) направляются системным промптом; пусто — выкл.",
    )
