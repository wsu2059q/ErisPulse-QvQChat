"""会话访问与配额配置
会话访问与配额领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .chat_context import ChatContextConfig, ChatContextI18n
from .meta import describe, translations
from ...shared.constants import CONTEXT_HISTORY_TOKENS, BUDGET_BEHAVIORS, BUDGET_HISTORY_TOKENS, BUDGET_HISTORY_TURNS, BUDGET_OUTPUT_TOKENS

__all__ = ["ChatAccessConfig", "ChatAccessI18n"]


@dataclass
class ChatAccessConfig(ChatContextConfig):
    """会话访问与配额配置字段（设置页分组 `chat`）"""

    owner_only: bool = field(
        default=False,
        metadata=describe(
            "owner_only",
            "仅框架主人可用：开启后非管理员用户的消息不触发智能体（Dashboard 不受限制）",
            "chat",
            59,
            "switch",
        ),
    )

    user_rate_limit: int = field(
        default=0,
        metadata=describe(
            "user_rate_limit",
            "群聊每用户每分钟触发上限（滑动窗口，0 不限，管理员豁免），超限静默丢弃并至多提示一次",
            "chat",
            60,
            "number",
        ),
    )

    user_daily_budget: int = field(
        default=0,
        metadata=describe(
            "user_daily_budget",
            "用户级每日 token 配额（0 不限，管理员豁免）：按消息发送者累计，超限拒绝并至多提示一次",
            "chat",
            61,
            "number",
        ),
    )

    group_isolation: bool = field(
        default=False,
        metadata=describe(
            "group_isolation", "群聊按成员隔离会话：每个成员独立上下文/人格/记忆，默认关闭", "chat", 66, "switch"
        ),
    )

    identity_note_other_agents: bool = field(
        default=True,
        metadata=describe(
            "identity_note_other_agents",
            "系统提示注入「群内其他智能体不是你」认知条款，防止认领别人的发言",
            "chat",
            68,
            "switch",
        ),
    )

    bot_cross_talk: bool = field(
        default=True,
        metadata=describe(
            "bot_cross_talk",
            "bot 互聊（拟人化）：同后端其它 bot 账户在群里发言/点名时允许参与对话；连续超过 3 轮自动收口等真人发言。"
            "关闭则兄弟 bot 的消息只旁听不响应",
            "chat",
            67,
            "switch",
        ),
    )

    chat_listen_mode: str = field(
        default="all",
        metadata=describe(
            "chat_listen_mode",
            "会话监听模式：all 全部响应 / whitelist 仅响应 chat_whitelist 名单内的会话；"
            "配合会话面板的屏蔽开关可静音指定会话",
            "chat",
            64,
            "select",
            ["all", "whitelist"],
        ),
    )

    chat_whitelist: list[str] = field(
        default_factory=list,
        metadata=describe(
            "chat_whitelist",
            "白名单会话列表（chat_listen_mode=whitelist 时生效），填 chat_key（如 onebot11:group:123456），"
            "支持前缀匹配平台段",
            "chat",
            65,
            "lines",
        ),
    )

    user_mute_ai: bool = field(
        default=True,
        metadata=describe(
            "user_mute_ai",
            "AI 可自主屏蔽用户：开启后 user_mute 工具对普通触发的回合可用，AI "
            "骚扰防护自己决策（被持续辱骂等场景直接屏蔽，而不是继续对话）",
            "chat",
            87,
            "switch",
        ),
    )

    user_mute_max_hours: int = field(
        default=72,
        metadata=describe(
            "user_mute_max_hours",
            "AI 屏蔽时长上限（小时）：AI 添加的屏蔽到期自动解封，超上限自动收敛到上限；0 = 关闭 AI "
            "屏蔽（仅管理员触发时可用，可永久）",
            "chat",
            88,
            "number",
        ),
    )

    context_mode: str = field(default="personal", metadata=describe("context_mode", "上下文共享：independent 只用本会话 / personal 在私聊引用同一人的个人资料与近期群聊线索 / linked 引用明确列出的会话；不默认把私聊带入群聊", "chat", 111, "select", ["independent", "personal", "linked"]))
    context_sources: list[str] = field(default_factory=list, metadata=describe("context_sources", "关联来源会话键：仅 linked 模式生效；其它群内容只在明确列为来源时引用，私聊来源还需满足身份和共享授权", "chat", 112, "list"))
    context_share_accounts: bool = field(default=False, metadata=describe("context_share_accounts", "跨机器人账户及已关联私聊身份共享个人资料：默认关闭；开启前复核既有画像与个人记忆的内容", "chat", 113, "switch"))
    context_share_private_in_groups: bool = field(default=False, metadata=describe("context_share_private_in_groups", "允许将发言人的私聊资料用于群聊回复：默认关闭；群内其他人可能看到这些内容，请先确认授权", "chat", 114, "switch", dangerous=True))
    context_memory_write: bool = field(default=True, metadata=describe("context_memory_write", "允许新增长期记忆与自动记忆提取；关闭不清空已有记忆，聊天记录与摘要仍保存", "chat", 115, "switch"))
    context_history_tokens: int = field(default=CONTEXT_HISTORY_TOKENS, metadata=describe("context_history_tokens", "跨会话引用的 token 预算：优先保留最近资料，0 禁用跨会话文本引用；不影响本会话历史", "chat", 116, "number", minimum=0))

    budget_profile: str = field(default="economy", metadata=describe("budget_profile", "低 token 预设：balanced 均衡 / economy 节省 / continuous 保留连续性 / custom 自定义行为", "chat", 106, "select", ["balanced", "economy", "continuous", "custom"]))
    budget_behaviors: list[str] = field(default_factory=list, metadata=describe("budget_behaviors", "自定义低 token 行为：只在 custom 预设生效；会话面板可查看各行为的说明与实际状态", "chat", 107, "list", list(BUDGET_BEHAVIORS)))
    budget_history_turns: int = field(default=BUDGET_HISTORY_TURNS, metadata=describe("budget_history_turns", "低 token 历史轮数上限：保留完整回合，0 不限制；仅 trim_history 行为生效时使用", "chat", 108, "number", minimum=0))
    budget_history_tokens: int = field(default=BUDGET_HISTORY_TOKENS, metadata=describe("budget_history_tokens", "低 token 历史 token 预算：从新到旧保留完整回合，0 不限制；不截断工具调用与结果", "chat", 109, "number", minimum=0))
    budget_output_tokens: int = field(default=BUDGET_OUTPUT_TOKENS, metadata=describe("budget_output_tokens", "低 token 单次输出上限：0 沿用模型设置；仅 limit_output 生效时使用，不放宽现有硬上限", "chat", 110, "number", minimum=0))

    budget_mode: bool = field(
        default=False,
        metadata=describe(
            "budget_mode",
            "低token模式（全局）：chat 回合按实际成本升序优先便宜模型，任务冲突判定跳过 AI 直接入队，"
            "记忆语义检索降级为词面匹配，系统提示词轻量瘦身（kb/技能清单跳过，人格保留）——不改变发言风格，"
            "省单价也省调用量",
            "chat",
            62,
            "switch",
        ),
    )

    budget_auto_on_limit: bool = field(
        default=False,
        metadata=describe(
            "budget_auto_on_limit",
            "超限自动低token：全局日上限（daily_token_limit）或会话日限额触发后，"
            "该会话自动进入低token模式直到次日（只影响之后的回合，不改写会话策略存储；默认关闭）",
            "chat",
            63,
            "switch",
        ),
    )


class ChatAccessI18n(ChatContextI18n):
    """会话访问与配额配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    context_mode = translations("上下文共享：独立会话、个人资料或指定来源；私聊不默认进入群聊", "上下文共享：獨立會話、個人資料或指定來源；私聊不預設進入群聊", "Context sharing: independent, personal, or selected sources; private chats do not enter groups by default", "会話の独立、個人資料、指定した参照元を選びます。私聊は既定でグループに共有しません", "Общий контекст: отдельный диалог, личные данные или выбранные источники; личная переписка не попадает в группы по умолчанию")
    context_sources = translations("明确关联的会话键；私聊还需身份与共享授权", "明確關聯的會話鍵；私聊仍需身分與共享授權", "Explicitly linked conversation keys; private sources also require identity and sharing permission", "明示的に関連付ける会話キーです。私聊には身元と共有の許可も必要です", "Ключи явно связанных диалогов; для личных источников также нужны связь личности и разрешение")
    context_share_accounts = translations("跨机器人账户共享个人资料：开启前复核旧画像和个人记忆", "跨機器人帳戶共享個人資料：開啟前複核舊画像和個人記憶", "Share personal data across bot accounts; review existing profiles and memories first", "ボットアカウント間で個人資料を共有します。既存の人物情報と記憶を先に確認してください", "Обмен личными данными между аккаунтами бота; сначала проверьте старые профили и память")
    context_share_private_in_groups = translations("允许发言人的私聊资料进入群聊回复：其他群成员可能看到，请先确认授权", "允許發言人的私聊資料進入群聊回應：其他群成員可能看到，請先確認授權", "Allow the speaker's private data in group replies; other members may see it, so obtain permission first", "発言者の私聊資料をグループ返信に使います。他の参加者にも見えるため、先に許可を確認してください", "Разрешить личные данные собеседника в ответах группе; другие участники могут их увидеть, сначала получите согласие")
    context_memory_write = translations("允许新增与自动提取长期记忆；不清空旧记忆，历史和摘要仍保存", "允許新增與自動提取長期記憶；不清空舊記憶，歷史和摘要仍保存", "Allow new and automatically extracted long-term memories; existing memories, history, and summaries remain", "長期記憶の追加と自動抽出を許可します。既存の記憶、履歴、要約は削除しません", "Разрешить добавление и автоматическое извлечение долговременной памяти; старая память, история и сводки сохраняются")
    context_history_tokens = translations("跨会话文本引用 token 预算；0 禁用引用，本会话历史不受影响", "跨會話文字引用 token 預算；0 停用引用，本會話歷史不受影響", "Token budget for linked text; 0 disables it without changing local history", "関連会話の引用トークン予算です。0 は引用を無効にし、この会話の履歴は変更しません", "Бюджет токенов для связанных текстов; 0 отключает ссылки, не меняя историю текущего диалога")

    budget_profile = translations("低 token 预设：均衡、节省、保留连续性或自定义", "低 token 預設：均衡、節省、保留連續性或自訂", "Low-token preset: balanced, economy, continuity, or custom", "低トークン設定：バランス、節約、連続性の保持、カスタムから選びます", "Профиль экономии токенов: баланс, экономия, непрерывность или свой набор")
    budget_behaviors = translations("自定义低 token 行为，仅 custom 预设生效；会话面板可查看说明", "自訂低 token 行為，僅 custom 預設生效；會話面板可查看說明", "Custom low-token behaviors; only used by the custom preset", "カスタム設定で使う低トークン動作です。会話設定で各動作を確認できます", "Действия для собственного профиля экономии; пояснения доступны в настройках диалога")
    budget_history_turns = translations("低 token 历史轮数上限：保留完整回合，0 不限制", "低 token 歷史輪數上限：保留完整回合，0 不限制", "Low-token history turn limit: keep complete turns; 0 means unlimited", "履歴に残す完全なターン数の上限です。0 は制限なしです", "Лимит полных ходов истории; 0 означает отсутствие ограничения")
    budget_history_tokens = translations("低 token 历史预算：从新到旧保留完整回合，0 不限制", "低 token 歷史預算：由新到舊保留完整回合，0 不限制", "Low-token history budget: keep newest complete turns; 0 means unlimited", "新しい完全なターンから残す履歴トークン予算です。0 は制限なしです", "Бюджет истории в токенах: сохраняются последние полные ходы; 0 без ограничения")
    budget_output_tokens = translations("低 token 输出上限：0 沿用模型设置，不放宽现有硬上限", "低 token 輸出上限：0 沿用模型設定，不放寬現有硬上限", "Low-token output cap: 0 keeps model settings; existing hard caps still apply", "出力トークン上限です。0 はモデル設定に従い、既存の上限は緩和しません", "Лимит выходных токенов; 0 сохраняет настройки модели и не ослабляет жёсткие лимиты")

    owner_only = translations(
        "仅框架主人可用：开启后非管理员用户的消息不触发智能体（Dashboard 不受限制）",
        "僅框架主人可用：開啟後非管理員使用者的訊息不觸發智能體（Dashboard 不受限制）",
        "Owner-only: when enabled, messages from non-admin users do not trigger the agent (Dashboard unaffected)",
        "オーナー限定：有効にすると非管理者のメッセージはエージェントを起こさない（Dashboard は影響なし）",
        "Только для владельца: сообщения не-админов не запускают агента (Dashboard не затронут)",
    )

    user_rate_limit = translations(
        "群聊每用户每分钟触发上限（滑动窗口，0 不限，管理员豁免），超限静默丢弃并至多提示一次",
        "群聊每用户每分钟觸發上限（滑动窗口，0 不限，管理员豁免），超限静默丢弃并至多提示一次",
        "Per-user messages per minute in groups (0 = unlimited; admins exempt)",
        "グループでユーザーごとの 1 分トリガー上限（スライディングウィンドウ、0 無制限、管理者は免除）。"
        "超過分は黙って破棄し最大 1 回通知",
        "Лимит срабатываний на пользователя в минуту в группах (скользящее окно, 0 — без лимита, админы освобождены); "
        "лишнее тихо отбрасывается с максимум одним предупреждением",
    )

    user_daily_budget = translations(
        "用户级每日 token 配额（0 不限，管理员豁免）：按消息发送者累计，超限拒绝并至多提示一次",
        "使用者級每日 token 配額（0 不限，管理員豁免）：按訊息發送者累計，超限拒絕並至多提示一次",
        "Per-user daily token budget (0 = unlimited, admins exempt): accumulated per sender; refuse when exceeded and "
        "warn at most once",
        "ユーザー単位の 1 日トークン上限（0=無制限、管理者は免除）：送信者ごとに累計し、超過時は拒否して最大 1 回通知",
        "Дневной лимит токенов на пользователя (0 = без лимита, админы без ограничений): суммируется по отправителю; "
        "при превышении отказ и одно предупреждение",
    )

    group_isolation = translations(
        "群聊按成员隔离会话：每个成员独立上下文/人格/记忆，默认关闭",
        "群聊按成员隔离会话：每个成员独立上下文/人格/记忆，預設关闭",
        "Isolate group sessions per member: each member gets independent context/persona/memory (off by default)",
        "グループチャットをメンバーごとにセッション分離：各メンバーが独立したコンテキスト/ペルソナ/記憶を持つ"
        "（既定オフ）",
        "Изолировать сессии группового чата по участникам: у каждого свой контекст/персона/память (по умолчанию выкл.)",
    )

    identity_note_other_agents = translations(
        "系统提示注入「群内其他智能体不是你」认知条款，防止认领别人的发言",
        "系统提示注入「群内其他智能体不是你」认知条款，防止认领别人的發言",
        "System note that other bots/agents in the group are not you, so their messages are not claimed",
        "「グループ内の他エージェントはあなたではない」という認識条項をシステムプロンプトへ注入し、"
        "他人の発言のなり代わり主張を防ぐ",
        "В системный промпт добавляется положение «другие агенты в группе — не ты», чтобы не присваивать чужие реплики",
    )

    bot_cross_talk = translations(
        "bot 互聊（拟人化）：同后端其它 bot 账户在群里发言/点名时允许参与对话；连续超过 3 轮自动收口等真人发言。"
        "关闭则兄弟 bot 的消息只旁听不响应",
        "bot 互聊（擬人化）：同後端其它 bot 帳戶在群裡發言/點名時允許參與對話；連續超過 3 輪自動收口等真人發言。"
        "關閉則兄弟 bot 的訊息只旁聽不回應",
        "Bot cross-talk: allow replies to other bot accounts on the same backend when they speak or mention the bot; "
        "auto-stop after 3 consecutive rounds. Off = sibling bots are observed only",
        "ボット同士の会話：同一バックエンドの他ボットアカウントの発言/メンションに応答を許可。連続 3 "
        "ラウンドを超えると自動停止。オフなら兄弟ボットは傍聴のみ",
        "Переписка ботов: разрешить отвечать другим ботам того же бэкенда при их сообщениях/упоминаниях; авто-стоп "
        "после 3 раундов подряд. Выкл. — только наблюдение",
    )

    chat_listen_mode = translations(
        "会话监听模式：all 全部响应 / whitelist 仅响应 chat_whitelist 名单内的会话；"
        "配合会话面板的屏蔽开关可静音指定会话",
        "會話監聽模式：all 全部回應 / whitelist 僅回應 chat_whitelist 名單內的會話；"
        "配合會話面板的屏蔽開關可靜音指定會話",
        "Session listen mode: all = respond to every session / whitelist = only sessions in chat_whitelist; combine "
        "with the session mute switch to silence specific sessions",
        "セッション監視モード：all すべて応答 / whitelist は chat_whitelist 内のセッションのみ応答。"
        "セッションパネルのミュートで特定セッションを消音可能",
        "Режим прослушивания сессий: all — отвечать во всех / whitelist — только сессии из chat_whitelist; вместе с "
        "переключателем в панели сессий можно заглушить отдельные",
    )

    chat_whitelist = translations(
        "白名单会话列表（chat_listen_mode=whitelist 时生效），填 chat_key（如 onebot11:group:123456），"
        "支持前缀匹配平台段",
        "白名單會話列表（chat_listen_mode=whitelist 時生效），填 chat_key（如 onebot11:group:123456），"
        "支援前綴匹配平台段",
        "Whitelisted sessions (used when chat_listen_mode=whitelist): chat_key values such as onebot11:group:123456; "
        "prefixes match the platform segment",
        "ホワイトリストのセッション一覧（chat_listen_mode=whitelist 時に有効）。chat_key（例 onebot11:group:123456）"
        "を指定、プラットフォーム部分の前方一致可",
        "Белый список сессий (при chat_listen_mode=whitelist): chat_key, напр. onebot11:group:123456; поддерживается "
        "совпадение по префиксу платформы",
    )

    user_mute_ai = translations(
        "AI 可自主屏蔽用户：开启后 user_mute 工具对普通触发的回合可用，AI 骚扰防护自己决策（被持续辱骂等场景直接屏蔽，"
        "而不是继续对话）",
        "AI 可自主屏蔽使用者：開啟後 user_mute 工具對普通觸發的回合可用，AI "
        "騷擾防護自己決策（被持續辱罵等場景直接屏蔽，而不是繼續對話）",
        "Let the AI mute users: enables the user_mute tool on normal triggered turns so the AI can defend itself from "
        "harassment (mute instead of continuing to engage)",
        "AI がユーザーを自主ミュート可能：有効にすると通常トリガーのターンで user_mute ツールが使え、AI "
        "が嫌がらせ対策を自分で判断（継続的な暴言などは会話を続けずミュート）",
        "AI может сам заглушать пользователей: инструмент user_mute доступен в обычных ходах, AI сам решает защиту от "
        "harassment (при постоянных оскорблениях — заглушить, а не продолжать диалог)",
    )

    user_mute_max_hours = translations(
        "AI 屏蔽时长上限（小时）：AI 添加的屏蔽到期自动解封，超上限自动收敛到上限；0 = 关闭 AI "
        "屏蔽（仅管理员触发时可用，可永久）",
        "AI 屏蔽時長上限（小時）：AI 添加的屏蔽到期自動解封，超上限自動收斂到上限；0 = 關閉 AI "
        "屏蔽（僅管理員觸發時可用，可永久）",
        "Max AI mute duration in hours: AI-created mutes expire automatically and clamp to the cap; 0 disables AI "
        "muting (admin-triggered mutes only, may be permanent)",
        "AI ミュートの最大時間（時間）：AI が追加したミュートは期限切れで自動解除、上限を超えると上限に丸める。0 は AI "
        "ミュート無効（管理者トリガーのみ可、無期限可）",
        "Максимальная длительность заглушения AI в часах: созданные AI заглушения истекают и ограничиваются порогом; 0 "
        "— AI-заглушение отключено (только админ может, в т.ч. навсегда)",
    )

    budget_mode = translations(
        "低token模式（全局）：chat 回合按实际成本升序优先便宜模型，任务冲突判定跳过 AI 直接入队，"
        "记忆语义检索降级为词面匹配，系统提示词轻量瘦身（kb/技能清单跳过，人格保留）——不改变发言风格，省单价也省调用量",
        "低token模式（全域）：chat 回合按實際成本升序優先便宜模型，任務衝突判定跳過 AI 直接入隊，"
        "記憶語意檢索降級為詞面匹配，系統提示詞輕量瘦身（kb/技能清單跳過，人格保留）——不改變發言風格，省單價也省呼叫量",
        "Low-token mode (global): chat turns prefer cheaper models by actual cost, task conflict checks skip AI and "
        "enqueue directly, semantic memory search falls back to lexical matching, and the system prompt is slimmed "
        "(kb/skills lists skipped, persona kept) — speaking style is unchanged",
        "低トークンモード（グローバル）：chat ターンは実コスト昇順で安いモデルを優先、タスク衝突判定は AI "
        "を飛ばして直接キューへ、記憶検索は語句一致へ降級、システムプロンプトを軽量化（kb/スキル一覧を省略、"
        "ペルソナは保持）——口調は変えず単価と呼び出し量を節約",
        "Режим низкого расхода токенов (глобально): ходы chat предпочитают более дешёвые модели по фактической "
        "стоимости, проверка конфликта задач пропускает AI и ставит в очередь, семантический поиск памяти откатывается "
        "к лексическому, системный промпт облегчается (kb/списки навыков опускаются, персона сохраняется) — стиль речи "
        "не меняется",
    )

    budget_auto_on_limit = translations(
        "超限自动低token：全局日上限（daily_token_limit）或会话日限额触发后，"
        "该会话自动进入低token模式直到次日（只影响之后的回合，不改写会话策略存储；默认关闭）",
        "超限自動低token：全域日上限（daily_token_limit）或會話日限額觸發後，"
        "該會話自動進入低token模式直到次日（只影響之後的回合，不改寫會話策略儲存；預設關閉）",
        "Auto low-token after limit: once the global daily limit (daily_token_limit) or the session daily limit is hit,"
        " that session enters low-token mode until next day (affects later turns only, does not rewrite stored session "
        "policy; off by default)",
        "上限超過で自動低トークン：グローバル日上限（daily_token_limit）"
        "またはセッション日上限に達したセッションは翌日まで低トークンモードに入る（以降のターンのみ影響、"
        "保存済みポリシーは書き換えない。既定オフ）",
        "Авто-режим низкого расхода при превышении: после срабатывания глобального дневного лимита (daily_token_limit) "
        "или дневного лимита сессии она переходит в low-token до следующего дня (влияет только на следующие ходы, "
        "сохранённая политика не меняется; выкл. по умолчанию)",
    )
