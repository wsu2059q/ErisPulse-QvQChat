"""模型配置
模型领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ErisPulse.Core.Bases import BaseConfig, BaseI18n

from .meta import describe, translations

__all__ = ["ModelConfig", "ModelI18n"]


@dataclass
class ModelConfig(BaseConfig):
    """模型配置字段"""

    default_model: str = field(
        default="",
        metadata=describe(
            "default_model", "默认模型（模型池 id），留空使用池中第一个", "model", 1, placeholder="provider:model"
        ),
    )

    temperature: float = field(
        default=0.7,
        metadata=describe("temperature", "默认采样温度", "model", 2, "slider", minimum=0, maximum=2, step=0.1),
    )

    max_tokens: int = field(
        default=0,
        metadata=describe(
            "max_tokens",
            "单次回复的最大生成 token 数，0 = 不限制（跟随模型上限）。长任务建议保持 0，截断会导致规划文本泄漏。",
            "model",
            3,
            "number",
        ),
    )

    model_failover: bool = field(
        default=True, metadata=describe("model_failover", "模型调用失败时按池顺序切换备用模型", "model", 4, "switch")
    )

    token_estimator: str = field(
        default="",
        metadata=describe(
            "token_estimator",
            "token 估算器：留空用启发式（中文≈1字1token、其余≈4字符1token）；tiktoken 按精确编码计数（需自行安装 "
            "tiktoken 依赖，未安装自动回退启发式）",
            "model",
            5,
            "select",
            ["", "tiktoken"],
        ),
    )

    task_models: dict = field(
        default_factory=dict,
        metadata=describe(
            "task_models",
            "任务分派：给指定类别的任务固定用某个模型。值为池内模型 id（provider:model）。可选类别：chat 主对话 / "
            "chat_group 群聊对话（优先于 chat）/ chat_private 私聊对话（优先于 chat）/ compact 上下文压缩 / title "
            "会话标题 / vision 视觉描述 / toolselect 工具筛选 / announce 定时播报。示例："
            '{"vision": "provider:glm-4v", "compact": "provider:cheap-model"}。留空 {} 则按能力过滤与成本自动选择',
            "model",
            6,
            "json",
        ),
    )

    routing_enabled: bool = field(
        default=False,
        metadata=describe(
            "routing_enabled",
            "难度感知模型路由（实验性，默认关闭）："
            "按本轮首条用户消息的难度自动选择便宜/均衡/高质量模型（寒暄短句走便宜、含代码或长分析走高质量）；"
            "仅对未显式指定模型/偏好/能力过滤的对话生效",
            "model",
            7,
            "switch",
        ),
    )

    routing_ttl: int = field(
        default=300,
        metadata=describe(
            "routing_ttl",
            "难度分级结果的会话内缓存秒数：同会话短时间连续消息复用上次分级（0 表示不缓存，每条独立分级）",
            "model",
            8,
            "number",
        ),
    )

    reasoning_effort: str = field(
        default="",
        metadata=describe(
            "reasoning_effort",
            "全局思考强度：留空不干预（跟随模型默认与 effort_smalltalk 自动降思考）/ off 尝试关闭思考（Qwen/GLM 系 "
            "extra_body，非思考模型自动忽略）/ low · medium · high 推理档位（OpenAI o 系等）；对所有模型请求统一生效",
            "model",
            9,
            "select",
            ["", "off", "low", "medium", "high"],
        ),
    )

    aux_model: str = field(
        default="",
        metadata=describe(
            "aux_model",
            "辅助调用统一模型（池内 id：provider:model）："
            "中止判定/排队播报/上下文压缩/标题/工具筛选等后台调用统一用它，留空按成本自动选最便宜。"
            "防止辅助调用被自动路由到不想用的便宜模型池（用量统计会区分记录）",
            "model",
            10,
            "text",
            placeholder="provider:model",
        ),
    )

    handover_model: str = field(
        default="",
        metadata=describe(
            "handover_model",
            "会话让渡默认模型（池内 id：provider:model）：主智能体把对话窗口让渡给新智能体（扮演/临时人格等）后，"
            "由它使用该模型继续对话；留空跟随主会话/池默认。工具与 handover_start 服务可按次覆盖",
            "model",
            11,
            "text",
            placeholder="provider:model",
        ),
    )

    provider_load_steering: bool = field(
        default=True,
        metadata=describe(
            "provider_load_steering",
            "负载分流：首选提供商在飞请求数达到阈值时，新请求直接导向池内更闲的提供商（并发时转移，不用等报错）",
            "model",
            20,
            "switch",
        ),
    )

    provider_steer_active: int = field(
        default=2, metadata=describe("provider_steer_active", "触发分流的单提供商在飞请求数阈值", "model", 21, "number")
    )

    provider_steer_keep: list = field(
        default_factory=list,
        metadata=describe(
            "provider_steer_keep",
            "质量绑定名单（约束分流转出与熔断回退）：名单内提供商满载也继续用、不把请求转移到别家；"
            "其模型熔断时也只允许同提供商的其它模型顶上——宁可报错触发告警，也不静默换弱模型回答。填 provider id，"
            "支持通配",
            "model",
            22,
            "list",
        ),
    )


class ModelI18n(BaseI18n):
    """模型配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    default_model = translations(
        "默认模型（模型池 id），留空使用池中第一个",
        "預設模型（模型池 id），留空使用池中第一個",
        "Default model id from the pool, empty for the first one",
        "デフォルトモデル（プールの id）。空欄で最初のモデルを使用",
        "Модель по умолчанию (id из пула), пусто — первая в пуле",
    )

    temperature = translations(
        "默认采样温度",
        "預設取樣溫度",
        "Default sampling temperature",
        "デフォルトのサンプリング温度",
        "Температура сэмплирования по умолчанию",
    )

    max_tokens = translations(
        "单次回复的最大生成 token 数，0 = 不限制（跟随模型上限）。长任务建议保持 0，截断会导致规划文本泄漏。",
        "單次回覆的最大生成 token 數，0 = 不限制（跟隨模型上限）。長任務建議保持 0，截斷會導致規劃文本洩漏。",
        "Max generation tokens per reply; 0 = unlimited (model default). Keep 0 for long tasks — truncation leaks "
        "planning text.",
        "1 回答の最大生成トークン数。0 = 無制限（モデル上限）。長いタスクでは 0 推奨。"
        "途切れると計画テキストが漏れます。",
        "Максимум токенов на ответ; 0 = без лимита (по модели). Для длинных задач держите 0 — обрыв приводит к утечке "
        "текста планирования.",
    )

    model_failover = translations(
        "模型调用失败时按池顺序切换备用模型",
        "模型呼叫失敗時按池順序切換備用模型",
        "Fail over to next pool model on failure",
        "呼び出し失敗時にプール内の次のモデルへ切替",
        "При сбое переключаться на следующую модель пула",
    )

    token_estimator = translations(
        "token 估算器：留空用启发式（中文≈1字1token、其余≈4字符1token）；tiktoken 按精确编码计数（需自行安装 tiktoken "
        "依赖，未安装自动回退启发式）",
        "token 估算器：留空用启发式（中文≈1字1token、其余≈4字符1token）；tiktoken 按精确编码计数（需自行安装 tiktoken "
        "依赖，未安装自動回退启发式）",
        "Token estimator: empty = heuristic (Chinese ≈1 char/token, others ≈4 chars/token); tiktoken counts by exact "
        "encoding (install the tiktoken dependency yourself; falls back to heuristic when missing)",
        "トークン推定器：空欄はヒューリスティック（中国語≈1字1トークン、その他≈4文字1トークン）。"
        "tiktoken は正確なエンコードで計数（tiktoken 依存は自分でインストール、未導入ならヒューリスティックへ"
        "自動フォールバック）",
        "Оценщик токенов: пусто — эвристика (китайский ≈1 знак/токен, прочее ≈4 знака/токен); tiktoken считает по "
        "точной кодировке (зависимость tiktoken ставится вручную; без неё автооткат к эвристике)",
    )

    task_models = translations(
        "按任务类别指定模型（JSON，如 {\\",
        "按任务类别指定模型（JSON，如 {\\",
        "Task dispatch: pin a model to a task category. Value is a pool model id (provider:model). Categories: "
        "chat main chat / chat_group group chat (overrides chat) / chat_private private chat (overrides chat) / "
        "compact context compaction / title session title / vision image description / toolselect tool selection / "
        "announce scheduled announcements. Example: "
        '{"vision": "provider:glm-4v", "compact": "provider:cheap-model"}. '
        "Empty {} = auto by capability filter and cost",
        "タスク割り当て：指定カテゴリのタスクにモデルを固定。値はプール内モデル id（provider:model）。"
        "カテゴリ：chat メイン会話 / chat_group グループ会話（chat より優先）/ chat_private 個人会話（chat より優先）/ "
        "compact 文脈圧縮 / title セッションタイトル / vision 視覚説明 / toolselect ツール選択 / announce 定時放送。"
        '例：{"vision": "provider:glm-4v", "compact": "provider:cheap-model"}。'
        "空欄 {} は能力フィルタとコストで自動選択",
        "Диспетчер задач: закрепить модель за категорией задачи. Значение — id модели из пула (provider:model). "
        "Категории: chat основной диалог / chat_group групповой (приоритетнее chat) / chat_private личный "
        "(приоритетнее chat) / compact сжатие контекста / title заголовок сессии / vision описание изображений / "
        "toolselect выбор инструментов / announce регламентные оповещения. Пример: "
        '{"vision": "provider:glm-4v", "compact": "provider:cheap-model"}. '
        "Пусто {} — автоматически по фильтру возможностей и стоимости",
    )

    routing_enabled = translations(
        "难度感知模型路由（实验性，默认关闭）：按本轮首条用户消息的难度自动选择便宜/均衡/高质量模型（寒暄短句走便宜、"
        "含代码或长分析走高质量）；仅对未显式指定模型/偏好/能力过滤的对话生效",
        "难度感知模型路由（实验性，預設关闭）：按本轮首条用户訊息的难度自動选择便宜/均衡/高质量模型（寒暄短句走便宜、"
        "含代码或长分析走高质量）；仅对未显式指定模型/偏好/能力過濾的对话生效",
        "Difficulty-aware model routing (experimental, off by default): picks cheap/balanced/strong models by the "
        "first user message; applies only to chats without explicit model/preference/capability filter",
        "難易度感知モデルルーティング（実験的、既定オフ）：このターンの最初のユーザーメッセージの難易度で"
        "安価/バランス/高品質モデルを自動選択（雑談は安価、コードや長文分析は高品質）。"
        "モデル/プリファレンス/能力フィルタを明示しない会話にのみ適用",
        "Маршрутизация моделей по сложности (экспериментально, по умолчанию выкл.): по сложности первого сообщения "
        "пользователя выбирает дешёвую/сбалансированную/сильную модель; применяется только к диалогам без явной "
        "модели/предпочтения/фильтра возможностей",
    )

    routing_ttl = translations(
        "难度分级结果的会话内缓存秒数：同会话短时间连续消息复用上次分级（0 表示不缓存，每条独立分级）",
        "难度分级结果的会话内快取秒数：同会话短时间连续訊息复用上次分级（0 表示不快取，每条独立分级）",
        "Seconds a difficulty grade is cached per session (0 = grade every message)",
        "難易度判定結果のセッション内キャッシュ秒数：同じセッションの短時間連続メッセージは前回の判定を再利用"
        "（0 でキャッシュせず毎回判定）",
        "Секунды кэша оценки сложности внутри сессии: подряд идущие сообщения сессии переиспользуют последнюю оценку "
        "(0 — не кэшировать, оценивать каждое сообщение)",
    )

    reasoning_effort = translations(
        "全局思考强度：留空不干预（跟随模型默认与 effort_smalltalk 自动降思考）/ off 尝试关闭思考（Qwen/GLM 系 "
        "extra_body，非思考模型自动忽略）/ low · medium · high 推理档位（OpenAI o 系等）；对所有模型请求统一生效",
        "全域思考強度：留空不干預（跟隨模型預設與 effort_smalltalk 自動降思考）/ off 嘗試關閉思考（Qwen/GLM 系 "
        "extra_body，非思考模型自動忽略）/ low · medium · high 推理檔位（OpenAI o 系等）；對所有模型請求統一生效",
        "Global reasoning effort: empty = no override (model default and effort_smalltalk auto-reduction) / off tries "
        "to disable thinking (Qwen/GLM extra_body; ignored by non-thinking models) / low · medium · high (OpenAI o "
        "series etc.); applies to all model requests",
        "グローバル推論強度：空欄=介入しない（モデル既定と effort_smalltalk の自動軽減に従う）/ off "
        "思考を無効化試行（Qwen/GLM 系の extra_body、非思考モデルは無視）/ low・medium・high 推論レベル（OpenAI o "
        "系など）。すべてのモデル要求に適用",
        "Глобальный уровень рассуждений: пусто — без вмешательства (по умолчанию модели и effort_smalltalk) / off "
        "попытаться отключить размышления (extra_body Qwen/GLM; не-reasoning модели игнорируют) / low · medium · high "
        "(OpenAI o и др.); применяется ко всем запросам",
    )

    aux_model = translations(
        "辅助调用统一模型（池内 id：provider:model）：中止判定/排队播报/上下文压缩/标题/工具筛选等后台调用统一用它，"
        "留空按成本自动选最便宜。防止辅助调用被自动路由到不想用的便宜模型池（用量统计会区分记录）",
        "輔助呼叫統一模型（池內 id：provider:model）：中止判定/排隊播報/上下文壓縮/標題/工具篩選等後台呼叫統一用它，"
        "留空按成本自動選最便宜。防止輔助呼叫被自動路由到不想用的便宜模型池（用量統計會區分記錄）",
        "Shared model for auxiliary calls (pool id: provider:model): abort checks, queued announcements, context "
        "compaction, titles, tool selection, etc. Empty picks the cheapest automatically; prevents routing to unwanted "
        "cheap models (usage is tracked separately)",
        "補助呼び出し用の統一モデル（プール id：provider:model）："
        "中止判定・キュー通知・文脈圧縮・タイトル・ツール選択などのバックグラウンド呼び出しに使用。"
        "空欄ならコスト最小を自動選択（使用量は別集計）",
        "Единая модель для вспомогательных вызовов (id пула: provider:model): проверка прерывания, уведомления, сжатие "
        "контекста, заголовки, выбор инструментов и т.п. Пусто — автоматически самая дешёвая (учёт расхода отдельный)",
    )

    handover_model = translations(
        "会话让渡默认模型（池内 id：provider:model）：主智能体把对话窗口让渡给新智能体（扮演/临时人格等）后，"
        "由它使用该模型继续对话；留空跟随主会话/池默认。工具与 handover_start 服务可按次覆盖",
        "會話讓渡預設模型（池內 id：provider:model）：主智慧代理把對話視窗讓渡給新代理（扮演/臨時人格等）後，"
        "由它使用該模型繼續對話；留空跟隨主會話/池預設。工具與 handover_start 服務可按次覆蓋",
        "Default model for session handover (pool id: provider:model): used by the stand-in agent after the main agent "
        "hands over the chat window; empty follows the main session / pool default. Tools and handover_start can "
        "override per call",
        "セッション譲渡の既定モデル（プール id：provider:model）："
        "メインエージェントが会話を新エージェント（ロールプレイ等）に譲渡した後、そのモデルで続行。"
        "空欄ならメインセッション/プール既定に従う。ツールと handover_start で個別上書き可",
        "Модель по умолчанию для передачи сессии (id пула: provider:model): используется новым агентом после передачи "
        "окна диалога; пусто — как в основной сессии / пуле. Инструменты и handover_start могут переопределять",
    )

    provider_load_steering = translations(
        "负载分流：首选提供商在飞请求数达到阈值时，新请求直接导向池内更闲的提供商（并发时转移，不用等报错）",
        "負載分流：首選提供商在飛請求數達到閾值時，新請求直接導向池內更閒的提供商（併發時轉移，不用等報錯）",
        "Load steering: when the preferred provider's in-flight requests reach the threshold, send new requests to an "
        "idler provider in the pool immediately (no waiting for errors)",
        "負荷分散：優先プロバイダーの実行中要求数が閾値に達したら、"
        "新しい要求はプール内のより空いているプロバイダーへ直接振り分け（エラーを待たない）",
        "Распределение нагрузки: когда у приоритетного провайдера число активных запросов достигает порога, новые "
        "запросы сразу идут к более свободному провайдеру из пула (без ожидания ошибок)",
    )

    provider_steer_active = translations(
        "触发分流的单提供商在飞请求数阈值",
        "觸發分流的單提供商在飛請求數閾值",
        "In-flight requests per provider threshold that triggers load steering",
        "振り分けを開始するプロバイダーごとの実行中要求数の閾値",
        "Порог активных запросов одного провайдера для включения распределения",
    )

    provider_steer_keep = translations(
        "质量绑定名单（约束分流转出与熔断回退）：名单内提供商满载也继续用、不把请求转移到别家；"
        "其模型熔断时也只允许同提供商的其它模型顶上——宁可报错触发告警，也不静默换弱模型回答。填 provider id，支持通配",
        "品質綁定名單（約束分流转出與熔斷回退）：名單內提供商滿載也繼續用、不把請求轉移到別家；"
        "其模型熔斷時也只允許同提供商的其它模型頂上——寧可報錯觸發告警，也不靜默換弱模型回答。填 provider id，支援通配",
        "Quality-bound providers (restricts steering and breaker fallback): listed providers are kept even when loaded "
        "and never steered away; on breaker trips only other models of the same provider may take over — error and "
        "alert rather than silently answering with a weaker model. Provider ids, wildcards allowed",
        "品質固定リスト（振り分けとサーキットフォールバックを制限）：リスト内のプロバイダーは満載でも使い続け、"
        "他社へ移さない。ブレーカー時も同一プロバイダーの他モデルのみ許可——弱いモデルへ黙って切らずエラー警告を優先。"
        "provider id、ワイルドカード可",
        "Привязанные к качеству провайдеры (ограничивает перенос и откат при срабатывании breaker): из списка "
        "используются даже при нагрузке и не передаются другим; при breaker допускаются только другие модели того же "
        "провайдера — лучше ошибка и алерт, чем тихая замена на слабую модель. id провайдеров, маски разрешены",
    )
