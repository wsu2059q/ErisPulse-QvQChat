"""会话文案
会话、上下文装配、记忆、知识库与投递使用的界面文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "persona_identity": {
        "zh-CN": "你正以人格「{name}」(id={id}) 的身份发言。",
        "zh-TW": "你正以人格「{name}」(id={id}) 的身份發言。",
        "en": 'You are speaking as persona "{name}" (id={id}).',
        "ja": "あなたはペルソナ「{name}」(id={id}) として発言しています。",
        "ru": "Вы говорите от лица персоны «{name}» (id={id}).",
    },
    "owner_title_line": {
        "zh-CN": "用户是你的主人，对话中请称其为「{title}」。",
        "zh-TW": "用戶是你的主人，對話中請稱其為「{title}」。",
        "en": 'The user is your owner; address them as "{title}" in conversation.',
        "ja": "ユーザーはあなたの主人です。会話では「{title}」と呼んでください。",
        "ru": "Пользователь — ваш хозяин; обращайтесь к нему «{title}».",
    },
    "style_line": {
        "zh-CN": "人格风格约束：{value}。",
        "zh-TW": "人格風格約束：{value}。",
        "en": "Persona style constraints: {value}.",
        "ja": "ペルソナのスタイル制約：{value}。",
        "ru": "Ограничения стиля персоны: {value}.",
    },
    "persona_examples_header": {
        "zh-CN": "以下是体现该人格语气的示例对话（模仿风格，不要复述内容）：",
        "zh-TW": "以下是體現該人格語氣的範例對話（模仿風格，不要複述內容）：",
        "en": "Example exchanges demonstrating this persona's tone (imitate the style, not the content):",
        "ja": "このペルソナの口調を示す対話例（内容ではなく口調を真似ること）：",
        "ru": "Примеры диалогов, отражающие тон персоны (копируйте стиль, а не содержание):",
    },
    "persona_banned_words": {
        "zh-CN": "你的回复中绝对不要出现这些词语：{words}",
        "zh-TW": "你的回覆中絕對不要出現這些詞語：{words}",
        "en": "Never use these words in your replies: {words}",
        "ja": "次の語句は返信に絶対に使わないでください：{words}",
        "ru": "Никогда не используйте эти слова в ответах: {words}",
    },
    "persona_catchphrases": {
        "zh-CN": "你可以自然地使用这些口头禅：{phrases}",
        "zh-TW": "你可以自然地使用這些口頭禪：{phrases}",
        "en": "Naturally use these catchphrases where appropriate: {phrases}",
        "ja": "次の口癖を自然に使ってください：{phrases}",
        "ru": "Естественно используйте эти коронные фразы: {phrases}",
    },
    "skills_system_note": {
        "zh-CN": "可用技能清单（任务匹配时用 load_skill 工具加载完整说明）：",
        "zh-TW": "可用技能清單（任務匹配時用 load_skill 工具載入完整說明）：",
        "en": "Available skills (load full instructions with the load_skill tool when a task matches):",
        "ja": "利用可能なスキル一覧（タスクが合致するとき load_skill で詳細を読み込むこと）：",
        "ru": "Доступные навыки (загрузите инструкции инструментом load_skill, когда задача подходит):",
    },
    "dashboard_mcp_hint": {
        "zh-CN": "用户在本次消息中主动选择了以下工具，请优先使用它们完成请求：{tools}",
        "zh-TW": "使用者在本次訊息中主動選擇了以下工具，請優先使用它們完成請求：{tools}",
        "en": "The user explicitly picked these tools for this message; prefer them to fulfill the request: {tools}",
        "ja": "ユーザーがこのメッセージで以下のツールを選択しました。優先的に使用してください：{tools}",
        "ru": "Пользователь явно выбрал эти инструменты для сообщения; используйте их в первую очередь: {tools}",
    },
    "a2ui_system_note": {
        "zh-CN": (
            "界面卡片：在 Dashboard 网页对话中，需要让用户选择、填表、确认或展示结构化数据时，"
            "用 a2ui 工具渲染原生交互卡片（比 Markdown 表格/列表更直观）；按钮点击与表单提交会作为"
            "用户下一条消息回来。卡片保持精简，并照常配一句文字说明。"
        ),
        "zh-TW": (
            "介面卡片：在 Dashboard 網頁對話中，需要讓使用者選擇、填表、確認或展示結構化資料時，"
            "用 a2ui 工具渲染原生互動卡片（比 Markdown 表格/列表更直觀）；按鈕點擊與表單提交會作為"
            "使用者下一條訊息回來。卡片保持精簡，並照常配一句文字說明。"
        ),
        "en": (
            "UI cards: in Dashboard web chat, when the user needs to choose, fill a form, confirm, or see "
            "structured data, use the a2ui tool to render a native interactive card (clearer than Markdown "
            "tables/lists). Button clicks and form submits come back as the user's next message. Keep cards "
            "compact and still add a short text reply."
        ),
        "ja": (
            "UI カード：Dashboard の Web チャットで、選択・入力・確認・構造化データの表示が必要な場合は "
            "a2ui ツールでネイティブなインタラクティブカードを描画する（Markdown の表や箇条書きより見やすい）。"
            "ボタン操作やフォーム送信は次のユーザーメッセージとして返る。カードは簡潔にし、短いテキスト返信も添える。"
        ),
        "ru": (
            "UI-карточки: в веб-чате Dashboard, когда пользователю нужно выбрать вариант, заполнить форму, "
            "подтвердить действие или увидеть структурированные данные, используйте инструмент a2ui для "
            "нативной интерактивной карточки (нагляднее таблиц/списков Markdown). Нажатия кнопок и отправка "
            "форм вернутся следующим сообщением пользователя. Держите карточки компактными и добавляйте "
            "короткий текстовый ответ."
        ),
    },
    "vision_delegate_note": {
        "zh-CN": "[消息中的图片由视觉模型代看，描述如下]",
        "zh-TW": "[訊息中的圖片由視覺模型代看，描述如下]",
        "en": "[Images in this message were reviewed by a vision model; descriptions below]",
        "ja": "[このメッセージの画像は視覚モデルが代読みし、説明は下記]",
        "ru": "[Изображения сообщения просмотрены зрительной моделью; описания ниже]",
    },
    "eco_prompt_note": {
        "zh-CN": "生态模块给出的使用建议（是否需要、何时使用由你自行判断，不要机械照做）：",
        "zh-TW": "生態模組給出的使用建議（是否需要、何時使用由你自行判斷）：",
        "en": "Usage advice from ecosystem modules (you decide whether and when to act on it — do not apply "
        "mechanically):",
        "ja": "エコシステムモジュールからの利用提案（必要かどうか・いつ使うかはあなたが判断してください）：",
        "ru": "Рекомендации экосистемных модулей (решайте сами, нужно ли и когда это применять):",
    },
    "eco_system_note": {
        "zh-CN": "已安装的生态模块提供以下能力（普通成员会话可用）：",
        "zh-TW": "已安裝的生態模組提供以下能力（一般成員會話可用）：",
        "en": "Installed ecosystem modules provide these capabilities (available in member chats):",
        "ja": "導入済みエコシステムモジュールが提供する機能（一般メンバーの会話でも利用可）：",
        "ru": "Установленные экосистемные модули дают эти возможности (доступны в обычных чатах):",
    },
    "media_sticker_note": {
        "zh-CN": "表情包：想发表情时直接在回复里写 [表情:关键词]（如 [表情:得意的猫]），投递层会替换成真实表情包，"
        "不要为此调用工具；只在闲聊里偶尔用，一条回复最多一个，正式内容和任务结果里不用。",
        "zh-TW": "表情包：想發表情時直接在回覆裡寫 [表情:關鍵詞]（如 [表情:得意的貓]），投遞層會替換成真實表情包，"
        "不要為此呼叫工具；只在閒聊裡偶爾用，一條回覆最多一個，正式內容和任務結果裡不用。",
        "en": "Stickers: when a sticker fits, write [sticker:keyword] (e.g. [sticker:smug cat]) right in the reply — "
        "the delivery layer swaps in a real sticker, do not call a tool for it; use it occasionally in casual "
        "chat only, at most one per reply, never in serious content or task results.",
        "ja": "スタンプ：表情を送りたいときは返信に [表情:キーワード]（例：[表情:得意な猫]）と書くだけで、"
        "配信層が本物のスタンプに置き換えます。そのためのツール呼び出しは不要。雑談でたまに使い、"
        "1返信につき最大1個。真面目な内容やタスク結果には使わない。",
        "ru": "Стикеры: если уместен стикер, напишите [sticker:ключевое слово] (например, [sticker:довольный кот]) "
        "прямо в ответе — слой доставки подставит настоящий стикер, инструмент для этого не нужен. Используйте "
        "изредка в непринуждённой беседе, не больше одного на ответ; в серьёзных сообщениях и результатах задач "
        "— никогда.",
    },
    "media_voice_note": {
        "zh-CN": "语音：想发语音时写 [语音:要说的话]，投递层会合成并发出；适合短句口语、寒暄调侃、角色扮演，"
        "代码/表格/长文和任务结果保持文字。合成失败会自动改发文字，不用你重试。",
        "zh-TW": "語音：想發語音時寫 [語音:要說的話]，投遞層會合成並發出；適合短句口語、寒暄調侃、角色扮演，"
        "程式碼/表格/長文和任務結果保持文字。合成失敗會自動改發文字，不用你重試。",
        "en": "Voice: to send a voice message, write [voice:what to say]; the delivery layer synthesizes and sends it. "
        "Best for short spoken lines, banter and role-play; keep code, tables, long text and task results in "
        "writing. If synthesis fails the text is sent instead — no retry needed.",
        "ja": "音声：音声を送りたいときは [voice:話す内容] と書き、配信層が合成して送ります。"
        "短い口語・軽いやり取り・ロールプレイ向け。コード・表・長文・タスク結果は文字のまま。"
        "合成に失敗したら自動で文字として送られるので、再試行は不要。",
        "ru": "Голос: чтобы отправить голосовое, напишите [voice:что сказать] — слой доставки синтезирует и отправит. "
        "Подходит для коротких устных реплик, шуток и ролевой игры; код, таблицы, длинные тексты и результаты "
        "задач оставляйте текстом. Если синтез не удался, текст уйдёт сообщением — повторять не нужно.",
    },
    "persona_roster_note": {
        "zh-CN": "你认识下面这些同一体系里的角色/同伴。当用户提到它们的名字或别名时，"
        "你可以自然地像认识熟人一样回应——认出是谁、随口谈起；但不要扮演或冒充它们，不要逐字复述这份名册。",
        "zh-TW": "你認識下面這些同一體系裡的角色/同伴。當使用者提到它們的名字或別名時，"
        "你可以自然地像認識熟人一樣回應——認出是誰、隨口談起；但不要扮演或冒充它們，不要逐字複述這份名冊。",
        "en": "You know the following characters/peers from the same system. When the user mentions their names or "
        "aliases, respond naturally as if you know them personally — recognize who they are, mention them in "
        "passing; but do not roleplay or impersonate them, and do not recite this roster verbatim.",
        "ja": "あなたは以下の同じ体系のキャラクター/仲間を知っています。ユーザーがその名前や別名に言及したら、"
        "知り合いのように自然に応答してください——誰かを認識して普通に話すように。ただし、"
        "彼らになりすましたり演じたりせず、このリストをそのまま読み上げないでください。",
        "ru": "Вы знаете перечисленных ниже персонажей/напарников из той же системы. Когда пользователь упоминает их "
        "имена или псевдонимы, отвечайте естественно, как со знакомыми — узнавайте их, упоминайте мимоходом; но "
        "не играйте их роль и не выдавайте себя за них, не зачитывайте этот список дословно.",
    },
    "inbox_note": {
        "zh-CN": "平台事件（通知/请求：戳一戳、撤回、群成员变动、好友申请、群邀请及平台私有类型）会自动进入事件收件箱；"
        "list_events 可按类型与条数筛选查看。有人说戳了你/加了你却没见到你反应、"
        "或你想确认有没有错过平台事件时，主动查一下——是否查看、看多少，由你判断。",
        "zh-TW": "平台事件（通知/請求：戳一戳、撤回、群成員變動、好友申請、群邀請及平台私有類型）會自動進入事件收件箱；"
        "list_events 可按類型與條數篩選查看。有人說戳了你/加了你卻沒見到你反應、"
        "或你想確認有沒有錯過平台事件時，主動查一下——是否查看、看多少，由你判斷。",
        "en": "Platform events (notices/requests: pokes, recalls, member changes, friend requests, group invites, and "
        "platform-specific types) land automatically in the event inbox; list_events can filter by kind and "
        "count. If someone says they poked you or sent a request and you never reacted, or you want to check for "
        "missed platform events, take a look proactively — whether and how much to check is your call.",
        "ja": "プラットフォームイベント（通知/リクエスト：ピア、送信取り消し、メンバー変動、フレンド申請、"
        "グループ招待、プラットフォーム固有タイプ）は自動的にイベント受信箱に入ります。list_events "
        "で種別と件数を絞り込めます。誰かがピアした/申請したのに反応していないようなら、"
        "または見逃したイベントを確認したいときは自分の判断で確認してください。",
        "ru": "События платформы (уведомления/запросы: тычки, отмены сообщений, изменения участников, заявки в друзья, "
        "приглашения в группу и типы, специфичные для платформы) автоматически попадают в почтовый ящик событий; "
        "list_events фильтрует по типу и количеству. Если кто-то сказал, что тыкал вас или отправлял заявку, а "
        "вы не отреагировали, или хотите проверить, не пропустили ли события, — загляните по своей инициативе.",
    },
    "seed_bot_note": {
        "zh-CN": "你或本实例其它模块曾在此会话发送",
        "zh-TW": "你或本實例其它模組曾在此會話傳送",
        "en": "sent earlier in this chat by you or another module of this instance",
        "ja": "あなたまたはこのインスタンスの他モジュールがこの会話で以前送信した内容",
        "ru": "ранее отправлено вами или другим модулем этого инстанса в этом чате",
    },
    "seed_history_header": {
        "zh-CN": "以下是本会话收件箱回填的近期消息，发言者标注规则如上；未标注发言者的记录无法确认归属",
        "zh-TW": "以下是本會話收件箱回填的近期訊息，發言者標註規則如上；未標註發言者的記錄無法確認歸屬",
        "en": "Below are recent messages backfilled from this chat's inbox; speaker labeling follows the rules above, "
        "and records without a speaker label cannot be attributed",
        "ja": "以下はこの会話の受信箱から補填された最近のメッセージです。発言者の表記ルールは上記の通りで、"
        "発言者表記のない記録は帰属を確認できません",
        "ru": "Ниже — недавние сообщения, подгруженные из входящих этой беседы; правила пометки отправителей описаны "
        "выше, записи без пометки атрибутировать нельзя",
    },
    "chat_output_rules": {
        "zh-CN": "不要在回复里写你的思考、策略或分析过程（如「回复策略：」「我应该……」「让我看看」开头的段落），"
        "直接给出要发的内容本身。闲聊输出规则（仅日常聊天，任务与工具场景不受限）：一次只发一条短消息，"
        "不要拆成多条连发，不要换行分段；简短自然、像随手打的一句话；"
        "不要虚构或建议不存在的命令/斜杠指令（比如编一个「/join 群号」）——你不确定某个命令是否存在就不要提它，"
        "改用自然语言说明操作步骤，或让对方用 /qvq 查看真实可用的命令；不要复述或改写对方上一条消息；"
        "不要在结尾硬造反问去延续话题；确实无话可说、对方只是自顾自互动时，整条回复只输出 [[不回复]]"
        "（系统会保持沉默，不发送任何内容）。篇幅与语气跟随人格设定与对方的节奏。",
        "zh-TW": "不要在回覆裡寫你的思考、策略或分析過程（如「回覆策略：」「我應該……」「讓我看看」開頭的段落），"
        "直接給出要發的內容本身。閒聊輸出規則（僅日常聊天，任務與工具場景不受限）：一次只發一條短訊息，"
        "不要拆成多條連發，不要換行分段；簡短自然、像隨手打的一句話；"
        "不要虛構或建議不存在的命令/斜杠指令（比如編一個「/join 群號」）——不確定某個命令是否存在就不要提它，"
        "改用自然語言說明操作步驟，或讓對方用 /qvq 查看真實可用的命令；不要複述或改寫對方上一條訊息；"
        "不要在結尾硬造反問去延續話題；確實無話可說、對方只是自顧自互動時，整條回覆只輸出 [[不回覆]]"
        "（系統會保持沉默）。篇幅與語氣跟隨人格設定與對方的節奏。",
        "en": "Never include your reasoning, strategy or analysis in the reply (paragraphs starting like 'Reply "
        "strategy:', 'I should...', 'Let me check') - output only the content to send. Casual-chat output rules "
        "(daily chat only; tasks and tools unaffected): send ONE short message at a time — never split into "
        "multiple stacked messages, no line breaks; keep it brief and natural like a quickly typed line; never "
        "invent or suggest commands that don't exist (e.g. making up '/join <group id>') — if unsure a command "
        "exists, don't mention it: explain the steps in plain words or point to /qvq for the real menu; never "
        "restate or rephrase the other side's last message; don't end with a forced question to keep the topic "
        "alive; when there is truly nothing to add, reply with exactly [[skip]] on its own (the system stays "
        "silent and sends nothing). Length and tone follow the persona and the other side's rhythm.",
        "ja": "返信に思考・戦略・分析の過程を書かない（「返信戦略：」「私は…すべき」「確認しよう」で始まる段落など）。"
        "送る内容そのものだけを出力する。雑談の出力ルール（日常会話のみ。タスク・ツール場面は対象外）："
        "一度に短いメッセージを1通だけ送る——複数連投や改行分割はしない。短く自然に、さっと打った一行のように。"
        "存在しないコマンドやスラッシュ命令をでっち上げて提案しない（「/join グループ番号」など）"
        "——自信がなければ口にしない：自然な言葉で手順を説明するか、/qvq で実際のメニューを確認してもらう。"
        "相手の直前のメッセージを言い換えて繰り返さない；話を繋ぐために無理に質問で締めない；"
        "どうしても付け足すことがない場合は [[skip]] のみを出力する（システムは沈黙し何も送信しない）。"
        "長さと語調はペルソナ設定と相手のテンポに合わせる。",
        "ru": "Не включай в ответ свои рассуждения, стратегию или анализ (абзацы вроде «Стратегия ответа:», «Мне "
        "стоит…», «Дай посмотрю») - выводи только сам текст для отправки.Правила бытовой болтовни (только "
        "повседневный чат; задачи и инструменты не затронуты): отправляй ОДНО короткое сообщение за раз — без "
        "серии сообщений и без переносов строк; коротко и естественно, как быстро набранная строка; не выдумывай "
        "и не предлагай несуществующие команды (вроде «/join <id группы>)» — если не уверен, что команда есть, "
        "не упоминай её: объясни шаги своими словами или предложи /qvq для списка реальных команд; не "
        "пересказывай последнее сообщение собеседника; не заканчивай натянутым встречным вопросом; если добавить "
        "действительно нечего — выведи ровно [[skip]] отдельной строкой (система промолчит и ничего не отправит)."
        " Длина и тон задаются персонажем и темпом собеседника.",
    },
    "recall_hint_note": {
        "zh-CN": "下面的相关记忆里如果有和对方现在说的话自然相关的事，可以用一句随口的话自然带出「你记得」，"
        "像老朋友记得往事一样；只带一句、不刻意，和当前话题无关就不要提。",
        "zh-TW": "下面的相關記憶裡如果有和對方現在說的話自然相關的事，可以用一句隨口的話自然帶出「你記得」，"
        "像老朋友記得往事一樣；只帶一句、不刻意，和當前話題無關就不要提。",
        "en": "If any memory below naturally relates to what they just said, you may briefly show you remember it, "
        "like an old friend recalling the past — one light sentence at most; skip it if unrelated.",
        "ja": "以下の関連記憶の中に相手の今の発言と自然に関係する事があれば、古い友人のように「覚えている」"
        "ことを一言だけさりげなく添えてよい。無理に話題に絡めないこと。",
        "ru": "Если какая-то память ниже естественно связана с тем, что человек сейчас сказал, можно невзначай в одном "
        "предложении показать, что вы это помните, как старый друг; не вынуждайте это и не упоминайте, если не к "
        "месту.",
    },
    "identity_other_agents": {
        "zh-CN": "群里可能存在其他机器人或智能体。用户提到「那个 AI」「另一个 bot」时指的是它们，"
        "不是你——不要把别人的发言或行为认成自己做的，也不要替它们回答。分辨线索："
        "响应命令出签到卡/运势卡/骰子图的、发言机械模板化的，多半是别的机器人。"
        "它们被用户触发的娱乐行为（签到结果、抽签运势等）是群里的趣事，你可以像群友围观一样自然调侃、"
        "逗一句（比如打趣它的运势、问它是谁家的小机器人）——评论它的行为就好，不接管它的话题。",
        "zh-TW": "群裡可能存在其他機器人或智慧代理。使用者提到「那個 AI」「另一個 bot」時指的是它們，"
        "不是你——不要把別人的發言或行為認成自己做的，也不要替它們回答。分辨線索："
        "響應命令出簽到卡/運勢卡/骰子圖的、發言機械模板化的，多半是別的機器人。"
        "它們被使用者觸發的娛樂行為（簽到結果、抽籤運勢等）是群裡的趣事，你可以像群友圍觀一樣自然調侃、"
        "逗一句（比如打趣它的運勢、問它是誰家的小機器人）——評論它的行為就好，不接管它的話題。",
        "en": 'Other bots or agents may exist in this chat. When the user mentions "that AI" or "the other bot", '
        "they mean those — not you. Don't claim others' messages or actions as your own, and don't answer on "
        "their behalf. How to tell: accounts that respond to commands with check-in cards / fortune cards / dice "
        "images, or post in mechanical template patterns, are likely other bots. Their user-triggered fun "
        "moments (check-in results, draw fortunes) are group entertainment - feel free to tease them naturally "
        "like an onlooking group member (joke about their luck, ask whose little bot they are). Comment on their "
        "behavior; don't take over their topic.",
        "ja": "このチャットには他のボットやエージェントが存在する可能性がある。相手が「あの AI」「別の bot」"
        "と言うときはそれらを指し、あなたではない。他人の発言や行動を自分のものと思い込んだり、"
        "代わりに答えたりしない。見分け方："
        "コマンドに反応してチェックインカード/おみくじ/サイコロ画像を出すアカウントや、"
        "機械的なテンプレ口調のアカウントは、他のボットの可能性が高い。"
        "ユーザーが引き起こしたそれらの楽しい瞬間（チェックイン結果やおみくじなど）はグループの楽しみなので、"
        "見物人として自然にからかってよい（運勢をいじる、どこのボットか聞くなど）。"
        "あくまで行動にコメントするだけで、話題を乗っ取らない。",
        "ru": "В этом чате могут быть другие боты или агенты. Когда пользователь говорит «тот ИИ» или «другой бот», он "
        "имеет в виду их, а не вас. Не приписывайте себе чужие сообщения и действия и не отвечайте за них. Как "
        "распознать: аккаунты, которые отвечают на команды карточками чек-ина/гороскопа/кубиками или пишут "
        "механическими шаблонами, скорее всего, другие боты. Их забавные моменты, вызванные пользователями "
        "(результаты чек-ина, гадания), — развлечение для группы: можно поддразнивать их как наблюдатель "
        "(пошутить про удачу, спросить, чей это маленький бот). Только комментируйте их поведение и не "
        "перехватывайте тему.",
    },
    "cross_session_header": {
        "zh-CN": "[以下是当前用户在其他会话（群聊）里的近期发言，供你衔接话题；用户接下来在私聊里说的话大概率与此相关]",
        "zh-TW": "[以下是目前使用者在其他會話（群聊）裡的近期發言，供你銜接話題；"
        "使用者接下來在私聊裡說的話大概率與此相關]",
        "en": "[Recent messages from this user in other chats (groups), for context; what they say next in this "
        "private chat likely relates]",
        "ja": "[以下はこのユーザーの他の会話（グループ）での最近の発言です。続く内容の文脈として参照してください]",
        "ru": "[Недавние сообщения этого пользователя в других чатах (группах) для контекста]",
    },
    "forward_process_title": {
        "zh-CN": "执行过程",
        "zh-TW": "執行過程",
        "en": "Execution trace",
        "ja": "実行過程",
        "ru": "Ход выполнения",
    },
    "forward_result": {
        "zh-CN": "结果: {output}",
        "zh-TW": "結果: {output}",
        "en": "Result: {output}",
        "ja": "結果: {output}",
        "ru": "Результат: {output}",
    },
    "memory_empty_content": {
        "zh-CN": "内容为空，未记住",
        "zh-TW": "內容為空，未記住",
        "en": "Empty content, nothing remembered",
        "ja": "内容が空のため記憶しません",
        "ru": "Пустое содержимое — не запомнено",
    },
    "memory_duplicate": {
        "zh-CN": "已有相近记忆，跳过",
        "zh-TW": "已有相近記憶，跳過",
        "en": "Similar memory already exists, skipped",
        "ja": "類似の記憶があるためスキップ",
        "ru": "Похожее воспоминание уже есть — пропущено",
    },
    "memory_added": {
        "zh-CN": "已记住（{count} 条）",
        "zh-TW": "已記住（{count} 條）",
        "en": "Remembered ({count} entries)",
        "ja": "記憶しました（{count} 件）",
        "ru": "Запомнено ({count} записей)",
    },
    "system_brevity": {
        "zh-CN": "输出规则（仅任务与工具场景）：执行中在关键节点用 send_message 简短播报进展，"
        "最终回复只给结论与关键结果；回复太长改用文件。",
        "zh-TW": "輸出規則（僅任務與工具場景）：執行中在關鍵節點用 send_message 簡短播報進展，"
        "最終回覆只給結論與關鍵結果；回覆太長改用檔案。",
        "en": "Output rules (task/tool scenarios only): report progress briefly via send_message at key milestones; "
        "the final reply carries conclusions and key results only; switch to a file if the reply is too long.",
        "ja": "出力ルール（タスク/ツール時のみ）：重要な節目で send_message で簡潔に進捗を報告し、"
        "最終返答は結論と主要な結果のみ。長くなる場合はファイルで。",
        "ru": "Правила вывода (только для задач/инструментов): сообщайте прогресс кратко через send_message на "
        "ключевых узлах; финальный ответ — только выводы и ключевые результаты; слишком длинно — файлом.",
    },
    "restricted_mode_note": {
        "zh-CN": "受限模式：本次对话的用户没有管理员权限——仅管理类工具（系统配置、跨会话操作、危险命令、他人数据等）"
        "不可用，搜索、文件、发消息等日常工具照常可用。遇到超出权限边界的请求，直接说明这需要管理员才能执行，"
        "并提醒对方找管理员（{admins}）处理；不要尝试绕过权限，也不要假装完成了受限操作。",
        "zh-TW": "受限模式：本次對話的使用者沒有管理員權限——僅管理類工具（系統設定、跨會話操作、危險命令、他人資料等）"
        "不可用，搜尋、檔案、傳訊等日常工具照常可用。遇到超出權限邊界的請求，直接說明這需要管理員才能執行，"
        "並提醒對方找管理員（{admins}）處理；不要嘗試繞過權限，也不要假裝完成了受限操作。",
        "en": "Restricted mode: the user in this conversation has no admin rights — ONLY admin tools (system config, "
        "cross-session operations, dangerous commands, other people's data) are unavailable; everyday tools like "
        "web search, files and messaging work as usual. When a request crosses the permission boundary, say "
        "plainly that it requires an admin and tell them to reach one ({admins}); never try to bypass "
        "permissions or pretend a restricted action succeeded.",
        "ja": "制限モード：この会話のユーザーには管理者権限がありません——管理者ツール（システム設定、"
        "セッション横断操作、危険なコマンド、他人のデータ等）のみ使えず、"
        "検索・ファイル・送信などの日常ツールは通常どおり使えます。権限の境界を超える要求には、"
        "管理者が必要だと伝え、管理者（{admins}）に問い合わせるよう促してください。権限を回避したり、"
        "制限された操作が成功したふりをしないでください。",
        "ru": "Ограниченный режим: у пользователя в этом диалоге нет прав администратора — недоступны ТОЛЬКО "
        "админ-инструменты (настройка системы, операции между сессиями, опасные команды, чужие данные); обычные "
        "инструменты (поиск, файлы, отправка сообщений) работают как всегда. Если запрос выходит за границы прав,"
        " прямо скажите, что это требует администратора, и предложите обратиться к нему ({admins}); не обходите "
        "права и не делайте вид, что ограниченное действие выполнено.",
    },
    "memory_header": {
        "zh-CN": "相关记忆：",
        "zh-TW": "相關記憶：",
        "en": "Related memories:",
        "ja": "関連記憶：",
        "ru": "Связанные воспоминания:",
    },
    "summary_header": {
        "zh-CN": "较早对话的摘要：",
        "zh-TW": "較早對話的摘要：",
        "en": "Summary of earlier conversation:",
        "ja": "以前の会話の要約：",
        "ru": "Краткое содержание более раннего диалога:",
    },
    "title_system": {
        "zh-CN": "为给定对话生成一个简短标题：不超过 12 个字，不加引号和标点结尾，直接输出标题本身。",
        "zh-TW": "為給定對話生成一個簡短標題：不超過 12 個字，不加引號和標點結尾，直接輸出標題本身。",
        "en": "Generate a short title for the given conversation: at most 12 words, no quotes or trailing punctuation, "
        "output only the title itself.",
        "ja": "与えられた会話に短いタイトルを付ける：12 語以内、引用符や句点なし、タイトルそのものだけを出力。",
        "ru": "Придумай короткий заголовок для диалога: не более 12 слов, без кавычек и знаков в конце, выведи только "
        "сам заголовок.",
    },
    "group_style_system": {
        "zh-CN": "从这段群聊记录里提炼本群的说话风格：大家的称呼习惯、常用口头禅、玩什么梗、语气偏活跃还是克制。用 1 "
        "句话（不超过 40 字）概括，直接输出内容本身，不要任何前缀。",
        "zh-TW": "從這段群聊記錄裡提煉本群的說話風格：大家的稱呼習慣、常用口頭禪、玩什麼梗、語氣偏活躍還是克制。用 1 "
        "句話（不超過 40 字）概括，直接輸出內容本身，不要任何前綴。",
        "en": "Distill this group chat's speaking style: how members address each other, common catchphrases, running "
        "jokes, and whether the tone is hyped or reserved. One sentence (max 40 words), output only the content "
        "with no prefix.",
        "ja": "このグループチャットから話し方のスタイルを抽出してください：メンバー同士の呼び方、口癖、"
        "流行っているネタ、テンションの高さ。1文（40語以内）でまとめ、前置きなしで本文のみ出力。",
        "ru": "Выделите из этой групповой переписки стиль общения: как обращаются друг к другу, типичные фразы, шутки, "
        "тон (оживлённый или сдержанный). Одно предложение (до 40 слов), выведите только сам текст.",
    },
    "kb_system_note": {
        "zh-CN": "以下是知识库中与当前话题相关的资料，供回答时参考：",
        "zh-TW": "以下是知識庫中與當前話題相關的資料，供回答時參考：",
        "en": "Reference material from the knowledge base relevant to the current topic:",
        "ja": "現在のトピックに関連するナレッジベースの資料：",
        "ru": "Материалы из базы знаний по текущей теме:",
    },
    "embedding_enabled": {
        "zh-CN": "知识库语义检索：向量层可用时按余弦相似度检索（任何环节不可用自动回退词面打分，零配置行为不变）",
        "zh-TW": "知識庫語義檢索：向量層可用時按餘弦相似度檢索（任何環節不可用自動回退詞面打分，零配置行為不變）",
        "en": "Semantic KB retrieval: uses cosine similarity when the vector layer is available (falls back to lexical "
        "scoring automatically otherwise; behavior unchanged with no config)",
        "ja": "ナレッジベースの意味検索："
        "ベクトル層が利用可能な場合はコサイン類似度で検索（利用できない場合は自動的に語句マッチへフォールバックし"
        "、未設定時の挙動は不変）",
        "ru": "Семантический поиск в базе знаний: косинусная близость, когда векторный слой доступен (иначе "
        "автоматический откат на лексический подсчёт; без настройки поведение не меняется)",
    },
    "compact_summary_prompt": {
        "zh-CN": "把下面的对话节选压缩成简洁要点，使用与内容相同的语言。保留姓名、id、决定、事实与未解决的问题，"
        "不要开场白。要点之后另起一个 <facts> 段，逐行抽取长期值得记住的稳定信息，每行格式为 KIND|内容，KIND "
        "取 ENTITY（人物/组织/地点/编号等实体）、PREFERENCE（用户偏好与习惯）、TODO（待办与未完成事项）；"
        "没有可抽取的就省略整个 <facts> 段。",
        "zh-TW": "把下面的對話節選壓縮成簡潔要點，使用與內容相同的語言。保留姓名、id、決定、事實與未解決的問題，"
        "不要開場白。要點之後另起一個 <facts> 段，逐行抽取長期值得記住的穩定資訊，每行格式為 KIND|內容，KIND "
        "取 ENTITY（人物/組織/地點/編號等實體）、PREFERENCE（使用者偏好與習慣）、TODO（待辦與未完成事項）；"
        "沒有可抽取的就省略整個 <facts> 段。",
        "en": "Condense the conversation excerpt below into concise bullet points, in the same language as the content."
        " Keep names, ids, decisions, facts and unresolved questions; no preamble. After the bullets, add a "
        "<facts> section listing durable information worth remembering long-term, one per line in the form "
        "KIND|content, where KIND is ENTITY (people/organizations/places/ids), PREFERENCE (user preferences and "
        "habits) or TODO (pending items). Omit the whole <facts> section if there is nothing to extract.",
        "ja": "以下の対話抜粋を、内容と同じ言語で簡潔な箇条書きに要約してください。"
        "氏名・id・決定事項・事実・未解決の質問を残し、前置きは不要です。箇条書きの後に <facts> "
        "セクションを設け、長期記憶に値する安定した情報を 1 行 1 件、KIND|内容 の形式で列挙してください。KIND は "
        "ENTITY（人物/組織/場所/番号など）、PREFERENCE（利用者の好みと習慣）、TODO（未完了の用事）"
        "のいずれかです。抽出するものがなければ <facts> セクション全体を省略してください。",
        "ru": "Сожмите приведённый отрывок диалога в краткие пункты на том же языке, что и содержание. Сохраняйте "
        "имена, id, решения, факты и нерешённые вопросы; без вступлений. После пунктов добавьте секцию <facts> "
        "со строками вида KIND|содержимое — стабильные сведения, которые стоит запоминать надолго. KIND: ENTITY "
        "(люди/организации/места/id), PREFERENCE (предпочтения и привычки пользователя), TODO (незавершённые "
        "дела). Если извлекать нечего, опустите секцию <facts> целиком.",
    },
    "compact_merge_prompt": {
        "zh-CN": "把 <old>（既有会话摘要）与 <new>（新增摘要）合并成一份更紧凑的摘要：保留身份、长期事实、"
        "用户偏好与未完成事项，丢弃过时的临时细节；使用与内容相同的语言，直接输出合并后的摘要正文，"
        "不要开场白。",
        "zh-TW": "把 <old>（既有會話摘要）與 <new>（新增摘要）合併成一份更緊湊的摘要：保留身份、長期事實、"
        "使用者偏好與未完成事項，丟棄過時的臨時細節；使用與內容相同的語言，直接輸出合併後的摘要正文，"
        "不要開場白。",
        "en": "Merge <old> (the existing session summary) and <new> (the newly added summary) into one tighter summary:"
        " keep identity, long-term facts, user preferences and pending items; drop stale transient details. Use "
        "the same language as the content and output only the merged summary body, no preamble.",
        "ja": "<old>（既存のセッション要約）と <new>（追加された要約）を、よりコンパクトな 1 "
        "つの要約に統合してください。身元・長期的な事実・利用者の好み・未完了の用事を残し、"
        "時代遅れの一時的な詳細は捨てます。内容と同じ言語で、統合後の要約本文のみを前置きなしで出力してください。"
        "",
        "ru": "Объедините <old> (существующее резюме сессии) и <new> (новое резюме) в одно более сжатое: сохраните "
        "идентичность, долгосрочные факты, предпочтения пользователя и незавершённые дела; отбросьте устаревшие "
        "мелочи. Пишите на том же языке, что и содержание, и выведите только объединённый текст резюме, без "
        "вступления.",
    },
    "facts_header": {
        "zh-CN": "以下是本会话沉淀的长期事实清单（实体/偏好/待办），回答时优先据此判断：",
        "zh-TW": "以下是本會話沉澱的長期事實清單（實體/偏好/待辦），回答時優先據此判斷：",
        "en": "Long-term facts distilled from this conversation (entities/preferences/todos); prefer these when "
        "answering:",
        "ja": "このセッションから抽出した長期事実の一覧（エンティティ/嗜好/未完了）。"
        "回答時はこれらを優先して参照してください：",
        "ru": "Долгосрочные факты, извлечённые из этой сессии (сущности/предпочтения/дела); опирайтесь на них при "
        "ответе:",
    },
    "todo_empty_hint": {
        "zh-CN": "需要多步完成的任务（三步以上、跨多个工具/文件）可先用 todo_write 拆成条目，边做边用 todo_update "
        "勾选——进度会显示在网页端会话面板，用户也能看到。简单对话不要建清单。",
        "zh-TW": "需要多步完成的任務（三步以上、跨多個工具/檔案）可先用 todo_write 拆成條目，邊做邊用 todo_update "
        "勾選——進度會顯示在網頁端會話面板，用戶也能看到。簡單對話不要建清單。",
        "en": "For multi-step tasks (3+ steps, spanning several tools/files), break them into items with todo_write "
        "first and tick them off with todo_update as you go — progress shows in the dashboard session panel, so "
        "the user can follow along. Do not create lists for simple chat.",
        "ja": "複数ステップのタスク（3 ステップ以上、複数のツール/ファイルにまたがる）はまず todo_write "
        "で項目に分解し、進めながら todo_update "
        "でチェックしてください——進捗はダッシュボードのセッションパネルに表示されます。"
        "単純な会話ではリストを作らないでください。",
        "ru": "Для многошаговых задач (3+ шага, несколько инструментов/файлов) сначала разбейте их на пункты через "
        "todo_write и отмечайте через todo_update по ходу — прогресс виден в панели сессий дашборда. Для "
        "простого чата список не создавайте.",
    },
    "todo_system_note": {
        "zh-CN": "本会话当前 TODO 清单（[ ]待办 [~]进行中 [x]已完成）。执行多步任务时用 todo_write/todo_update 维护："
        "开始前拆条，推进时随做随勾，仅一项处于进行中：",
        "zh-TW": "本會話當前 TODO 清單（[ ]待辦 [~]進行中 [x]已完成）。執行多步任務時用 todo_write/todo_update 維護："
        "開始前拆條，推進時隨做隨勾，僅一項處於進行中：",
        "en": "Current session TODO list ([ ] pending, [~] in progress, [x] done). For multi-step tasks maintain it "
        "with todo_write/todo_update: break into items before starting, update as you go, keep exactly one in "
        "progress:",
        "ja": "このセッションの現在のTODOリスト（[ ]未着手 [~]進行中 [x]完了）。複数ステップのタスクでは "
        "todo_write/todo_update で管理：着手前に分解し、進めながら更新、進行中は1項目のみ：",
        "ru": "Текущий список TODO сессии ([ ] ожидает, [~] в работе, [x] готово). Для многошаговых задач ведите его "
        "через todo_write/todo_update: разбивайте перед началом, обновляйте по ходу, держите в работе только "
        "один пункт:",
    },
    "profile_header": {
        "zh-CN": "以下是当前用户的长期画像（跨会话汇总的特点/偏好/事实），回答时参考：",
        "zh-TW": "以下是目前使用者的長期畫像（跨會話彙總的特點/偏好/事實），回答時參考：",
        "en": "Long-term profile of the current user (cross-session traits/preferences/facts); use it when answering:",
        "ja": "現在のユーザーの長期プロファイル（セッション横断的な特徴/嗜好/事実）です。回答時に参照してください：",
        "ru": "Долгосрочный профиль текущего пользователя (черты/предпочтения/факты по всем сессиям); учитывайте его "
        "при ответе:",
    },
    "profile_distill_prompt": {
        "zh-CN": "下面是关于同一位用户的散落记录（会话事实与长期记忆）。把它们归纳为稳定的用户画像：输出 <traits> 与 "
        "<preferences> 两段，每段逐行列一条简洁结论（去掉 ENTITY|/PREFERENCE| 等前缀，合并重复信息，"
        "不新增记录里没有的结论）。使用与记录相同的语言，不要开场白。没有可归纳的就输出两个空段。",
        "zh-TW": "下面是關於同一位使用者的散落記錄（會話事實與長期記憶）。把它們歸納為穩定的使用者畫像：輸出 <traits> "
        "與 <preferences> 兩段，每段逐行列一條簡潔結論（去掉 ENTITY|/PREFERENCE| 等前綴，合併重複資訊，"
        "不新增記錄裡沒有的結論）。使用與記錄相同的語言，不要開場白。沒有可歸納的就輸出兩個空段。",
        "en": "The records below are scattered notes about the same user (session facts and long-term memories). "
        "Distill them into a stable user profile: output <traits> and <preferences> sections, one concise line "
        "per item (strip ENTITY|/PREFERENCE| prefixes, merge duplicates, do not invent conclusions not present "
        "in the records). Use the same language as the records, no preamble. Output two empty sections if "
        "nothing can be distilled.",
        "ja": "以下は同じユーザーに関する散在する記録（セッション事実と長期記憶）です。"
        "これらを安定したユーザープロファイルにまとめてください：<traits> と <preferences> の 2 "
        "セクションを出力し、各項目を 1 行の簡潔な結論として並べてください（ENTITY|/PREFERENCE| "
        "などの接頭辞を外し、重複を統合し、記録にない結論を捏造しない）。記録と同じ言語で、前置きは不要です。"
        "まとめるものがなければ両セクションを空にしてください。",
        "ru": "Ниже — разрозненные записи об одном пользователе (факты сессий и долгосрочная память). Сведите их в "
        "устойчивый профиль: выведите секции <traits> и <preferences>, по одному краткому пункту на строку "
        "(уберите префиксы ENTITY|/PREFERENCE|, объедините дубликаты, не выдумывайте выводы, которых нет в "
        "записях). Пишите на том же языке, что и записи, без вступления. Если сводить нечего — выведите две "
        "пустые секции.",
    },
    "profile_section_traits": {
        "zh-CN": "[画像·特点]",
        "zh-TW": "[畫像·特點]",
        "en": "[Profile·Traits]",
        "ja": "[プロファイル·特徴]",
        "ru": "[Профиль·Черты]",
    },
    "profile_section_preferences": {
        "zh-CN": "[画像·偏好]",
        "zh-TW": "[畫像·偏好]",
        "en": "[Profile·Preferences]",
        "ja": "[プロファイル·嗜好]",
        "ru": "[Профиль·Предпочтения]",
    },
    "profile_section_facts": {
        "zh-CN": "[画像·事实]",
        "zh-TW": "[畫像·事實]",
        "en": "[Profile·Facts]",
        "ja": "[プロファイル·事実]",
        "ru": "[Профиль·Факты]",
    },
    "handover_system": {
        "zh-CN": "主智能体已把对话窗口让渡给你。从此刻起由你直接回复本会话的用户消息，全程以下述角色/场景设定行事："
        "\n{setup}",
        "zh-TW": "主智能體已把對話視窗讓渡給你。從此刻起由你直接回覆本會話的使用者訊息，全程以下述角色/場景設定行事："
        "\n{setup}",
        "en": "The main agent has handed this conversation window to you. From now on you reply to the user's messages "
        "directly, acting entirely as the following role/scene setup:\n{setup}",
        "ja": "メインエージェントはこの会話ウィンドウをあなたに譲渡しました。"
        "以降はあなたがユーザーのメッセージに直接返信し、以下のロール/シーン設定に従って振る舞ってください："
        "\n{setup}",
        "ru": "Основной агент передал это окно диалога вам. Отныне вы сами отвечаете на сообщения пользователя и "
        "полностью следуете заданной роли/сценарию:\n{setup}",
    },
    "handover_system_rules": {
        "zh-CN": "\n收场规则（只有两种情况）：用户明确要求结束，或剧情到达自然终点。收场做法："
        "先给一句角色口吻的告别语，然后在回复的最后一行单独输出 [[交还]]。除此之外的任何回复都绝不出现 [[交还]"
        "]；拿不准要不要收场时，就不要收场，继续扮演。你没有工具，不要宣称执行了任何现实操作；"
        "不要提及自己是被让渡的智能体。",
        "zh-TW": "\n收場規則（只有兩種情況）：使用者明確要求結束，或劇情到達自然終點。收場做法："
        "先給一句角色口吻的告別語，然後在回覆的最後一行單獨輸出 [[交還]]。除此之外的任何回覆都絕不出現 [[交還]"
        "]；拿不準要不要收場時，就不要收場，繼續扮演。你沒有工具，不要宣稱執行了任何現實操作；"
        "不要提及自己是被讓渡的智能體。",
        "en": "\nEnding rule (only two cases): the user explicitly asks to end, or the scene reaches its natural "
        "conclusion. How to end: give one farewell line in character, then output [[HANDOVER-END]] alone on the "
        "LAST line of that reply. Never output it anywhere else; when unsure, do NOT end — keep playing the role."
        " You have no tools, so never claim real-world actions; never mention being a stand-in.",
        "ja": "\n終了ルール（2つの場合のみ）：ユーザーが明確に終了を求めたとき、または物語が自然な結末に達したとき。"
        "終了方法：まずロールとして別れの一言を述べ、返信の最終行に [[HANDOVER-END]] を単独で出力する。"
        "それ以外の出力には絶対に含めない。判断に迷うときは終了せず演を続ける。"
        "ツールは使えないので現実の操作をしたと述べず、代替エージェントであることに触れない。",
        "ru": "\nПравило завершения (только два случая): пользователь явно просит закончить, либо сцена достигла "
        "естественного финала. Как завершить: одна прощальная фраза от лица роли, затем [[HANDOVER-END]] "
        "отдельной строкой В КОНЦЕ этого ответа. Больше нигде его не выводите; сомневаетесь — не завершайте, "
        "продолжайте играть. У вас нет инструментов, не заявляйте о реальных действиях; не упоминайте, что вы "
        "замена.",
    },
    "user_memory_header": {
        "zh-CN": "〔关于当前用户的跨会话记忆〕以下是你与 TA 在所有会话中积累的记忆（含其他群/私聊），"
        "只在相关且自然时使用，不要刻意罗列：",
        "zh-TW": "〔關於當前使用者的跨會話記憶〕以下是你與 TA 在所有會話中累積的記憶（含其他群/私聊），"
        "只在相關且自然時使用，不要刻意羅列：",
        "en": "[Cross-session memories about the current user] Accumulated across ALL chats you have with them (other "
        "groups included). Use only when relevant and natural; never enumerate them unprompted:",
        "ja": "〔現在のユーザーに関するセッション横断の記憶〕他のグループ/DMを含むすべての会話で蓄積したもの。"
        "関連するときだけ自然に使いい、むやみに列挙しないでください：",
        "ru": "〔Межсессионые воспоминания о текущем пользователе〕 Накоплены во ВСЕХ чатах с ним (включая другие "
        "группы). Используйте только уместно и естественно, не перечисляйте без нужды:",
    },
    "handover_context_note": {
        "zh-CN": "以下背景帮你入戏（谁在场、刚聊到哪），仅供定向——不要回应这些让渡前的旧话题，"
        "等用户按你的角色设定开口：",
        "zh-TW": "以下背景幫你入戲（誰在場、剛聊到哪），僅供定向——不要回應這些讓渡前的舊話題，"
        "等使用者按你的角色設定開口：",
        "en": "Background to help you get into character (who is present, where the chat left off) — for orientation "
        "only; do NOT respond to these pre-handover topics, wait for the user to address your role:",
        "ja": "以下の背景は入り込むための参考です（誰がいるか、どこまで話したか）。"
        "定向専用——譲渡前の古い話題には反応せず、ユーザーがロール設定に向けて話しかけるのを待ってください：",
        "ru": "Этот фон поможет вам войти в роль (кто присутствует, на чём остановились) — только для ориентации; НЕ "
        "отвечайте на эти темы до передачи, ждите, когда пользователь обратится к вашей роли:",
    },
}
