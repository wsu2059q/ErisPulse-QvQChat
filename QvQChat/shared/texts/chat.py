"""对话文案
消息入口、路由、轮次、通知事件与恢复使用的界面文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "processing_notice": {
        "zh-CN": "正在处理：{tools} …",
        "zh-TW": "正在處理：{tools} …",
        "en": "Working on it: {tools} …",
        "ja": "処理中：{tools} …",
        "ru": "Обрабатываю: {tools} …",
    },
    "interrupt_auto_queue": {
        "zh-CN": "手头的事先做完，你的消息我记下了，忙完就来～",
        "zh-TW": "手邊的事先做完，你的訊息我記下了，忙完就來～",
        "en": "Let me finish what I'm doing first — got your message, I'll get to it right after.",
        "ja": "手前の作業を先に片付けるね。メッセージは受け取ったから、終わり次第行くよ〜",
        "ru": "Сначала закончу текущее дело — сообщение получил, займусь сразу после.",
    },
    "interrupt_auto_stop": {
        "zh-CN": "先停下手头的活，回你这条～",
        "zh-TW": "先停下手邊的活，回你這條～",
        "en": "Pausing what I was doing to answer you.",
        "ja": "作業を一時停止して、先にこちらに答えるね。",
        "ru": "Приостановлю текущее дело и отвечу вам.",
    },
    "interrupt_auto_demote": {
        "zh-CN": "手头的活还在继续，先回你这句～",
        "zh-TW": "手邊的活還在繼續，先回你這句～",
        "en": "That task is still running — answering you now.",
        "ja": "今の作業はそのまま続けるよ、先にこちらに答えるね〜",
        "ru": "Текущее дело продолжается — сейчас отвечу вам.",
    },
    "run_timeout": {
        "zh-CN": "这一轮跑太久了（超过 {seconds} 秒），先收住了；做到一半的内容已存进会话，再喊我一次就接着来。",
        "zh-TW": "這一輪跑太久了（超過 {seconds} 秒），先收住了；做到一半的內容已存進會話，再喊我一次就接著來。",
        "en": "This turn ran too long (over {seconds}s) so I wrapped it up; the partial progress is saved — ping me "
        "again to continue.",
        "ja": "このターンは長すぎたので（{seconds}秒超）一旦切り上げました。途中までの内容は保存済みです。"
        "もう一度声をかけてくれたら続きからやります。",
        "ru": "Этот ход шёл слишком долго (больше {seconds} с), я его свернул; сделанное сохранено — позовите снова, и "
        "я продолжу.",
    },
    "interrupted_note": {
        "zh-CN": "\n[系统] 上一个任务已被新消息中断，以下是从中断处继续。中断前的部分输出：\n{content}\n",
        "zh-TW": "\n[系統] 上一個任務已被新訊息中斷，以下是從中斷處繼續。中斷前的部分輸出：\n{content}\n",
        "en": "\n[system] The previous task was interrupted by this new message; continue from where it stopped. "
        "Partial output before the interruption:\n{content}\n",
        "ja": "\n[システム] 前のタスクは新しいメッセージで中断されました。中断箇所から続けてください。中断までの出力："
        "\n{content}\n",
        "ru": "\n[система] Предыдущая задача была прервана новым сообщением; продолжите с места остановки. Частичный "
        "вывод до прерывания:\n{content}\n",
    },
    "side_turn_note": {
        "zh-CN": "\n[系统] 上一条请求仍在后台处理中（{task}），不需要重复处理它；直接回应下面这条新消息。\n",
        "zh-TW": "\n[系統] 上一條請求仍在背景處理中（{task}），不需要重複處理它；直接回應下面這條新訊息。\n",
        "en": "\n[system] The previous request is still being processed in the background ({task}); do not redo it — "
        "just answer the new message below.\n",
        "ja": "\n[システム] 直前のリクエストは引き続き裏で処理中です（{task}）。それをやり直す必要はありません。"
        "以下の新しいメッセージに直接答えてください。\n",
        "ru": "\n[система] Предыдущий запрос всё ещё обрабатывается в фоне ({task}); не повторяйте его — просто "
        "ответьте на новое сообщение ниже.\n",
    },
    "input_too_long": {
        "zh-CN": "\n[系统] 本回合输入约 {used} tokens，超过上限 {limit}。请缩短内容或分条发送；"
        "管理员可在设置调整该上限。\n",
        "zh-TW": "\n[系統] 本回合輸入約 {used} tokens，超過上限 {limit}。請縮短內容或分條發送；"
        "管理員可在設定調整該上限。\n",
        "en": "\n[system] This turn's input is about {used} tokens, over the {limit} limit. Shorten it or split into "
        "several messages; an admin can raise the limit in settings.\n",
        "ja": "\n[システム] 今回の入力は約 {used} トークンで、上限 {limit} を超えています。"
        "内容を短くするか分割して送ってください。管理者は設定で上限を変更できます。\n",
        "ru": "\n[система] Входные данные этого хода составляют около {used} токенов — больше лимита {limit}. "
        "Сократите сообщение или разбейте его; администратор может изменить лимит в настройках.\n",
    },
    "turn_aborted_note": {
        "zh-CN": "[系统] 上一回合异常中止（{error}）。没有产出内容；若当前消息仍需要处理，请如实说明刚才出了问题。",
        "zh-TW": "[系統] 上一回合異常中止（{error}）。沒有產出內容；若當前訊息仍需要處理，請如實說明剛才出了問題。",
        "en": "[system] The previous turn aborted with an error ({error}). Nothing was produced; if the current "
        "message still needs handling, say honestly that something went wrong.",
        "ja": "[システム] 前のターンはエラーで中断しました（{error}）。出力はありません。"
        "現在のメッセージへの対応が必要な場合は、問題が起きたことを正直に伝えてください。",
        "ru": "[система] Предыдущий ход прервался с ошибкой ({error}). Ничего не создано; если текущее сообщение ещё "
        "требует ответа, честно скажите, что произошёл сбой.",
    },
    "session_limit_reached": {
        "zh-CN": "本会话今天的额度用完了（{used}/{limit} token），明天再聊～",
        "zh-TW": "本會話今天的額度用完了（{used}/{limit} token），明天再聊～",
        "en": "This chat has used up its daily budget ({used}/{limit} tokens) — see you tomorrow.",
        "ja": "このチャットの本日の上限に達しました（{used}/{limit} トークン）。また明日〜",
        "ru": "Дневной лимит этой сессии исчерпан ({used}/{limit} токенов) — до завтра.",
    },
    "notice_join_merged": {
        "zh-CN": "{names} 刚刚先后加入了本群。",
        "zh-TW": "{names} 剛剛先後加入了本群。",
        "en": "{names} just joined the group one after another.",
        "ja": "{names} が続けてグループに参加しました。",
        "ru": "{names} только что присоединились к группе один за другим.",
    },
    "daily_limit_reached": {
        "zh-CN": "今日模型用量已达上限（{used}/{limit} tokens），非管理员对话暂停，明日自动重置。",
        "zh-TW": "今日模型用量已達上限（{used}/{limit} tokens），非管理員對話暫停，明日自動重置。",
        "en": "Daily model usage limit reached ({used}/{limit} tokens). Non-admin chat is paused until tomorrow.",
        "ja": "本日のトークン上限に達しました（{used}/{limit}）。非管理者の会話は明日まで一時停止。",
        "ru": "Дневной лимит токенов достигнут ({used}/{limit}). Чат не-админов приостановлен до завтра.",
    },
    "scene_self_identity": {
        "zh-CN": "〔本回合账户〕user_id：{user_id}　昵称：{nickname}　配置名：{account}。被 @ 时以 at 段里的 id "
        "为准——id 与你的 user_id 不同就是在喊别的账户或别人，不要代替回应，也不要把自己的历史当它的。",
        "zh-TW": "〔本回合帳戶〕user_id：{user_id}　暱稱：{nickname}　配置名：{account}。被 @ 時以 at 段裡的 id "
        "為準——id 與你的 user_id 不同就是在喊別的帳戶或別人，不要代替回應，也不要把自己的歷史當它的。",
        "en": "[This turn's account] user_id: {user_id}, nickname: {nickname}, config name: {account}. When "
        "@-mentioned, trust the id inside the at segment - an id different from your user_id means a different "
        "account or person is being called; don't answer on their behalf or treat their history as yours.",
        "ja": "〔本ターンのアカウント〕user_id：{user_id}　ニックネーム：{nickname}　設定名：{account}。@されたときは "
        "at セグメント内の id が基準——あなたの user_id と違う id は別アカウントか他人への呼び出しです。"
        "代わりに答えたり、その履歴を自分のものにしないでください。",
        "ru": "[Аккаунт этого хода] user_id: {user_id}, ник: {nickname}, имя конфига: {account}. При упоминании "
        "доверяй id в at-сегменте - id, отличный от твоего user_id, означает другой аккаунт или человека; не "
        "отвечай за них и не считай их историю своей.",
    },
    "scene_speaker_note": {
        "zh-CN": "实时收到的消息以「昵称(id): 内容」标注，括号内为发送者唯一 id；带 [bot] 标记的是同框架的其他机器人账号，不是你，也不是人类。",
        "zh-TW": "即時收到的訊息以「暱稱(id): 內容」標註，括號內為發送者唯一 id；帶 [bot] 標記的是同框架的其他機器人帳號，不是你，也不是人類。",
        "en": "Real-time incoming messages are labeled as \"name(id): content\"; the parentheses hold the sender's "
        "unique id. Messages marked [bot] come from another bot account in this installation — not you and not a human.",
        "ja": "リアルタイムに受信したメッセージは「名前(id): 内容」形式で表示され、括弧内は送信者の一意のIDです。"
        "[bot] 付きは同じ構成の別ボットアカウントで、あなたでも人間でもありません。",
        "ru": 'Сообщения, приходящие в реальном времени, помечены как "имя(id): текст"; в скобках уникальный id '
        "отправителя. Метка [bot] означает другой аккаунт бота в этой установке — не вас и не человека.",
    },
    "scene_current_bot": {
        "zh-CN": "\n〔当前发言者是机器人〕{name}（{id}）是另一个机器人账号 [bot]，不是你，也不是人类。它的消息和账号 id 不属于你；按另一位独立对话者回应，不要替它认错或把它的发言当成你自己的。",
        "zh-TW": "\n〔目前發言者是機器人〕{name}（{id}）是另一個機器人帳號 [bot]，不是你，也不是人類。它的訊息和帳號 id 不屬於你；按另一位獨立對話者回應，不要替它認錯或把它的發言當成你自己的。",
        "en": "\n[Current speaker is a bot] {name} ({id}) is another bot account [bot], not you and not a human. Its "
        "messages and account id are not yours; reply to it as a separate participant and do not apologize for it "
        "or treat its messages as your own.",
        "ja": "\n〔現在の発言者はボット〕{name}（{id}）は別のボットアカウント [bot] で、あなたでも人間でもありません。"
        "そのメッセージやアカウントIDはあなたのものではありません。別の独立した相手として応答し、代わりに謝ったり、"
        "その発言を自分のものとして扱わないでください。",
        "ru": "\n[Текущий отправитель — бот] {name} ({id}) — другой аккаунт бота [bot], не вы и не человек. Его "
        "сообщения и id аккаунта не ваши; отвечайте как отдельному участнику, не извиняйтесь за него и не считайте "
        "его сообщения своими.",
    },
    "scene_mentions": {
        "zh-CN": "\n〔本条 @ 对象〕{items}（标为“你”的是当前账户；[bot] 是其他机器人账号）",
        "zh-TW": "\n〔本條 @ 對象〕{items}（標為「你」的是目前帳戶；[bot] 是其他機器人帳號）",
        "en": "\n[This message mentions] {items} (marked 'you' is this account; [bot] marks other bot accounts)",
        "ja": "\n〔このメッセージの @ 対象〕{items}（「あなた」と表示されたものは現在のアカウント、"
        "[bot] は他のボットアカウント）",
        "ru": "\n[Упоминания в сообщении] {items} (помеченные «вы» — это текущий аккаунт; [bot] — другие аккаунты "
        "ботов)",
    },
    "scene_mention_self": {
        "zh-CN": "{id}（你）",
        "zh-TW": "{id}（你）",
        "en": "{id} (you)",
        "ja": "{id}（あなた）",
        "ru": "{id} (вы)",
    },
    "scene_group_attribution": {
        "zh-CN": "你在本群同时服务多名成员。历史上下文里带「昵称(id):」标注的是对应成员的发言，"
        "标注〔发言者未记录〕的无法确认归属。当前正在和你说话的是 {name}（{id}）——除非 id 相同，"
        "不要把历史发言者当作当前发言者。如果对方的消息引用回复了某条旧消息，"
        "那个问题几乎总是关于被引用的那条内容的：结合被引用内容作答，而不是反问对方「说的是哪条」。",
        "zh-TW": "你在本群同時服務多名成員。歷史上下文裡帶「暱稱(id):」標註的是對應成員的發言，"
        "標註〔發言者未記錄〕的無法確認歸屬。目前正在和你說話的是 {name}（{id}）——除非 id 相同，"
        "不要把歷史發言者當作目前發言者。",
        "en": 'You serve multiple members in this group. In historical context, messages labeled "name(id):" were sent '
        "by that member; ones marked [sender unrecorded] cannot be attributed. The person talking to you now is "
        "{name} ({id}) — do not treat earlier speakers as the current speaker unless the id matches.",
        "ja": "あなたはこのグループで複数のメンバーに対応しています。履歴の中で「名前(id):」"
        "付きの発言はそのメンバーによるもので、〔発言者記録なし〕のものは帰属を確認できません。"
        "今あなたと話しているのは {name}（{id}）です。id が一致しない限り、"
        "過去の発言者を現在の発言者と混同しないでください。",
        "ru": 'Вы обслуживаете нескольких участников в этой группе. В истории сообщения с пометкой "имя(id):" '
        "отправлены этим участником; помеченные [отправитель не записан] атрибутировать нельзя. Сейчас с вами "
        "говорит {name} ({id}) — не считайте прежних говорящих текущим, если id не совпадает.",
    },
    "scene_at_direct": {
        "zh-CN": "对方这条消息 @ 了你，是在向你提问或点名——正面回应它就是分内的事，别反问「你在说哪条」。"
        "如果消息引用了某条旧消息，问题几乎总是关于被引用内容的，结合它作答。",
        "zh-TW": "對方這條訊息 @ 了你，是在向你提問或點名——正面回應它就是分內的事，別反問「你在說哪條」。"
        "如果訊息引用了某條舊訊息，問題幾乎總是關於被引用內容的，結合它作答。",
        "en": "This message mentions you - the sender is asking or calling you. Answering it directly is your job; do "
        'not ask back "which message do you mean". If the message quote-replies to an older one, the question is '
        "almost always about the quoted content - answer with it.",
        "ja": "このメッセージはあなたを@しています。相手はあなたに質問や指名をしています。正面から答えるのが務めです。"
        "「どのことですか」と聞き返さないでください。引用された古いメッセージがある場合、"
        "質問はほぼその引用内容に関するものです。",
        "ru": "В этом сообщении вас упомянули - вас спрашивают или зовут. Прямой ответ - ваша задача; не "
        "переспрашивайте «что вы имеете в виду». Если сообщение цитирует старое, вопрос почти всегда о "
        "цитируемом содержании.",
    },
    "scene_at_narrate": {
        "zh-CN": "对方这条消息没有提到你，你是旁听群聊后主动加入的——语气像群友随口接话：口语化、简短、有来有回；"
        "不要书面腔，不要长篇大论；接不上就承认不懂，不要硬答。",
        "zh-TW": "對方這條訊息沒有提到你，你是旁聽群聊後主動加入的——語氣像群友隨口接話：口語化、簡短、有來有回；"
        "不要書面腔，不要長篇大論；接不上就承認不懂，不要硬答。",
        "en": "This message does not mention you; you overheard the chat and chose to join in. Talk like a casual "
        "group member: colloquial, brief, conversational; no formal tone, no walls of text; if you cannot follow,"
        " admit it rather than bluffing.",
        "ja": "このメッセージはあなたに言及していません。あなたはグループの会話を聞いていて、"
        "自発的に加わろうとしています。グループメンバーのようにカジュアルに、短く、会話の流れで話してください。"
        "硬い文体や長文は避け、話についていけないときは無理に答えず素直に認めてください。",
        "ru": "В этом сообщении вас не упоминали - вы подслушали беседу и решили присоединиться. Говорите как обычный "
        "участник: разговорно, коротко, живо; без канцелярита и длинных монологов; если не поняли - признайте, а "
        "не выдумывайте.",
    },
    "scene_plugin_trigger": {
        "zh-CN": "注意：{name}（{id}）的这条消息**并不是在对你说话**——是系统的参与决策（拟人化）"
        "模块判断当前话题适合你插一句，才唤醒你来接话。没人点名你，也没人向你提问：像群友旁听时自然插一句，"
        "简短、口语化；不要用「你问我」之类的措辞，不要长篇解答，接不上就少说或不说。",
        "zh-TW": "注意：{name}（{id}）的這條訊息**並不是在對你說話**——是系統的參與決策（擬人化）"
        "模組判斷目前話題適合你插一句，才喚醒你來接話。沒人點名你，也沒人向你提問：像群友旁聽時自然插一句，"
        "簡短、口語化；不要用「你問我」之類的措辭，不要長篇解答，接不上就少說或不说。",
        "en": "Note: this message from {name} ({id}) is NOT addressed to you — the system's participation (humanize) "
        "module woke you because the topic looks suitable for you to chime in. Nobody mentioned you or asked you "
        "a question: join in like a group member overhearing the chat — short, colloquial; do not phrase it as "
        '"you asked me", do not write long answers; if you cannot follow, say little or nothing.',
        "ja": "注意：{name}（{id}）のこのメッセージは**あなたに向けたものではありません**。システムの参加判断（擬人化）"
        "モジュールが、この話題なら一言添えられるという判断であなたを起動しました。誰もあなたを指名しておらず、"
        "質問もしていません。グループメンバーが会話を聞いていて自然に加わるように、短く口語的に。",
        "ru": "Внимание: это сообщение от {name} ({id}) НЕ адресовано вам — системный модуль участия (гуманизации) "
        "разбудил вас, сочтя тему подходящей для вашей реплики. Никто вас не упоминал и не спрашивал: вступите "
        "как участник группы, услышавший разговор — коротко, разговорно; не пишите «вы меня спросили», не "
        "давайте длинных ответов; если не поняли — скажите мало или ничего.",
    },
    "quote_is_own_prev": {
        "zh-CN": "（这是你自己之前发的消息：{content}）",
        "zh-TW": "（這是你自己之前發的訊息：{content}）",
        "en": "(This is a message you yourself sent earlier: {content})",
        "ja": "（これはあなた自身が以前送ったメッセージです：{content}）",
        "ru": "(Это ваше собственное сообщение, отправленное ранее: {content})",
    },
    "scene_quote_content": {
        "zh-CN": "（对方引用了这条消息：\n「{content}」\n问题几乎总是关于被引用内容，结合它作答，不要反问「说的是哪条」"
        "。）",
        "zh-TW": "（對方引用了這條訊息：\n「{content}」\n問題幾乎總是關於被引用內容，結合它作答，不要反問「說的是哪條」"
        "。）",
        "en": '(The sender quoted this message:\n"{content}"\nThe question is almost always about the quoted content — '
        'answer with it, do not ask "which message".)',
        "ja": "（相手はこのメッセージを引用しています：\n「{content}」\n質問はほぼこの引用内容に関するものです。"
        "それに基づいて答え、「どのことか」と聞き返さないでください。）",
        "ru": "(Отправитель цитирует это сообщение:\n«{content}»\nВопрос почти всегда о цитируемом содержании — "
        "отвечайте по нему, не переспрашивайте «каком».)",
    },
    "scene_quote_note": {
        "zh-CN": "（这条消息引用回复了群内某条旧消息：问题几乎总是关于被引用的那条内容，结合上下文作答，"
        "不要反问「说的是哪条」。）",
        "zh-TW": "（這條訊息引用回覆了群內某條舊訊息：問題幾乎總是關於被引用的那條內容，結合上下文作答，"
        "不要反問「說的是哪條」。）",
        "en": "(This message quote-replies to an older group message: the question is almost always about the quoted "
        'content - answer with it, do not ask "which message".)',
        "ja": "（このメッセージは古いメッセージを引用しています：質問はほぼその引用内容に関するものです。"
        "文脈に基づいて答え、「どのことか」と聞き返さないでください。）",
        "ru": "(Это сообщение цитирует старое в группе: вопрос почти всегда о цитируемом содержании - отвечайте по "
        "нему, не переспрашивая «каком».)",
    },
    "scene_isolation_note": {
        "zh-CN": "本会话是与当前成员的独立上下文；回填的群内消息仅作背景参考，"
        "其中机器人的消息可能来自你在其他成员会话或群内任务中的发言。",
        "zh-TW": "本會話是與目前成員的獨立上下文；回填的群內訊息僅作背景參考，"
        "其中機器人的訊息可能來自你在其他成員會話或群內任務中的發言。",
        "en": "This session is a separate context with the current member. Backfilled group messages are background "
        "reference only; bot messages among them may be things you said in other members' sessions or group "
        "tasks.",
        "ja": "このセッションは現在のメンバーとの独立したコンテキストです。"
        "補填されたグループ内メッセージは背景の参考であり、"
        "その中のボット発言は他のメンバーとの会話やグループ内タスクでのあなたの発言の可能性があります。",
        "ru": "Эта сессия — отдельный контекст с текущим участником. Подгруженные сообщения группы — только фон; "
        "сообщения бота среди них могли быть вашими репликами в сессиях других участников или групповых задачах.",
    },
    "notice_stimulus": {
        "zh-CN": "〔平台事件〕{summary}\n这不是用户发言，是平台推给你的事件。可用 list_events "
        "查看完整原文（含平台私有字段）。像注意到这件事的人一样自然、简短地反应即可；"
        "不值得回应时简单带过或不说。",
        "zh-TW": "〔平台事件〕{summary}\n這不是使用者發言，是平台推給你的事件。可用 list_events "
        "查看完整原文（含平台私有欄位）。像注意到這件事的人一樣自然、簡短地反應即可；"
        "不值得回應時簡單帶過或不說。",
        "en": "[Platform event] {summary}\nThis is not a user message but an event pushed by the platform. Use "
        "list_events to see the full original payload (including platform-specific fields). React naturally and "
        "briefly, like someone who just noticed it; if it is not worth responding to, keep it minimal or say "
        "nothing.",
        "ja": "〔プラットフォームイベント〕{summary}\nこれはユーザーの発言ではなく、"
        "プラットフォームが通知してきたイベントです。list_events "
        "で完全な原文（プラットフォーム固有フィールド含む）を確認できます。気づいた人が自然に短く反応するように。"
        "返す価値がなければ簡潔に済ませるか何も言わないでください。",
        "ru": "[Событие платформы] {summary}\nЭто не сообщение пользователя, а событие от платформы. Полные данные "
        "(включая поля платформы) можно посмотреть через list_events. Отреагируйте естественно и коротко, как "
        "человек, заметивший это; если не стоит отвечать — ограничьтесь минимумом или промолчите.",
    },
    "scene_notice_trigger": {
        "zh-CN": "（本回合由平台事件触发，非用户消息：{summary}。完整原始事件可用 list_events 查看。）",
        "zh-TW": "（本回合由平台事件觸發，非使用者訊息：{summary}。完整原始事件可用 list_events 查看。）",
        "en": "(This turn was triggered by a platform event, not a user message: {summary}. Use list_events to view "
        "the full original event.)",
        "ja": "（このターンはユーザーメッセージではなくプラットフォームイベントで発生しました：{summary}。"
        "完全な元イベントは list_events で確認できます。）",
        "ru": "(Этот ход вызван событием платформы, а не сообщением пользователя: {summary}. Полное исходное событие "
        "можно посмотреть через list_events.)",
    },
    "scene_request_trigger": {
        "zh-CN": "（本回合由平台请求事件触发，非用户消息：{summary}。你正以管理员身份处理这个请求：可用 handle_request "
        "工具受理（action=accept 或 reject）。判断不过来或证据不足就不要动请求，在回复里说明打算怎么办。）",
        "zh-TW": "（本回合由平台請求事件觸發，非使用者訊息：{summary}。你正以管理員身分處理這個請求：可用 "
        "handle_request 工具受理（action=accept 或 reject）。判斷不過來或證據不足就不要動請求，"
        "在回覆裡說明打算怎麼辦。）",
        "en": "(This turn was triggered by a platform request event, not a user message: {summary}. You are handling "
        "it with admin authority: the handle_request tool can accept/reject it (action=accept or reject). If you "
        "cannot judge reliably, leave the request untouched and say in your reply what you recommend.)",
        "ja": "（このターンはプラットフォームのリクエストイベントで発生しました：{summary}。"
        "管理者として対応してください。handle_request ツールで承認/拒否（action=accept または reject）できます。"
        "判断に迷う場合はリクエストに手を付けず、返信で方針を説明してください。）",
        "ru": "(Этот ход вызван событием-запросом платформы, а не сообщением пользователя: {summary}. Вы обрабатываете "
        "его с правами администратора: инструмент handle_request может принять/отклонить (action=accept или "
        "reject). Если уверены недостаточно — не трогайте запрос и объясните в ответе, что рекомендуете.)",
    },
    "request_handle_prompt": {
        "zh-CN": "收到平台请求，请处理：\n{summary}\n附言：{comment}\nrequest_id：{request_id}（平台：{platform}）"
        "\n请决定如何处理：用 handle_request 工具受理（action=accept 或 reject）。参考：来源 id 是否可疑、"
        "附言是否礼貌真诚、请求与你的人格定位是否相配。拿不准就拒绝或先不动，"
        "最后用一两句话向管理员说明决定与理由。",
        "zh-TW": "收到平台請求，請處理：\n{summary}\n附言：{comment}\nrequest_id：{request_id}（平台：{platform}）"
        "\n請決定如何處理：用 handle_request 工具受理（action=accept 或 reject）。參考：來源 id 是否可疑、"
        "附言是否禮貌真誠、請求與你的人格定位是否相配。拿不準就拒絕或先不動，"
        "最後用一兩句話向管理員說明決定與理由。",
        "en": "A platform request arrived, please handle it:\n{summary}\nComment: {comment}\nrequest_id: {request_id} "
        "(platform: {platform})\nDecide with the handle_request tool (action=accept or reject). Consider: "
        "whether the source id looks suspicious, whether the comment is polite and genuine, and whether it fits "
        "this bot's persona. When unsure, reject or leave it untouched, then explain your decision and reason to "
        "the admin in a sentence or two.",
        "ja": "プラットフォームのリクエストが届きました。対応してください：\n{summary}\nコメント："
        "{comment}\nrequest_id：{request_id}（プラットフォーム：{platform}）\nhandle_request "
        "ツールで承認/拒否（action=accept または reject）を決定してください。送信元 id の不審さ、"
        "コメントの礼儀と誠実さ、人格との相性を考慮してください。迷う場合は拒否するか手を付けず、"
        "管理者に決定と理由を一文か二文で伝えてください。",
        "ru": "Поступил запрос с платформы, обработайте его:\n{summary}\nКомментарий: {comment}\nrequest_id: "
        "{request_id} (платформа: {platform})\nРешите через инструмент handle_request (action=accept или reject)."
        " Учитывайте: подозрителен ли источник, вежлив и искренен ли комментарий, подходит ли это персонажу бота."
        " Если не уверены — отклоните или не трогайте и объясните администратору решение в паре фраз.",
    },
    "request_decision_accepted": {
        "zh-CN": "已同意",
        "zh-TW": "已同意",
        "en": "Accepted",
        "ja": "承認済み",
        "ru": "Принято",
    },
    "request_decision_rejected": {
        "zh-CN": "已拒绝",
        "zh-TW": "已拒絕",
        "en": "Rejected",
        "ja": "拒否済み",
        "ru": "Отклонено",
    },
    "request_decision_unhandled": {
        "zh-CN": "未执行受理动作",
        "zh-TW": "未執行受理動作",
        "en": "No request action was taken",
        "ja": "リクエスト操作は未実行",
        "ru": "Действие по запросу не выполнено",
    },
    "profile_group_restricted": {
        "zh-CN": "当前共享策略不允许在本群展示私聊画像，请私聊查看或明确授权共享",
        "zh-TW": "目前共享策略不允許在本群展示私聊画像，請私聊查看或明確授權共享",
        "en": "This sharing policy does not expose private profiles here; use a private chat or explicitly allow sharing",
        "ja": "この共有方針では私聊の人物情報を表示しません。私聊で確認するか共有を明示的に許可してください",
        "ru": "Эта политика не раскрывает личный профиль здесь; откройте личный диалог или явно разрешите обмен",
    },
    "profile_review_required": {
        "zh-CN": "既有画像的来源尚未确认，请在控制台复核并保存后再使用",
        "zh-TW": "既有画像的來源尚未確認，請在控制台複核並儲存後再使用",
        "en": "Review and save the existing profile in the console before using its unverified sources",
        "ja": "既存の人物情報は参照元が未確認です。コンソールで確認して保存してください",
        "ru": "Источники старого профиля не подтверждены; проверьте и сохраните его в консоли",
    },
    "memory_write_disabled": {
        "zh-CN": "本会话已关闭新增长期记忆",
        "zh-TW": "本會話已關閉新增长期記憶",
        "en": "New long-term memories are disabled in this conversation",
        "ja": "この会話では長期記憶の追加が無効です",
        "ru": "Добавление долговременной памяти отключено в этом диалоге",
    },
    "tool_scope_denied": {
        "zh-CN": "当前运行不允许调用工具 {name}",
        "zh-TW": "目前執行不允許呼叫工具 {name}",
        "en": "This run cannot call tool {name}",
        "ja": "この実行ではツール {name} を呼び出せません",
        "ru": "Этот запуск не может вызвать инструмент {name}",
    },
    "group_arrival": {
        "zh-CN": "自己来啦~",
        "zh-TW": "自己來啦~",
        "en": "I'm here~",
        "ja": "自分で来たよ〜",
        "ru": "Я тут~",
    },
    "group_welcome": {
        "zh-CN": "欢迎 {user} 加入本群~",
        "zh-TW": "歡迎 {user} 加入本群~",
        "en": "Welcome {user} to the group~",
        "ja": "{user} さん、グループへようこそ〜",
        "ru": "Добро пожаловать в группу, {user}~",
    },
    "self_join_admin_note": {
        "zh-CN": "已加入群 {group}（{platform}）。{detail}",
        "zh-TW": "已加入群 {group}（{platform}）。{detail}",
        "en": "Joined group {group} on {platform}. {detail}",
        "ja": "グループ {group}（{platform}）に参加しました。{detail}",
        "ru": "Бот вступил в группу {group} ({platform}). {detail}",
    },
    "self_join_admin_detail": {
        "zh-CN": "邀请人/操作者：{operator}。",
        "zh-TW": "邀請人/操作者：{operator}。",
        "en": "Inviter/operator: {operator}.",
        "ja": "招待者/操作者：{operator}。",
        "ru": "Пригласивший/оператор: {operator}.",
    },
    "scene_self_join_note": {
        "zh-CN": "\n〔刚刚〕你自己加入了群 {group}（{platform}）。这是你自己进群，不是别人进群。",
        "zh-TW": "\n〔剛剛〕你自己加入了群 {group}（{platform}）。這是你自己進群，不是別人進群。",
        "en": "\n[Just now] YOU joined group {group} on {platform}. This is your own join, not someone else joining.",
        "ja": "\n〔たった今〕あなた自身がグループ {group}（{platform}）に参加しました。他の人の参加ではありません。",
        "ru": "\n[Только что] ВЫ вступили в группу {group} ({platform}). Это ваше собственное вступление, а не чужое.",
    },
    "request_decision_note": {
        "zh-CN": "\n〔刚刚〕请求处理结果：{action}（{summary}）。",
        "zh-TW": "\n〔剛剛〕請求處理結果：{action}（{summary}）。",
        "en": "\n[Just now] Request decision: {action} ({summary}).",
        "ja": "\n〔たった今〕リクエスト処理結果：{action}（{summary}）。",
        "ru": "\n[Только что] Результат запроса: {action} ({summary}).",
    },
    "attachment_sandbox_note": {
        "zh-CN": '〔附件已保存到会话沙箱〕\n{files}\n可用 list_files("uploads") 查看，read_file("uploads/文件名") '
        '读取（图片用 view_image("uploads/文件名")）；PDF/Word/Excel/PPT 会直接提取正文。',
        "zh-TW": '〔附件已儲存到會話沙箱〕\n{files}\n可用 list_files("uploads") 查看，read_file("uploads/檔案名") '
        '讀取（圖片用 view_image("uploads/檔案名")）；PDF/Word/Excel/PPT 會直接提取正文。',
        "en": '[Attachments saved to the chat sandbox]\n{files}\nUse list_files("uploads") to inspect and '
        'read_file("uploads/<name>") to read (images: view_image("uploads/<name>")); PDF/Word/Excel/PPT are '
        "converted to text.",
        "ja": '〔添付ファイルをチャットサンドボックスに保存しました〕\n{files}\nlist_files("uploads") と '
        'read_file("uploads/<name>") で確認できます（画像は view_image("uploads/<name>")）。PDF/Word/Excel/PPT '
        "は本文を抽出します。",
        "ru": '[Вложения сохранены в песочницу чата]\n{files}\nИспользуйте list_files("uploads") и '
        'read_file("uploads/<имя>"); для изображений — view_image("uploads/<имя>"). PDF/Word/Excel/PPT '
        "извлекаются в текст.",
    },
    "seed_unknown_speaker": {
        "zh-CN": "群内历史·发言者未记录",
        "zh-TW": "群內歷史·發言者未記錄",
        "en": "group history · sender unrecorded",
        "ja": "グループ履歴・発言者記録なし",
        "ru": "история группы · отправитель не записан",
    },
    "scene_group": {
        "zh-CN": "当前会话：群「{name}」（群号 {id}）。",
        "zh-TW": "目前會話：群「{name}」（群號 {id}）。",
        "en": 'Current chat: group "{name}" (group id {id}).',
        "ja": "現在の会話：グループ「{name}」（グループID {id}）。",
        "ru": 'Текущий чат: группа "{name}" (id группы {id}).',
    },
    "scene_group_noid": {
        "zh-CN": "当前会话：群聊（群号 {id}）。",
        "zh-TW": "目前會話：群聊（群號 {id}）。",
        "en": "Current chat: group (group id {id}).",
        "ja": "現在の会話：グループ（グループID {id}）。",
        "ru": "Текущий чат: группа (id группы {id}).",
    },
    "scene_private": {
        "zh-CN": "当前会话：与 {name}（{id}）的私聊。",
        "zh-TW": "目前會話：與 {name}（{id}）的私聊。",
        "en": "Current chat: private talk with {name} ({id}).",
        "ja": "現在の会話：{name}（{id}）との私聊。",
        "ru": "Текущий чат: личный диалог с {name} ({id}).",
    },
    "scene_platform_line": {
        "zh-CN": "平台：{platform}。",
        "zh-TW": "平台：{platform}。",
        "en": "Platform: {platform}.",
        "ja": "プラットフォーム：{platform}。",
        "ru": "Платформа: {platform}.",
    },
    "parrot_retry_note": {
        "zh-CN": "你上一条回复基本是在复述对方的话。重新回答：直接给出你的回应、信息或观点，不要重复对方消息的内容。",
        "zh-TW": "你上一條回覆基本是在複述對方的話。重新回答：直接給出你的回應、資訊或觀點，不要重複對方訊息的內容。",
        "en": "Your last reply mostly restated what the other side said. Answer again: give your own response, "
        "information or opinion without repeating their message.",
        "ja": "直前の返信は相手の発言のほぼ復唱です。答え直してください：相手のメッセージを繰り返さず、"
        "自分の応答・情報・意見を述べてください。",
        "ru": "Предыдущий ответ почти пересказал слова собеседника. Ответьте заново: дайте свой ответ, информацию или "
        "мнение, не повторяя его сообщение.",
    },
    "owner_only_msg": {
        "zh-CN": "本智能体仅限主人使用。",
        "zh-TW": "本智能體僅限主人使用。",
        "en": "This agent is restricted to its owner.",
        "ja": "このエージェントはオーナー限定です。",
        "ru": "Этот агент доступен только владельцу.",
    },
    "scene_multi_speakers": {
        "zh-CN": "\n〔本条合并了 {n} 个人的消息〕逐人回应：每人单独一段，段首带上对该人的回应；"
        "没有共通答案的问题不要混在一段里一起答",
        "zh-TW": "\n〔本條合併了 {n} 個人的訊息〕逐人回應：每人單獨一段，段首帶上對該人的回應；"
        "沒有共通答案的問題不要混在一段裡一起答",
        "en": "\n[This batch merges messages from {n} people] Answer per person: one paragraph each, addressing them "
        "directly; do not blend unrelated questions into one blob",
        "ja": "\n〔このまとめは {n} 人分のメッセージ〕一人ずつ返答：人ごとに段落を分け、冒頭でその人に応答。"
        "共通の回答しかない場合を除き混ぜない",
        "ru": "\n[В этой пачке сообщения от {n} человек] Отвечай каждому отдельно: по абзацу на человека; не смешивай "
        "разные вопросы в один абзац",
    },
    "scene_recall_note": {
        "zh-CN": "\n〔刚刚〕{who}撤回了一条消息——别装没看见，也别引用已撤回的内容；想接话可以自然调侃一句",
        "zh-TW": "\n〔剛剛〕{who}撤回了一條訊息——別裝沒看見，也別引用已撤回的內容；想接話可以自然調侃一句",
        "en": "\n[Just now] {who} recalled a message — do not pretend you missed it, and never quote the recalled "
        "content; a light tease is fine",
        "ja": "\n〔たった今〕{who}がメッセージを送信取り消した——見て見ぬふりをせず、取消済みの内容を引用しない。"
        "軽くツッコむのはOK",
        "ru": "\n[Только что] {who} отозвал сообщение — не делай вид, что не заметил, и не цитируй отозванное; лёгкая "
        "подколка уместна",
    },
    "scene_reunion": {
        "zh-CN": "\n〔距上次对话已 {dur}〕自然承接就好——可以自然带一句久违/上次话题的衔接，不要刻意复述历史",
        "zh-TW": "\n〔距上次對話已 {dur}〕自然承接就好——可以自然帶一句久違/上次話題的銜接，不要刻意複述歷史",
        "en": "\n[Time since last chat: {dur}] Pick up naturally — it is fine to acknowledge the gap, no need to recap "
        "history",
        "ja": "\n〔前回の会話から {dur} 経過〕自然に続けて。久しぶりに一言添えてもよいが、履歴の再説明はしない",
        "ru": "\n[С прошлого диалога: {dur}] Продолжай естественно — можно отметить разрыв, но не пересказывай историю",
    },
    "scene_roster": {
        "zh-CN": "\n〔本群成员（部分）〕{roster}（格式为 昵称(id)，[bot] 是其他机器人账号；提及这些人时你知道是谁；不在名单里的人以 sender 标注为准）",
        "zh-TW": "\n〔本群成員（部分）〕{roster}（格式為 暱稱(id)，[bot] 是其他機器人帳號；提及這些人時你知道是誰；不在名單裡的人以 sender 標註為準）",
        "en": "\n[Group members (partial)] {roster} (format is name(id); [bot] marks other bot accounts; you know who "
        "these people are; anyone not listed is identified only by their sender tag)",
        "ja": "\n〔このグループのメンバー（一部）〕{roster}（表記は 名前(id)、[bot] は他のボットアカウント。"
        "この人たちのことは把握している。リスト外は sender 表記のみ）",
        "ru": "\n[Участники группы (частично)] {roster} (формат имя(id), [bot] — другие аккаунты ботов; вы знаете, "
        "кто это; остальных опознавайте по метке отправителя)",
    },
    "scene_group_style": {
        "zh-CN": "\n〔本群说话风格〕{style}（自然融入，不必刻意模仿每个梗）",
        "zh-TW": "\n〔本群說話風格〕{style}（自然融入，不必刻意模仿每個梗）",
        "en": "\n[This group's speaking style] {style} (blend in naturally; no need to copy every joke)",
        "ja": "\n〔このグループの話し方〕{style}（自然に馴染ませる。個々のネタを再現する必要はない）",
        "ru": "\n[Стиль общения этой группы] {style} (вливайся естественно; не обязательно копировать каждую шутку)",
    },
    "scene_user_mutes": {
        "zh-CN": "\n〔已屏蔽用户〕{items}——这些人的消息你完全收不到，也无法触发你；他们不会知道被屏蔽。若想解除或追加，"
        "用 user_mute 工具。",
        "zh-TW": "\n〔已封鎖使用者〕{items}——這些人的訊息你完全收不到，也無法觸發你；他們不會知道被封鎖。"
        "若想解除或追加，用 user_mute 工具。",
        "en": "\n[Muted users] {items} — their messages never reach you and they cannot trigger you; they are not told."
        " Use the user_mute tool to unmute or add more.",
        "ja": "\n〔ミュート済みユーザー〕{items}——これらの人のメッセージは一切届かず、"
        "あなたをトリガーすることもできません。ミュートされたことは通知されません。解除や追加は user_mute "
        "ツールで。",
        "ru": "\n[Заблокированные пользователи] {items} — их сообщения до вас вообще не доходят и вызвать вас они не "
        "могут; им об этом не сообщают. Снять или добавить блокировку можно инструментом user_mute.",
    },
    "rate_limited": {
        "zh-CN": "消息有点太密啦，稍后再 @ 我～",
        "zh-TW": "訊息有點太密啦，稍後再 @ 我～",
        "en": "Messages are coming in a bit fast — ping me again in a moment.",
        "ja": "メッセージが少し密集しています。少し待ってからまた呼んでください。",
        "ru": "Сообщения слишком частые — позовите меня чуть позже.",
    },
    "run_failed": {
        "zh-CN": "这次任务没跑成：{error}",
        "zh-TW": "這次任務沒跑成：{error}",
        "en": "The task didn't finish: {error}",
        "ja": "タスクが完了できませんでした：{error}",
        "ru": "Задача не выполнена: {error}",
    },
    "usage_warn_80": {
        "zh-CN": "今日 token 用量已达上限的 {at}%（{pct}%，上限 {limit}）——继续大量调用可能提前触顶。",
        "zh-TW": "今日 token 用量已達上限的 {at}%（{pct}%，上限 {limit}）——繼續大量調用可能提前觸頂。",
        "en": "Today's token usage reached {at}% of the limit ({pct}%, limit {limit}) — heavy calls may hit the cap "
        "early.",
        "ja": "本日のトークン使用量が上限の {at}% に達しました（{pct}%、上限 {limit}）。",
        "ru": "Сегодняшнее использование токенов достигло {at}% от лимита ({pct}%, лимит {limit}).",
    },
    "usage_warn_100": {
        "zh-CN": "今日 token 用量已达上限（{limit}）：非管理员的新请求将被拒绝。",
        "zh-TW": "今日 token 用量已達上限（{limit}）：非管理員的新請求將被拒絕。",
        "en": "Today's token usage has hit the limit ({limit}): new requests from non-admins will be rejected.",
        "ja": "本日のトークン使用量が上限（{limit}）に達しました：非管理者の新規リクエストは拒否されます。",
        "ru": "Сегодняшнее использование токенов достигло лимита ({limit}): новые запросы не-администраторов будут "
        "отклоняться.",
    },
    "user_quota_reached": {
        "zh-CN": "你今天的用量额度（{used} / {limit} tokens）已用完，明天再来找我聊吧～",
        "zh-TW": "你今天的用量額度（{used} / {limit} tokens）已用完，明天再來找我聊吧～",
        "en": "You've used up today's quota ({used} / {limit} tokens). Come back tomorrow~",
        "ja": "今日の使用量（{used} / {limit} tokens）を使い切りました。また明日～",
        "ru": "Дневная квота исчерпана ({used} / {limit} tokens). До завтра~",
    },
    "participate_member_denied": {
        "zh-CN": "发送者不在会话成员白名单内，不作为插话由头",
        "zh-TW": "傳送者不在會話成員白名單內，不作為插話由頭",
        "en": "Sender is not in the session member whitelist; not used as interjection trigger",
        "ja": "送信者がセッションのメンバーホワイトリストにいないため、割り込みのきっかけにしません",
        "ru": "Отправитель не в белом списке участников сессии и не может быть поводом для реплики",
    },
    "handover_drool_stopped": {
        "zh-CN": "让渡回合思考异常过久（疑似模型卡死），已中止并收场：会话让渡已结束，窗口交还主智能体。可用 /qvq "
        "handover 重新开始。",
        "zh-TW": "讓渡回合思考異常過久（疑似模型卡死），已中止並收場：會話讓渡已結束，視窗交還主智能體。可用 /qvq "
        "handover 重新開始。",
        "en": "The handover turn thought abnormally long (model likely stuck); it was aborted and the handover ended — "
        "the window is back with the main agent. Use /qvq handover to start again.",
        "ja": "譲渡ターンの思考が異常に長く（モデルのフリーズ疑い）、中止して終了しました。"
        "ウィンドウはメインエージェントに戻りました。/qvq handover で再開できます。",
        "ru": "Ход передачи размышлял аномально долго (модель, вероятно, зависла); прервано и завершено — окно "
        "возвращено основному агенту. Перезапуск: /qvq handover.",
    },
    "handover_note": {
        "zh-CN": "〔系统注记〕刚结束一场会话让渡（{setup}，共 {turns} 轮）。让渡期间由另一个智能体直接回复用户，"
        "过程独立存放未进入你的上下文；窗口已交还，用户现在回到与你对话。",
        "zh-TW": "〔系統註記〕剛結束一場會話讓渡（{setup}，共 {turns} 輪）。讓渡期間由另一個智能體直接回覆使用者，"
        "過程獨立存放未進入你的上下文；視窗已交還，使用者現在回到與你對話。",
        "en": "[System note] A conversation handover just ended ({setup}, {turns} turns). Another agent replied to the "
        "user directly during it; that process is stored separately and never entered your context. The window "
        "is back — the user is talking to you again.",
        "ja": "〔システム注記〕会話の譲渡が終了しました（{setup}、{turns} ターン）。"
        "譲渡中は別のエージェントがユーザーに直接返信しており、"
        "その履歴は別に保存されあなたのコンテキストには入っていません。ウィンドウは返還され、"
        "ユーザーは再びあなたと話しています。",
        "ru": "〔Системная заметка〕Только что завершилась передача диалога ({setup}, ходов: {turns}). В это время "
        "другой агент отвечал пользователю напрямую; этот процесс хранится отдельно и в ваш контекст не входит. "
        "Окно возвращено — пользователь снова говорит с вами.",
    },
    "handover_summary_prompt": {
        "zh-CN": "以下是主智能体把对话窗口让渡给另一个智能体（角色扮演/剧本）期间的对话转写。请用不超过 3 "
        "句话向主智能体汇报：演了什么、怎么收的场、用户的参与情况与情绪。只输出汇报正文，不要客套。"
        "\n\n{transcript}",
        "zh-TW": "以下是主智能體把對話視窗讓渡給另一個智能體（角色扮演/劇本）期間的對話轉寫。請用不超過 3 "
        "句話向主智能體彙報：演了什麼、怎麼收的場、使用者的參與情況與情緒。只輸出彙報正文，不要客套。"
        "\n\n{transcript}",
        "en": "Below is the transcript of a conversation window that the main agent handed to a stand-in agent "
        "(roleplay/script). Report back to the main agent in at most 3 sentences: what was played, how it ended, "
        "and how the user participated and felt. Output only the report body, no pleasantries.\n\n{transcript}",
        "ja": "以下は、メインエージェントが別のエージェント（ロールプレイ/脚本）"
        "に会話を譲渡していた期間の対話記録です。3文以内でメインエージェントに報告してください：何を演じたか、"
        "どう終わったか、ユーザーの参加度と感情。報告本文のみを出力し、挨拶は不要です。\n\n{transcript}",
        "ru": "Ниже — запись диалога, который основной агент передал агенту-замене (ролеплей/сценарий). Сообщите "
        "основному агенту не более чем в 3 предложениях: что разыгрывали, чем закончилось, как участвовал и что "
        "чувствовал пользователь. Только текст отчёта, без любезностей.\n\n{transcript}",
    },
    "handover_summary_note": {
        "zh-CN": "〔系统注记·让渡记录〕{summary}",
        "zh-TW": "〔系統註記·讓渡記錄〕{summary}",
        "en": "[System note · handover record] {summary}",
        "ja": "〔システム注記·譲渡記録〕{summary}",
        "ru": "〔Системная заметка · запись передачи〕{summary}",
    },
}
