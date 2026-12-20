"""运行时文案
生命周期、调度、触发器、技能与服务使用的界面文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "task_run_note": {
        "zh-CN": "你现在以定时/后台任务方式运行，用户不在屏幕前等回复：请用 send_message "
        "工具把要交付的内容直接发到目标会话。只要本次运行中你已经向目标发送过消息，"
        "系统就不会再自动补发你的最终回复（最终回复仅记录在会话中，不要发空泛的收尾语）。"
        "如果你没有向目标发送任何内容，最终回复会被自动投递。",
        "zh-TW": "你現在以定時/背景任務方式執行，使用者不在螢幕前等回覆：請用 send_message "
        "工具把要交付的內容直接發到目標會話。只要本次執行中你已向目標發送過訊息，"
        "系統就不會再自動補發你的最終回覆（最終回覆僅記錄在會話中，不要發空泛的收尾語）。"
        "如果你沒有向目標發送任何內容，最終回覆會被自動投遞。",
        "en": "You are running as a scheduled/background task; the user is not watching for a reply. Deliver the "
        "content itself to the target chat with the send_message tool. If you sent at least one message to the "
        "target during this run, the system will NOT auto-send your final reply (it is only logged in the "
        "session — do not add a vague closing line). If you sent nothing, the final reply is delivered "
        "automatically.",
        "ja": "あなたは定時/バックグラウンドタスクとして実行されています。ユーザーは返信を待って画面前にいません："
        "提供する内容は send_message ツールで目標チャットに直接送信してください。この実行で目標に 1 "
        "件でも送信していれば、システムは最終返信を自動送信しません（セッションに記録されるだけなので、"
        "曖昧な締めの一言は不要）。何も送信しなかった場合、最終返信は自動的に配信されます。",
        "ru": "Вы выполняетесь как запланированная/фоновая задача; пользователь не ждёт ответа у экрана. Доставляйте "
        "сам контент в целевой чат инструментом send_message. Если вы отправили хотя бы одно сообщение в цель за "
        "этот запуск, система НЕ будет автоматически отправлять ваш финальный ответ (он лишь сохранится в сессии "
        "— без пустых прощальных фраз). Если ничего не отправлено, финальный ответ доставляется автоматически.",
    },
    "skill.self_config.desc": {
        "zh-CN": "按需配置智能体自身的基础设施：模型提供商与模型池、MCP 服务器、本模块设置（工具 manage_models / "
        "manage_mcp / manage_config）。",
        "zh-TW": "按需配置智慧代理自身的基礎設施：模型提供商與模型池、MCP 伺服器、本模組設定（工具 manage_models / "
        "manage_mcp / manage_config）。",
        "en": "Configure the agent's own infrastructure when asked: model providers and pool, MCP servers, and this "
        "module's settings (tools manage_models / manage_mcp / manage_config).",
        "ja": "必要に応じてエージェント自身のインフラを設定：モデルプロバイダーとプール、MCP サーバー、"
        "本モジュール設定（manage_models / manage_mcp / manage_config）。",
        "ru": "Настройка инфраструктуры агента по запросу: провайдеры и пул моделей, MCP-серверы, настройки модуля "
        "(инструменты manage_models / manage_mcp / manage_config).",
    },
    "skill.qvq_setup.desc": {
        "zh-CN": "首次配置向导：检查现状后分步引导完成模型、人格、回复策略、记忆、工具、触发器与定时任务配置。",
        "zh-TW": "首次設定精靈：檢查現狀後分步引導完成模型、人格、回覆策略、記憶、工具、觸發器與定時任務設定。",
        "en": "First-run setup guide: inspect the current state, then walk the operator step by step through models, "
        "personas, reply policy, memory, tools, triggers and schedules.",
        "ja": "初回セットアップガイド：現状を確認し、"
        "モデル・人格・返信方針・記憶・ツール・トリガー・スケジュールを順番に案内します。",
        "ru": "Мастер первичной настройки: проверяет текущее состояние и пошагово проводит через модели, персонажей, "
        "политику ответов, память, инструменты, триггеры и расписания.",
    },
    "skill.qvq_tune.desc": {
        "zh-CN": "偏好调校向导：逐项询问回复风格、群聊行为、记忆、工具、预算与外部插件声明式配置，并直接改好设置。",
        "zh-TW": "偏好調校精靈：逐項詢問回覆風格、群聊行為、記憶、工具、預算與外部外掛宣告式設定，並直接改好設定。",
        "en": "Preference tuning guide: ask one question at a time about reply style, group behavior, memory, tools, "
        "budgets and external plugin declarative settings, then apply the changes.",
        "ja": "好み調整ガイド：返信スタイル、グループでの振る舞い、記憶、ツール、予算、"
        "外部プラグインの宣言型設定を1つずつ確認し、その場で設定します。",
        "ru": "Мастер предпочтений: по одному вопросу о стиле ответов, поведении в группах, памяти, инструментах, "
        "бюджетах и декларативных настройках внешних плагинов, с применением изменений.",
    },
    "skill.qvq_troubleshoot.desc": {
        "zh-CN": "故障排查向导：按症状检查不回复、账户错发、空回复、工具失败、上下文溢出、任务不触发与附件不可读。",
        "zh-TW": "故障排查精靈：依症狀檢查不回覆、帳戶錯發、空回覆、工具失敗、上下文溢出、任務不觸發與附件不可讀。",
        "en": "Troubleshooting guide: diagnose no-reply, wrong-account sends, empty replies, tool failures, context "
        "overflow, missed schedules and unreadable attachments.",
        "ja": "トラブルシューティングガイド：無返信、アカウント誤送信、空返信、ツール失敗、コンテキスト超過、"
        "スケジュール未実行、添付不可読を症状別に診断します。",
        "ru": "Диагностика: нет ответа, отправка не с того аккаунта, пустые ответы, сбои инструментов, переполнение "
        "контекста, пропуск расписаний и нечитаемые вложения.",
    },
    "skill.erispulse_dev.desc": {
        "zh-CN": "ErisPulse 模块开发：入口点/生命周期/配置元数据/服务声明约定，写完用 reload_module 热加载自测（先查 "
        "search_erispulse_docs 文档）。",
        "zh-TW": "ErisPulse 模組開發：進入點/生命週期/設定中繼資料/服務宣告慣例，完成後用 reload_module 熱載入自測。",
        "en": "Develop ErisPulse modules: entry points, lifecycle, config metadata and service declaration conventions;"
        " verify docs with search_erispulse_docs, then hot-reload with reload_module.",
        "ja": "ErisPulse モジュール開発：エントリーポイント、ライフサイクル、設定メタデータ、サービス宣言。文書を "
        "search_erispulse_docs で確認し、reload_module でホットリロード。",
        "ru": "Разработка модулей ErisPulse: entry points, жизненный цикл, метаданные конфига и объявление сервисов; "
        "сверяйтесь с search_erispulse_docs и перезагружайте через reload_module.",
    },
    "scene_proactive_noreason": {
        "zh-CN": "系统判断适合主动发言",
        "zh-TW": "系統判斷適合主動發言",
        "en": "the system judged it a good moment to speak up",
        "ja": "システムが自発的に発言するのに適した場面だと判断しました",
        "ru": "система сочла момент подходящим для инициативной реплики",
    },
    "scene_proactive_recent": {
        "zh-CN": "（防复读）你最近在这个会话主动说过：{recent}。绝对不要重复这些内容或再谈这些话题，"
        "也不要从旧总结里翻旧账——只聊最近几条旁听消息里正在发生的事；确实没有可说的就只回一个句号。",
        "zh-TW": "（防複讀）你最近在這個會話主動說過：{recent}。絕對不要重複這些內容或再談這些話題，"
        "也不要從舊總結裡翻舊帳——只聊最近幾條旁聽訊息裡正在發生的事；確實沒有可說的就只回一個句號。",
        "en": "(anti-repeat) You recently said proactively in this chat: {recent}. Do NOT repeat those lines or "
        "revisit those topics, and do not dig old topics out of the summary — only react to what is actually "
        "happening in the last few overheard messages; if there is truly nothing to say, reply with a single "
        "period.",
        "ja": "（繰り返し防止）あなたは最近このチャットで自発的に次のように言いました：{recent}。"
        "これらの内容や話題を繰り返したり、古い要約から話題を持ち出したりしないでください。"
        "直近の数件の会話で実際に起きていることだけに反応し、本当に言うことがなければ「。」だけを返してください。"
        "",
        "ru": "（антиповтор) Вы недавно сами говорили в этом чате: {recent}. НЕ повторяйте эти фразы и не "
        "возвращайтесь к этим темам, не доставайте старые темы из резюме — реагируйте только на то, что "
        "происходит в последних нескольких услышанных сообщениях; если сказать нечего, ответьте одной точкой.",
    },
    "scene_proactive": {
        "zh-CN": "（系统）本轮由系统主动唤醒（原因：{reason}）——没有任何用户正在对你说话，也没有人在等你回复。"
        "请结合最近的对话上下文自然发言：如果是在群里，就像群友主动开个话头；如果是任务，就直接完成并交付。"
        "不要假装有人在向你提问。",
        "zh-TW": "（系統）本輪由系統主動喚醒（原因：{reason}）——沒有任何人正在對你說話，也沒有人在等你回覆。"
        "請結合最近的對話上下文自然發言：如果在群裡，就像群友主動開個話頭；如果是任務，就直接完成並交付。"
        "不要假裝有人在向你提問。",
        "en": "(system) This turn was triggered by the system itself (reason: {reason}) — no user is talking to you "
        "and nobody is waiting for your reply. Speak naturally based on the recent conversation context: in a "
        "group, start a topic like a group member would; for a task, just complete and deliver it. Do not "
        "pretend someone asked you a question.",
        "ja": "（システム）このターンはシステムが主動的に起動しました（理由：{reason}）。誰もあなたに話しかけておらず、"
        "返信を待っている人もいません。最近の会話文脈に基づいて自然に発言してください。"
        "グループならメンバーが話題を振るように、タスクならそのまま実行して納品してください。"
        "誰かが質問したふりをしないでください。",
        "ru": "(система) Этот ход запущен самой системой (причина: {reason}) — никто к вам не обращается и не ждёт "
        "ответа. Говорите естественно, опираясь на недавний контекст: в группе начните тему как участник; если "
        "это задача — просто выполните и отдайте результат. Не делайте вид, что вас о чём-то спросили.",
    },
    "subagent_failed_prompt": {
        "zh-CN": "〔后台子智能体失败〕任务：{task}\n错误：{error}\n\n请向用户自然地说明："
        "之前交给后台的任务没能完成（简述原因），并给出下一步建议（重试/换方式/放弃）。不要复读错误堆砌细节。",
        "zh-TW": "〔後台子智能體失敗〕任務：{task}\n錯誤：{error}\n\n請向用戶自然地說明："
        "之前交給後台的任務沒能完成（簡述原因），並給出下一步建議（重試/換方式/放棄）。不要複讀錯誤堆砌細節。",
        "en": "[Background sub-agent failed] Task: {task}\nError: {error}\n\nTell the user naturally that the "
        "background task did not finish (brief reason) and suggest a next step (retry / different approach / "
        "drop it). Do not parrot the error details.",
        "ja": "〔バックグラウンドサブエージェント失敗〕タスク：{task}\nエラー："
        "{error}\n\nバックグラウンドのタスクが完了しなかったことを自然に伝え（簡単な理由）、"
        "次の一手（再試行/別方法/中断）を提案してください。エラーの詳細を読み上げないでください。",
        "ru": "〔Сбой фонового суб-агента〕Задача: {task}\nОшибка: {error}\n\nЕстественно сообщите пользователю, что "
        "фоновая задача не завершилась (кратко почему) и предложите следующий шаг (повтор / другой путь / "
        "отложить). Не пересказывайте детали ошибки.",
    },
    "subagent_cancelled_prompt": {
        "zh-CN": "〔后台子智能体已取消〕任务：{task}\n\n请向用户简短说明这个后台任务已被停止（会话详情可查看），"
        "不需要展开。",
        "zh-TW": "〔後台子智能體已取消〕任務：{task}\n\n請向用戶簡短說明這個後台任務已被停止（會話詳情可查看），"
        "不需要展開。",
        "en": "[Background sub-agent cancelled] Task: {task}\n\nBriefly tell the user this background task was stopped "
        "(details in its session); no need to elaborate.",
        "ja": "〔バックグラウンドサブエージェント停止〕タスク："
        "{task}\n\nこのバックグラウンドタスクが停止されたことを簡潔に伝えてください（詳細はセッションで確認可）。"
        "長々と説明しないでください。",
        "ru": "〔Фоновый суб-агент отменён〕Задача: {task}\n\nКратко сообщите пользователю, что фоновая задача "
        "остановлена (детали в её сессии); без развёрнутых объяснений.",
    },
    "subagent_report_prompt": {
        "zh-CN": "〔后台子智能体汇报〕任务：{task}\n结果：\n{answer}\n\n请消化这份结果："
        "结合当前话题把要点自然地转告给用户（不要机械复读全文），如太长就提炼；这份汇报本身也会进入会话记录。",
        "zh-TW": "〔後台子智能體匯報〕任務：{task}\n結果：\n{answer}\n\n請消化這份結果："
        "結合當前話題把要點自然地轉告給用戶（不要機械複讀全文），如太長就提煉；這份匯報本身也會進入會話記錄。",
        "en": "[Background sub-agent report] Task: {task}\nResult:\n{answer}\n\nDigest this result: relay the key "
        "points to the user naturally in the current topic (do not parrot the full text); condense if long. This "
        "report itself will enter the conversation history.",
        "ja": "〔バックグラウンドサブエージェントの報告〕タスク：{task}\n結果："
        "\n{answer}\n\nこの結果を消化してください："
        "現在の話題に合わせて要点を自然に伝え（全文をそのまま読み上げない）、長い場合は要約。"
        "この報告自体も会話履歴に入ります。",
        "ru": "〔Отчёт фонового суб-агента〕Задача: {task}\nРезультат:\n{answer}\n\nПереварите этот результат: "
        "естественно передайте пользователю ключевые моменты в контексте текущей темы (не пересказывайте весь "
        "текст дословно); если длинно — сожмите. Сам отчёт войдёт в историю разговора.",
    },
    "scene_subagent_report": {
        "zh-CN": "本回合是对后台子智能体结果的插回消化：把结果讲给用户听，不是回复某条新消息。",
        "zh-TW": "本回合是對後台子智能體結果的插回消化：把結果講給用戶聽，不是回覆某條新訊息。",
        "en": "This turn is a background sub-agent report being digested: tell the result to the user; it is not a "
        "reply to any new message.",
        "ja": "このターンはバックグラウンドサブエージェント結果の差し戻し消化です。新しいメッセージへの返信ではなく、"
        "結果をユーザーに伝えます。",
        "ru": "Этот ход — дайджест результата фонового суб-агента: расскажите результат пользователю, это не ответ на "
        "новое сообщение.",
    },
    "subagent_head_done": {
        "zh-CN": "〔后台任务 · 完成〕{task}",
        "zh-TW": "〔後台任務 · 完成〕{task}",
        "en": "[Background task · Done] {task}",
        "ja": "〔バックグラウンドタスク · 完了〕{task}",
        "ru": "〔Фоновая задача · Готово〕{task}",
    },
    "subagent_head_failed": {
        "zh-CN": "〔后台任务 · 失败〕{task}：{error}",
        "zh-TW": "〔後台任務 · 失敗〕{task}：{error}",
        "en": "[Background task · Failed] {task}: {error}",
        "ja": "〔バックグラウンドタスク · 失敗〕{task}：{error}",
        "ru": "〔Фоновая задача · Сбой〕{task}: {error}",
    },
    "subagent_head_cancelled": {
        "zh-CN": "〔后台任务 · 已取消〕{task}",
        "zh-TW": "〔後台任務 · 已取消〕{task}",
        "en": "[Background task · Cancelled] {task}",
        "ja": "〔バックグラウンドタスク · 中止〕{task}",
        "ru": "〔Фоновая задача · Отменено〕{task}",
    },
    "tool_permission_denied": {
        "zh-CN": "权限不足：工具 {tool} 仅限框架主人/管理员使用。当前发送者 {user_id}（平台 {platform}）"
        "不在主人列表中。请向用户说明：该操作需要框架主人执行，主人可在 Dashboard「权限控制」"
        "页把该用户加入主人列表。",
        "zh-TW": "權限不足：工具 {tool} 僅限框架主人/管理員使用。目前傳送者 {user_id}（平台 {platform}）"
        "不在主人列表中。請向使用者說明：該操作需要框架主人執行，主人可在 Dashboard「權限控制」"
        "頁把該使用者加入主人列表。",
        "en": "Permission denied: tool {tool} is restricted to the framework master/admins. The sender {user_id} "
        "(platform {platform}) is not in the master list. Explain to the user: this action must be performed by "
        "the framework master, who can add this user on the Dashboard permission page.",
        "ja": "権限不足：ツール {tool} はフレームワークオーナー/管理者専用です。送信者 {user_id}（プラットフォーム "
        "{platform}）はオーナーリストにありません。"
        "オーナーのみ実行可能な操作であることをユーザーに説明してください。",
        "ru": "Недостаточно прав: инструмент {tool} доступен только владельцу/админам. Отправитель {user_id} "
        "(платформа {platform}) нет в списке владельцев. Объясните пользователю: действие выполняет владелец; он "
        "может добавить пользователя в списке на Dashboard.",
    },
    "task_fail_alert": {
        "zh-CN": "定时任务「{name}」已连续失败 {n} 次（最近错误：{error}）。请到面板「定时任务」查看详情。",
        "zh-TW": "定時任務「{name}」已連續失敗 {n} 次（最近錯誤：{error}）。請到面板「定時任務」查看詳情。",
        "en": 'Scheduled task "{name}" has failed {n} times in a row (last error: {error}). Check the Tasks page in '
        "the panel.",
        "ja": "定期タスク「{name}」が連続 {n} 回失敗しました（最近のエラー: {error}）。"
        "パネルのタスク画面を確認してください。",
        "ru": "Задача «{name}» падает подряд {n} раз (последняя ошибка: {error}). Проверьте страницу задач в панели.",
    },
    "no_reply_content": {
        "zh-CN": "这次没有可回复的内容。",
        "zh-TW": "這次沒有可回覆的內容。",
        "en": "Nothing to reply this time.",
        "ja": "今回返信できる内容がありません。",
        "ru": "На этот раз ответить нечего.",
    },
    "config_err_unknown_key": {
        "zh-CN": "未知配置键: {name}",
        "zh-TW": "未知設定鍵: {name}",
        "en": "unknown config key: {name}",
        "ja": "不明な設定キー: {name}",
        "ru": "неизвестный ключ конфигурации: {name}",
    },
    "config_err_number": {
        "zh-CN": "{name} 必须是数字，且不能为空",
        "zh-TW": "{name} 必須是數字，且不能為空",
        "en": "{name} must be a number and cannot be empty",
        "ja": "{name} は数値である必要があり、空欄は不可です",
        "ru": "{name} должно быть числом и не может быть пустым",
    },
    "config_err_int": {
        "zh-CN": "{name} 必须是整数",
        "zh-TW": "{name} 必須是整數",
        "en": "{name} must be an integer",
        "ja": "{name} は整数である必要があります",
        "ru": "{name} должно быть целым числом",
    },
    "config_err_bool": {
        "zh-CN": "{name} 只接受布尔值（true/false）",
        "zh-TW": "{name} 只接受布林值（true/false）",
        "en": "{name} only accepts a boolean (true/false)",
        "ja": "{name} は真偽値（true/false）のみ受け付けます",
        "ru": "{name} принимает только логическое значение (true/false)",
    },
    "config_err_range": {
        "zh-CN": "{name} 取值应在 {min} ~ {max} 之间",
        "zh-TW": "{name} 取值應在 {min} ~ {max} 之間",
        "en": "{name} must be between {min} and {max}",
        "ja": "{name} は {min} ～ {max} の範囲で指定してください",
        "ru": "{name} должно быть в диапазоне {min} ~ {max}",
    },
    "config_err_option": {
        "zh-CN": "{name} 只允许: {options}",
        "zh-TW": "{name} 只允許: {options}",
        "en": "{name} only allows: {options}",
        "ja": "{name} は次のいずれかのみ許可: {options}",
        "ru": "{name} допускает только: {options}",
    },
    "config_err_list": {
        "zh-CN": "{name} 必须是字符串列表",
        "zh-TW": "{name} 必須是字串列表",
        "en": "{name} must be a list of strings",
        "ja": "{name} は文字列のリストである必要があります",
        "ru": "{name} должно быть списком строк",
    },
    "config_err_dict": {
        "zh-CN": "{name} 必须是对象（JSON）",
        "zh-TW": "{name} 必須是物件（JSON）",
        "en": "{name} must be an object (JSON)",
        "ja": "{name} はオブジェクト（JSON）である必要があります",
        "ru": "{name} должно быть объектом (JSON)",
    },
    "participate_speak_prompt": {
        "zh-CN": "（系统）现在没有人点名你，但你一直在旁听这个对话。请自然地插一句与当前话题相关的话：简短、口语化，"
        "不要重复别人说过的内容，也不要强行找存在感；没有值得说的就只回一个句号。",
        "zh-TW": "（系統）現在沒有人點名你，但你一直在旁聽這個對話。請自然地插一句與當前話題相關的話：簡短、口語化，"
        "不要重複別人說過的內容，也不要強行找存在感；沒有值得說的就只回一個句號。",
        "en": "(system) Nobody has mentioned you right now, but you have been following this conversation. Say one "
        "natural, short, colloquial line related to the current topic: do not repeat what others said, do not "
        "force your presence; if there is nothing worth saying, reply with a single period.",
        "ja": "（システム）今は誰もあなたを指名していませんが、あなたはこの会話を聞いていました。"
        "現在の話題に関連する短く自然な一言をどうぞ：他の人が言ったことを繰り返したり、"
        "無理に存在感を出したりしないでください。言うことがなければ「。」だけを返してください。",
        "ru": "(система) Никто вас сейчас не упомянул, но вы следили за этим разговором. Скажите одну естественную "
        "короткую фразу по теме: не повторяйте сказанное другими и не напрашивайтесь на внимание; если сказать "
        "нечего, ответьте одной точкой.",
    },
    "participate_disabled": {
        "zh-CN": "参与决策模块未启用，主动发言被拒绝",
        "zh-TW": "參與決策模組未啟用，主動發言被拒絕",
        "en": "Participation module is not active; proactive speech denied",
        "ja": "参加判断モジュールが有効化されていないため、能動発言は拒否されました",
        "ru": "Модуль участия не активен; инициативное сообщение отклонено",
    },
}
