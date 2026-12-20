"""开场与输出风格配置
开场与输出风格领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .chat_flow import ChatFlowConfig, ChatFlowI18n
from .meta import describe, translations

__all__ = ["ChatPersonaConfig", "ChatPersonaI18n"]


@dataclass
class ChatPersonaConfig(ChatFlowConfig):
    """开场与输出风格配置字段（设置页分组 `chat`）"""

    group_style_learn: bool = field(
        default=True,
        metadata=describe(
            "group_style_learn",
            "群语气学习：从最近群聊提取本群的说话风格（称呼/口头禅/玩梗习惯，1-2 句）注入系统提示，让 bot "
            "在不同群里说不同的话",
            "chat",
            56,
            "switch",
        ),
    )

    group_style_first_turns: int = field(
        default=30,
        metadata=describe(
            "group_style_first_turns",
            "群语气首学轮数：群聊累计 N 轮后第一次提取风格画像（尽快让 bot 入乡随俗；0 关闭学习）",
            "chat",
            57,
            "number",
        ),
    )

    group_style_refresh_turns: int = field(
        default=120,
        metadata=describe(
            "group_style_refresh_turns",
            "群语气刷新间隔（轮）：首学之后每隔 N 轮后台刷新一次——群风格基本固定，不用频繁同步（0 = 只学一次不再刷新）",
            "chat",
            58,
            "number",
        ),
    )

    extra_prompts: list[str] = field(
        default_factory=list,
        metadata=describe("extra_prompts", "自定义注入提示词（每行一条，追加到系统提示词末尾）", "chat", 69, "lines"),
    )

    rhythm_humanize: bool = field(
        default=True,
        metadata=describe(
            "rhythm_humanize",
            "人化打字节奏：偶尔中途停顿（在想）、短句偶尔连发、轻量回复整体提速",
            "chat",
            42,
            "switch",
        ),
    )

    opening_enabled: bool = field(
        default=True,
        metadata=describe(
            "opening_enabled",
            "新会话首次接触时自动发送人格开场白（随机一条；Dashboard 平台不触发）",
            "chat",
            52,
            "switch",
        ),
    )

    opening_on_seed: bool = field(
        default=False,
        metadata=describe(
            "opening_on_seed",
            "冷启动历史回填发生时也发送开场白（默认关闭：回填说明已有过对话，不再打招呼）",
            "chat",
            53,
            "switch",
        ),
    )

    opening_on_reset: bool = field(
        default=False,
        metadata=describe(
            "opening_on_reset",
            "/qvq session reset 重置会话时同时清除开场白已发标记，下次对话重新发送开场白",
            "chat",
            54,
            "switch",
        ),
    )

    opening_max_len: int = field(
        default=200, metadata=describe("opening_max_len", "开场白单条最大字符数（超出截断）", "chat", 55, "number")
    )

    persona_roster_enabled: bool = field(
        default=True,
        metadata=describe(
            "persona_roster_enabled",
            "人格名册感知：把已定义人格（名字/别名）注入系统提示词，Bot "
            "能认出被提到的其他人格并自然地以熟人口吻谈起（不冒充不扮演）",
            "chat",
            75,
            "switch",
        ),
    )

    notify_on_passive_failure: bool = field(
        default=False,
        metadata=describe(
            "notify_on_passive_failure",
            "被动触发的任务（如插件插话）失败时也在群里回复错误详情；默认关闭只记日志，避免错误刷屏",
            "chat",
            76,
            "switch",
        ),
    )

    chat_output_rules: bool = field(
        default=True,
        metadata=describe(
            "chat_output_rules",
            "闲聊输出规则：禁复述对方上条、禁结尾硬造反问、没把握可只回「？」、群聊短段输出（任务/工具场景不受限）",
            "chat",
            70,
            "switch",
        ),
    )

    scene_platform_prefix: bool = field(
        default=True,
        metadata=describe("scene_platform_prefix", "会话场景说明附带平台名（如 平台：onebot11）", "chat", 72, "switch"),
    )

    scene_roster_enabled: bool = field(
        default=True,
        metadata=describe(
            "scene_roster_enabled", "群聊场景注入成员名册（最近发言者，供模型认出群友）", "chat", 98, "switch"
        ),
    )

    scene_roster_max: int = field(
        default=20, metadata=describe("scene_roster_max", "成员名册最多注入人数（0 关闭）", "chat", 99, "number")
    )

    scene_reunion_hours: float = field(
        default=12.0,
        metadata=describe(
            "scene_reunion_hours",
            "重逢感知：距上次对话超过该小时数时在场景注记告知模型（0 关闭）",
            "chat",
            100,
            "number",
        ),
    )

    effort_smalltalk: str = field(
        default="",
        metadata=describe(
            "effort_smalltalk",
            "简单场景自动降思考：难度路由（routing_enabled）判为 cheap 的消息注入此思考档位——off "
            "尝试关闭思考（Qwen/GLM 系 extra_body），low/medium/high 为 reasoning_effort 档位（OpenAI o 系等），"
            "留空不干预。需同时开启难度路由",
            "chat",
            74,
            "select",
            ["", "off", "low", "medium", "high"],
        ),
    )


class ChatPersonaI18n(ChatFlowI18n):
    """开场与输出风格配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    group_style_learn = translations(
        "群语气学习：从最近群聊提取本群的说话风格（称呼/口头禅/玩梗习惯，1-2 句）注入系统提示，让 bot "
        "在不同群里说不同的话",
        "群語氣學習：從最近群聊提取本群的說話風格（稱呼/口頭禪/玩梗習慣，1-2 句）注入系統提示，讓 bot "
        "在不同群裡說不同的話",
        "Group tone learning: extract the group's speaking style (nicknames, catchphrases, meme habits, 1-2 sentences) "
        "from recent chat into the system prompt so the bot fits each group",
        "グループ口調学習：最近の会話からそのグループの話し方（呼称・口癖・ネタ、1-2 文）"
        "を抽出しシステムプロンプトへ注入。グループごとに話し方を変える",
        "Изучение тона группы: извлекает стиль общения (обращения, словечки, мемы, 1-2 предложения) из недавнего чата "
        "в системный промпт, чтобы бот говорил по-разному в разных группах",
    )

    group_style_first_turns = translations(
        "群语气首学轮数：群聊累计 N 轮后第一次提取风格画像（尽快让 bot 入乡随俗；0 关闭学习）",
        "群語氣首學輪數：群聊累計 N 輪後第一次提取風格畫像（盡快讓 bot 入鄉隨俗；0 關閉學習）",
        "Group tone first-learn turns: extract the style profile after N accumulated group turns (0 disables learning)",
        "グループ口調の初回学習ターン数：累計 N ターン後に初めてスタイルを抽出（0 で学習オフ）",
        "Порог первого изучения тона группы: извлечь профиль стиля после N ходов (0 — отключить обучение)",
    )

    group_style_refresh_turns = translations(
        "群语气刷新间隔（轮）：首学之后每隔 N 轮后台刷新一次——群风格基本固定，不用频繁同步（0 = 只学一次不再刷新）",
        "群語氣刷新間隔（輪）：首學之後每隔 N 輪後台刷新一次——群風格基本固定，不用頻繁同步（0 = 只學一次不再刷新）",
        "Group tone refresh interval in turns: refresh in the background every N turns after first learning (0 = learn "
        "once only)",
        "グループ口調の再学習間隔（ターン）：初回学習後 N ターンごとにバックグラウンド更新（0=一度だけ学習）",
        "Интервал обновления тона группы в ходах: фоновое обновление каждые N ходов (0 — только один раз)",
    )

    extra_prompts = translations(
        "自定义注入提示词（每行一条，追加到系统提示词末尾）",
        "自訂注入提示詞（每行一條，附加到系統提示詞末尾）",
        "Custom injected prompts (one per line, appended to the system prompt)",
        "カスタム注入プロンプト（1行ずつ、システムプロンプト末尾に追加）",
        "Свои промпты (по одному в строке, добавляются в конец system prompt)",
    )

    rhythm_humanize = translations(
        "人化打字节奏：偶尔中途停顿（在想）、短句偶尔连发、轻量回复整体提速",
        "人化打字節奏：偶爾中途停頓（在想）、短句偶爾連發、輕量回覆整體提速",
        "Human-like typing rhythm: occasional mid-reply pauses, quick bursts of short lines, faster lightweight "
        "replies",
        "人間らしい入力リズム：時々途中で間を置く、短文を連投することがある、軽い返信は全体に速く",
        "Человечный ритм набора: иногда пауза посреди ответа, короткие фразы подряд, лёгкие ответы быстрее",
    )

    opening_enabled = translations(
        "新会话首次接触时自动发送人格开场白（随机一条；Dashboard 平台不触发）",
        "新会话首次接触时自動发送人格开场白（随机一条；Dashboard 平台不觸發）",
        "Send a persona opening line on first contact of a new session (random one; never on Dashboard)",
        "新セッション初回接触時にペルソナのオープニング挨拶を自動送信（ランダムに 1 つ。"
        "Dashboard プラットフォームでは発動しない）",
        "При первом контакте новой сессии автоматически отправлять персональное приветствие (случайное одно; "
        "на Dashboard не срабатывает)",
    )

    opening_on_seed = translations(
        "冷启动历史回填发生时也发送开场白（默认关闭：回填说明已有过对话，不再打招呼）",
        "冷啟動歷史回填发生时也发送开场白（預設关闭：回填说明已有过对话，不再打招呼）",
        "Also send the opening when cold-start history backfill happens (off by default)",
        "コールドスタートの履歴バックフィル時にもオープニングを送る（既定オフ：バックフィルは既に会話があった証拠で、"
        "改めて挨拶しない）",
        "Отправлять приветствие и при холодном заполнении истории (по умолчанию выкл.: заполнение значит диалог уже "
        "был, здороваться не нужно)",
    )

    opening_on_reset = translations(
        "/qvq session reset 重置会话时同时清除开场白已发标记，下次对话重新发送开场白",
        "/qvq session reset 重置会话时同时清除开场白已发標記，下次对话重新发送开场白",
        "/qvq session reset also clears the opening-sent flag so the opening is sent again next turn",
        "/qvq session reset でセッションをリセットした際、オープニング済みフラグも消し、次の会話で再送信する",
        "/qvq session reset также сбрасывает отметку «приветствие отправлено», и при следующем диалоге приветствие "
        "отправится снова",
    )

    opening_max_len = translations(
        "开场白单条最大字符数（超出截断）",
        "开场白单条最大字符数（超出截断）",
        "Max characters per opening line (truncated beyond)",
        "オープニング 1 件の最大文字数（超過は切り詰め）",
        "Максимум символов на одно приветствие (лишнее обрезается)",
    )

    persona_roster_enabled = translations(
        "人格名册感知：把已定义人格（名字/别名）注入系统提示词，Bot "
        "能认出被提到的其他人格并自然地以熟人口吻谈起（不冒充不扮演）",
        "人格名冊感知：把已定義人格（名字/別名）注入系統提示詞，Bot "
        "能認出被提到的其他人格並自然地以熟人口吻談起（不冒充不扮演）",
        "Persona roster awareness: inject defined personas (names/aliases) into the prompt so the bot recognizes other "
        "personas mentioned and talks about them naturally (without impersonating)",
        "ペルソナ名簿認識：定義済みペルソナ（名前/別名）をプロンプトへ注入し、"
        "言及された他ペルソナを認識して自然に語れる（なりすまし・演技はしない）",
        "Знание списка персон: имена/алиасы персон добавляются в промпт, чтобы бот узнавал упомянутых персон и говорил "
        "о них естественно (не выдавая себя)",
    )

    notify_on_passive_failure = translations(
        "被动触发的任务（如插件插话）失败时也在群里回复错误详情；默认关闭只记日志，避免错误刷屏",
        "被动觸發的任务（如外掛插話）失敗时也在群里回覆错误详情；預設关闭只记日志，避免错误刷屏",
        "Also reply error details when passively triggered tasks fail; off by default (log only)",
        "受動トリガーのタスク（プラグインの差し込みなど）失敗時にもグループへエラー詳細を返信。"
        "既定オフでログのみ（エラーの連投防止）",
        "При неудаче пассивно запущенных задач (напр. вставок плагинов) также отвечать в группе с деталями ошибки; "
        "по умолчанию выкл. — только журнал, чтобы не заспамить ошибками",
    )

    chat_output_rules = translations(
        "闲聊输出规则：禁复述对方上条、禁结尾硬造反问、没把握可只回「？」、群聊短段输出（任务/工具场景不受限）",
        "闲聊輸出规则：禁复述对方上条、禁结尾硬造反问、没把握可只回「？」、群聊短段輸出（任务/工具场景不受限）",
        "Casual-chat output rules: no restating their last message, no forced rhetorical questions at the end, a bare "
        "「？」 is allowed when unsure, short segments in groups (task/tool scenarios unaffected)",
        "雑談の出力ルール：相手の直前発言の復唱禁止、文末の無理な反問禁止、自信がなければ「？」のみも可、"
        "グループでは短めのセグメント出力（タスク/ツール場面は不問）",
        "Правила вывода в болталке: не пересказывать последнюю реплику собеседника, не ставить в конце натужные "
        "встречные вопросы, можно ответить одним «?», в группах — короткие сегменты (сценарии задач/инструментов не "
        "ограничены)",
    )

    scene_platform_prefix = translations(
        "会话场景说明附带平台名（如 平台：onebot11）",
        "会话场景说明附带平台名（如 平台：onebot11）",
        "Prefix the scene description with the platform name",
        "セッション場面説明にプラットフォーム名を添える（例 プラットフォーム：onebot11）",
        "Добавлять имя платформы к описанию сцены сессии (напр. платформа onebot11)",
    )

    scene_roster_enabled = translations(
        "群聊场景注入成员名册（最近发言者，供模型认出群友）",
        "群聊場景注入成員名冊（最近發言者，供模型認出群友）",
        "Inject a member roster of recent speakers into group scenes so the model recognizes groupmates",
        "グループ会話に最近の発言者名簿を注入し、モデルがグループメンバーを認識できるようにする",
        "Добавлять в сцену группы список недавних участников, чтобы модель узнавала их",
    )

    scene_roster_max = translations(
        "成员名册最多注入人数（0 关闭）",
        "成員名冊最多注入人數（0 關閉）",
        "Max members injected in the roster (0 = off)",
        "名簿に注入する最大人数（0=オフ）",
        "Максимум участников в списке (0 — выкл.)",
    )

    scene_reunion_hours = translations(
        "重逢感知：距上次对话超过该小时数时在场景注记告知模型（0 关闭）",
        "重逢感知：距上次對話超過該小時數時在場景注記告知模型（0 關閉）",
        "Reunion awareness: tell the model in the scene note when more than this many hours passed since the last chat "
        "(0 = off)",
        "再会認識：前回の会話からこの時間数を超えたらシーン注記でモデルに通知（0=オフ）",
        "Осознание возвращения: если с прошлого диалога прошло больше указанных часов, сообщить модели в заметке сцены "
        "(0 — выкл.)",
    )

    effort_smalltalk = translations(
        "简单场景自动降思考：难度路由（routing_enabled）判为 cheap 的消息注入此思考档位——off 尝试关闭思考（Qwen/GLM 系 "
        "extra_body），low/medium/high 为 reasoning_effort 档位（OpenAI o 系等），留空不干预。需同时开启难度路由",
        "簡單場景自動降思考：難度路由（routing_enabled）判為 cheap 的訊息注入此思考檔位——off 嘗試關閉思考（Qwen/GLM 系 "
        "extra_body），low/medium/high 為 reasoning_effort 檔位（OpenAI o 系等），留空不干預。需同時開啟難度路由",
        "Auto-lower thinking for simple scenes: for messages routed as cheap (routing_enabled), inject this effort "
        "level — off disables thinking (Qwen/GLM extra_body), low/medium/high map to reasoning_effort (OpenAI o etc.), "
        "empty = no override. Requires difficulty routing",
        "簡単な場面での思考を自動軽減：難易度ルーティング（routing_enabled）で cheap "
        "と判定されたメッセージにこの思考レベルを適用——off は思考無効化（Qwen/GLM extra_body）、low/medium/high は "
        "reasoning_effort（OpenAI o 系など）、空欄は介入しない。難易度ルーティングの有効化が必要",
        "Автоснижение размышлений для простых сцен: сообщениям, отнесённым к cheap (routing_enabled), задаётся этот "
        "уровень — off отключает размышления (Qwen/GLM extra_body), low/medium/high соответствуют reasoning_effort "
        "(OpenAI o и др.), пусто — без переопределения. Требует маршрутизации по сложности",
    )
