"""内置工具文案
内置工具的名称、说明与结果文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "tool_param_error": {
        "zh-CN": "工具 {name} 参数错误: {error}",
        "zh-TW": "工具 {name} 參數錯誤: {error}",
        "en": "Tool {name} parameter error: {error}",
        "ja": "ツール {name} のパラメータエラー: {error}",
        "ru": "Ошибка параметров инструмента {name}: {error}",
    },
    "tool_error": {
        "zh-CN": "工具 {name} 执行失败: {error}",
        "zh-TW": "工具 {name} 執行失敗: {error}",
        "en": "Tool {name} failed: {error}",
        "ja": "ツール {name} の実行に失敗: {error}",
        "ru": "Сбой инструмента {name}: {error}",
    },
    "tool_search_empty": {
        "zh-CN": "未找到匹配的工具，可以换个关键词或直接用更简短的能力描述搜索。",
        "zh-TW": "找不到符合的工具，可以換個關鍵字或直接用更簡短的能力描述搜尋。",
        "en": "No matching tools found. Try different keywords or a shorter capability description.",
        "ja": "一致するツールが見つかりません。別のキーワードや短い能力説明で検索してください。",
        "ru": "Подходящие инструменты не найдены. Попробуйте другие ключевые слова или более краткое описание.",
    },
    "tool_search_note": {
        "zh-CN": "匹配的工具已自动加入下一轮可用工具，下一轮可直接调用它们。",
        "zh-TW": "符合的工具已自動加入下一輪可用工具，下一輪可直接呼叫它們。",
        "en": "Matched tools have been loaded and will be available to call in the next round.",
        "ja": "一致したツールは読み込まれ、次のラウンドで呼び出せます。",
        "ru": "Найденные инструменты загружены и будут доступны для вызова в следующем раунде.",
    },
    "send_method_needs_params": {
        "zh-CN": "平台 {platform} 的发送方法 {method} 需要额外参数（{params}），send_message 只支持单文本参数的方法，"
        "本次未发送也未入队。语音的正道：先用 TTS 工具生成语音文件，再 send_message(audio_path=文件路径)；"
        "或用 call_adapter_api 自己补齐参数调用。",
        "zh-TW": "平台 {platform} 的發送方法 {method} 需要額外參數（{params}），send_message 只支援單文本參數的方法，"
        "本次未發送也未入隊。語音的正道：先用 TTS 工具生成語音檔，再 send_message(audio_path=檔案路徑)；或用 "
        "call_adapter_api 自己補齊參數調用。",
        "en": "Send method {method} on {platform} requires extra parameters ({params}); send_message only supports "
        "single-text methods. Nothing was sent or queued. For voice: generate an audio file with a TTS tool "
        "first, then send_message(audio_path=...); or call the adapter yourself via call_adapter_api with the "
        "full parameters.",
        "ja": "{platform} の送信メソッド {method} は追加パラメータ（{params}）が必要です。send_message "
        "は単一テキストのメソッドのみ対応し、今回は送信もキュー追加もしていません。音声は先に TTS "
        "ツールでファイルを生成し send_message(audio_path=...) で送るか、call_adapter_api "
        "でパラメータを揃えて呼び出してください。",
        "ru": "Метод отправки {method} на {platform} требует доп. параметров ({params}); send_message поддерживает "
        "только методы с одним текстовым параметром — ничего не отправлено и не поставлено в очередь. Для голоса:"
        " сначала сгенерируйте файл инструментом TTS, затем send_message(audio_path=...); либо вызовите адаптер "
        "через call_adapter_api со всеми параметрами.",
    },
    "forward_fallback": {
        "zh-CN": "[合并转发不可用（平台不支持或发送失败），已按普通消息发送]",
        "zh-TW": "[合併轉發不可用（平台不支援或發送失敗），已按普通訊息發送]",
        "en": "[merged-forward unavailable (not supported by the platform or send failed); sent as a normal message]",
        "ja": "[まとめ転送不可（未対応または送信失敗）。通常メッセージで送信しました]",
        "ru": "[Пересылаемое сообщение недоступно (не поддерживается или сбой отправки); отправлено как обычное]",
    },
    "reload_name_required": {
        "zh-CN": "模块名不能为空",
        "zh-TW": "模組名不能為空",
        "en": "Module name is required",
        "ja": "モジュール名は必須です",
        "ru": "Нужно имя модуля",
    },
    "reload_unsupported": {
        "zh-CN": "当前框架版本不支持模块热加载（需要 sdk.module.reload）",
        "zh-TW": "目前框架版本不支援模組熱載入",
        "en": "This framework version does not support module hot reload (sdk.module.reload missing)",
        "ja": "このフレームワーク版はモジュールのホットリロードに対応していません",
        "ru": "Эта версия фреймворка не поддерживает горячую перезагрузку модулей",
    },
    "reload_ok": {
        "zh-CN": "模块 {name} 已热加载",
        "zh-TW": "模組 {name} 已熱載入",
        "en": "Module {name} hot-reloaded",
        "ja": "モジュール {name} をホットリロードしました",
        "ru": "Модуль {name} перезагружен",
    },
    "reload_returned_false": {
        "zh-CN": "reload 返回 False（检查模块名是否正确、导入是否报错）",
        "zh-TW": "reload 回傳 False（檢查模組名與匯入錯誤）",
        "en": "reload returned False (check the module name and import errors)",
        "ja": "reload が False を返しました（モジュール名とインポートエラーを確認）",
        "ru": "reload вернул False (проверьте имя модуля и ошибки импорта)",
    },
    "reload_failed": {
        "zh-CN": "模块 {name} 热加载失败：{error}",
        "zh-TW": "模組 {name} 熱載入失敗：{error}",
        "en": "Module {name} hot reload failed: {error}",
        "ja": "モジュール {name} のホットリロードに失敗：{error}",
        "ru": "Не удалось перезагрузить модуль {name}: {error}",
    },
    "services_none": {
        "zh-CN": "没有可列出的模块服务",
        "zh-TW": "沒有可列出的模組服務",
        "en": "No module services to list",
        "ja": "列挙できるモジュールサービスがありません",
        "ru": "Нет служб модулей для списка",
    },
    "web_query_required": {
        "zh-CN": "搜索关键词不能为空",
        "zh-TW": "搜尋關鍵詞不能為空",
        "en": "Search query is required",
        "ja": "検索語を入力してください",
        "ru": "Нужен поисковый запрос",
    },
    "web_url_required": {
        "zh-CN": "请给出完整的 http(s) URL",
        "zh-TW": "請提供完整的 http(s) URL",
        "en": "Provide a full http(s) URL",
        "ja": "http(s) の完全な URL を指定してください",
        "ru": "Укажите полный http(s) URL",
    },
    "web_url_blocked": {
        "zh-CN": "网页地址不可访问或不是公网地址，已拒绝读取",
        "zh-TW": "網頁位址無法存取或不是公網位址，已拒絕讀取",
        "en": "The page URL is unreachable or not a public address, so it was blocked",
        "ja": "ページの URL に到達できないか公開アドレスではないため、読み取りを拒否しました",
        "ru": "URL недоступен или указывает не на публичный адрес — чтение заблокировано",
    },
    "web_search_failed": {
        "zh-CN": "搜索失败（HTTP {status}）：稍后重试或换个关键词",
        "zh-TW": "搜尋失敗（HTTP {status}）：稍後重試或換個關鍵詞",
        "en": "Search failed (HTTP {status}): retry later or try different keywords",
        "ja": "検索に失敗しました（HTTP {status}）：後で再試行するか別のキーワードをお試しください",
        "ru": "Поиск не удался (HTTP {status}): повторите позже или измените запрос",
    },
    "web_search_header": {
        "zh-CN": "搜索结果（{query}）：",
        "zh-TW": "搜尋結果（{query}）：",
        "en": "Search results ({query}):",
        "ja": "検索結果（{query}）：",
        "ru": "Результаты поиска ({query}):",
    },
    "web_fetch_failed": {
        "zh-CN": "读取网页失败：{error}",
        "zh-TW": "讀取網頁失敗：{error}",
        "en": "Failed to fetch the page: {error}",
        "ja": "ページの取得に失敗：{error}",
        "ru": "Не удалось получить страницу: {error}",
    },
    "docs_disabled": {
        "zh-CN": "内置文档检索未启用（docs_builtin 关闭或初始化失败）",
        "zh-TW": "內建文件檢索未啟用（docs_builtin 關閉或初始化失敗）",
        "en": "Built-in docs search is disabled (docs_builtin off or init failed)",
        "ja": "組み込みドキュメント検索が無効です（docs_builtin オフまたは初期化失敗）",
        "ru": "Встроенный поиск по документации отключён (docs_builtin выкл. или сбой инициализации)",
    },
    "docs_empty": {
        "zh-CN": "没有找到与「{query}」相关的文档片段；换个关键词（API 名/模块名/报错原文）再试",
        "zh-TW": "找不到與「{query}」相關的文件片段；換個關鍵詞再試",
        "en": 'No documentation passages matched "{query}"; try a different keyword (API/module name or the error text)'
        "",
        "ja": "「{query}」に一致するドキュメントが見つかりません。別のキーワードで再試行してください",
        "ru": "Нет фрагментов документации по запросу «{query}»; попробуйте другое ключевое слово",
    },
    "docs_search_header": {
        "zh-CN": "ErisPulse 文档检索结果（用 read_erispulse_doc 读全文）：",
        "zh-TW": "ErisPulse 文件檢索結果（用 read_erispulse_doc 讀全文）：",
        "en": "ErisPulse documentation matches (read full text with read_erispulse_doc):",
        "ja": "ErisPulse ドキュメントの検索結果（全文は read_erispulse_doc）：",
        "ru": "Результаты поиска по документации ErisPulse (полный текст — read_erispulse_doc):",
    },
    "docs_refresh_done": {
        "zh-CN": "文档刷新完成：来源 {source}，版本 {version}，写入 {files} 个文件，错误：{error}",
        "zh-TW": "文件刷新完成：來源 {source}，版本 {version}，寫入 {files} 個檔案，錯誤：{error}",
        "en": "Docs refresh done: source {source}, version {version}, {files} files written, error: {error}",
        "ja": "ドキュメント更新完了：ソース {source}、バージョン {version}、{files} ファイル、エラー：{error}",
        "ru": "Документация обновлена: источник {source}, версия {version}, файлов {files}, ошибка: {error}",
    },
    "sensitive_read_denied": {
        "zh-CN": "该文件包含敏感配置，仅框架主人/管理员可读取。",
        "zh-TW": "該檔案包含敏感配置，僅框架主人/管理員可讀取。",
        "en": "This file contains sensitive configuration; only the framework master/admin can read it.",
        "ja": "このファイルには機密設定が含まれるため、オーナー/管理者のみ読み取れます。",
        "ru": "Файл содержит чувствительную конфигурацию; читать может только владелец/админ.",
    },
    "event_unavailable": {
        "zh-CN": "当前没有实时消息事件（网页端对话或定时任务触发）——本次触发的全部文本已在上下文里，直接使用即可。",
        "zh-TW": "目前沒有即時訊息事件（網頁端對話或定時任務觸發）——本次觸發的全部文本已在上下文裡，直接使用即可。",
        "en": "No live message event (dashboard chat or scheduled task) — the full text of this turn is already in the "
        "context, use it directly.",
        "ja": "現在ライブのメッセージイベントがありません（ウェブチャットまたは定時タスク）"
        "——このターンの全文はすでにコンテキスト内にあります。",
        "ru": "Нет живого события сообщения (веб-чат или запланированная задача) — весь текст этого хода уже в "
        "контексте.",
    },
    "subagent_system": {
        "zh-CN": "你是主智能体派出的子智能体，独立完成给定任务后汇报结论。任务：{task}\n要求：不向用户追问澄清；"
        "需要的探索、试错都在本会话内完成；最终回复只给结论与关键结果。若你直接向用户发送消息，"
        "第一条必须以「以下为子智能体的进度更新：」开头——让用户知道这是后台任务的更新而非主对话。",
        "zh-TW": "你是主智能體派出的子智能體，獨立完成給定任務後彙報結論。任務：{task}\n要求：不向使用者追問澄清；"
        "需要的探索、試錯都在本會話內完成；最終回覆只給結論與關鍵結果。若你直接向用戶發送訊息，"
        "第一條必須以「以下為子智能體的進度更新：」開頭——讓用戶知道這是後台任務的更新而非主對話。",
        "en": "You are a sub-agent dispatched by the main agent. Complete the given task independently and report the "
        "conclusion. Task: {task}\nRules: never ask the user for clarification; do all exploration and "
        "trial-and-error within this session; the final reply should contain only conclusions and key results. "
        "If you message the user directly (send_message), the first line must start with 'The following is an "
        "update from the sub-agent:' so the user knows it is a background-task update, not the main conversation."
        "",
        "ja": "あなたはメインエージェント派出のサブエージェントです。"
        "与えられたタスクを独立に完了し結論を報告してください。タスク：{task}\n規則：ユーザーに確認を求めない。"
        "探索と試行錯誤はこのセッション内で行う。最終返答は結論と重要な結果のみ。ユーザーへ直接送信する場合、"
        "最初の行は必ず「以下はサブエージェントからの進捗更新です：」で始めてください。",
        "ru": "Вы суб-агент, отправленный основным агентом. Самостоятельно выполните задачу и сообщите вывод. Задача: "
        "{task}\nПравила: не задавайте пользователю уточняющих вопросов; весь поиск и пробы — внутри этой сессии;"
        " финальный ответ — только выводы и ключевые результаты. Если вы отправляете сообщение пользователю "
        "напрямую, первая строка должна начинаться с «Далее — обновление от суб-агента:», чтобы пользователь "
        "знал, что это обновление фоновой задачи.",
    },
    "subagent_no_nest": {
        "zh-CN": "子智能体内不能再派生子智能体。",
        "zh-TW": "子智能體內不能再派生子智能體。",
        "en": "A sub-agent cannot spawn further sub-agents.",
        "ja": "サブエージェントの中でさらにサブエージェントを派生できません。",
        "ru": "Суб-агент не может порождать дальнейших суб-агентов.",
    },
    "subagent_background_started": {
        "zh-CN": "已转后台执行（子智能体会话 {session}）。完成时会自动把结果带回本会话，你现在可以继续聊别的。",
        "zh-TW": "已轉後台執行（子智能體會話 {session}）。完成時會自動把結果帶回本會話，你現在可以繼續聊別的。",
        "en": "Moved to background (sub-agent session {session}). The result will be delivered back into this chat "
        "automatically when done; you can keep chatting meanwhile.",
        "ja": "バックグラウンドで実行中（サブエージェントセッション {session}）。"
        "完了時に結果を自動でこのチャットへ返します。待ちながら他の話もできます。",
        "ru": "Переведено в фон (сессия суб-агента {session}). Результат будет автоматически доставлен в этот чат по "
        "завершении; можете продолжать общаться.",
    },
    "subagent_send_header": {
        "zh-CN": "以下为子智能体的进度更新：",
        "zh-TW": "以下為子智能體的進度更新：",
        "en": "The following is an update from the sub-agent:",
        "ja": "以下はサブエージェントからの進捗更新です：",
        "ru": "Далее — обновление от суб-агента:",
    },
    "subagent_meta": {
        "zh-CN": "（子智能体会话 {session} · {tools} 次工具调用 · {ms}ms，过程可在会话页查看）",
        "zh-TW": "（子智能體會話 {session} · {tools} 次工具呼叫 · {ms}ms，過程可在會話頁查看）",
        "en": "(sub-agent session {session} · {tools} tool calls · {ms}ms; full history viewable in the sessions page)",
        "ja": "（サブエージェントセッション {session} · ツール呼び出し {tools} 回 · {ms}ms。"
        "履歴はセッションページで閲覧可）",
        "ru": "(сессия суб-агента {session} · {tools} вызовов инструментов · {ms}ms; история доступна на странице "
        "сессий)",
    },
    "platform_method_unsupported": {
        "zh-CN": "平台 {platform} 不支持 {method}，可用方法：{methods}",
        "zh-TW": "平台 {platform} 不支援 {method}，可用方法：{methods}",
        "en": "Platform {platform} does not support {method}. Available: {methods}",
        "ja": "プラットフォーム {platform} は {method} 未対応。利用可能：{methods}",
        "ru": "Платформа {platform} не поддерживает {method}. Доступно: {methods}",
    },
    "sent_as_forward": {
        "zh-CN": "[已作为合并转发消息发送：{summary}]",
        "zh-TW": "[已作為合併轉發訊息傳送：{summary}]",
        "en": "[Sent as a merged-forward message: {summary}]",
        "ja": "[まとめ転送として送信しました：{summary}]",
        "ru": "[Отправлено как пересылаемое сообщение: {summary}]",
    },
    "send_method_used": {
        "zh-CN": "[发送方式: {method}]",
        "zh-TW": "[傳送方式: {method}]",
        "en": "[Sent via: {method}]",
        "ja": "[送信方式: {method}]",
        "ru": "[Способ отправки: {method}]",
    },
    "senddsl_method_missing": {
        "zh-CN": "SendDSL 方法不存在: {error}（用 list_platforms 查看平台支持的方法）",
        "zh-TW": "SendDSL 方法不存在: {error}（用 list_platforms 查看平台支援的方法）",
        "en": "SendDSL method not found: {error} (use list_platforms to see supported methods)",
        "ja": "SendDSL メソッドが見つかりません: {error}（list_platforms で確認）",
        "ru": "Метод SendDSL не найден: {error} (см. list_platforms)",
    },
    "senddsl_failed": {
        "zh-CN": "SendDSL 调用失败: {error}",
        "zh-TW": "SendDSL 呼叫失敗: {error}",
        "en": "SendDSL call failed: {error}",
        "ja": "SendDSL 呼び出し失敗: {error}",
        "ru": "Сбой вызова SendDSL: {error}",
    },
    "request_action_invalid": {
        "zh-CN": "不支持的操作: {action}（可用 accept / reject）",
        "zh-TW": "不支援的操作: {action}（可用 accept / reject）",
        "en": "Unsupported action: {action} (accept / reject)",
        "ja": "未対応の操作: {action}（accept / reject）",
        "ru": "Неподдерживаемое действие: {action} (accept / reject)",
    },
    "request_failed": {
        "zh-CN": "请求处理失败: {error}",
        "zh-TW": "請求處理失敗: {error}",
        "en": "Request handling failed: {error}",
        "ja": "リクエスト処理に失敗: {error}",
        "ru": "Не удалось обработать запрос: {error}",
    },
    "request_platform_rejected": {
        "zh-CN": "平台拒绝了该操作",
        "zh-TW": "平台拒絕了該操作",
        "en": "The platform rejected this action",
        "ja": "プラットフォームが操作を拒否しました",
        "ru": "Платформа отклонила это действие",
    },
    "skills_not_found": {
        "zh-CN": "技能不存在: {name}",
        "zh-TW": "技能不存在: {name}",
        "en": "Skill not found: {name}",
        "ja": "スキルが見つかりません: {name}",
        "ru": "Навык не найден: {name}",
    },
    "skills_no_body": {
        "zh-CN": "技能 {name} 没有正文内容",
        "zh-TW": "技能 {name} 沒有正文內容",
        "en": "Skill {name} has no body",
        "ja": "スキル {name} に本文がありません",
        "ru": "У навыка {name} нет содержимого",
    },
    "skills_none_enabled": {
        "zh-CN": "没有可用技能",
        "zh-TW": "沒有可用技能",
        "en": "No skills available",
        "ja": "利用可能なスキルはありません",
        "ru": "Нет доступных навыков",
    },
    "skill_saved": {
        "zh-CN": "技能 {name} 已保存（可随时用 load_skill 加载）",
        "zh-TW": "技能 {name} 已保存（可隨時用 load_skill 載入）",
        "en": "Skill {name} saved (loadable anytime via load_skill)",
        "ja": "スキル {name} を保存しました（load_skill でいつでも読み込み可能）",
        "ru": "Навык {name} сохранён (можно загрузить через load_skill)",
    },
    "send_need_content": {
        "zh-CN": "text / image_url / audio_path / file_path / file_id 至少提供一个",
        "zh-TW": "text / image_url / audio_path / file_path / file_id 至少提供一個",
        "en": "Provide at least one of text / image_url / audio_path / file_path / file_id",
        "ja": "text / image_url / audio_path / file_path / file_id のいずれかを指定してください",
        "ru": "Укажите хотя бы одно: text / image_url / audio_path / file_path / file_id",
    },
    "target_type_invalid": {
        "zh-CN": "target_type 仅支持 user / group / channel",
        "zh-TW": "target_type 僅支援 user / group / channel",
        "en": "target_type must be user / group / channel",
        "ja": "target_type は user / group / channel のみ対応",
        "ru": "target_type: только user / group / channel",
    },
    "adapter_not_found": {
        "zh-CN": "平台适配器不存在: {platform}",
        "zh-TW": "平台適配器不存在: {platform}",
        "en": "Platform adapter not found: {platform}",
        "ja": "プラットフォームアダプタが存在しません: {platform}",
        "ru": "Адаптер платформы не найден: {platform}",
    },
    "adapter_not_found_suggest": {
        "zh-CN": "平台适配器不存在: {platform}。当前已注册的平台：{available}。{suggest}",
        "zh-TW": "平台適配器不存在: {platform}。目前已知冊的平台：{available}。{suggest}",
        "en": "Platform adapter not found: {platform}. Registered platforms: {available}. {suggest}",
        "ja": "プラットフォームアダプタが存在しません: {platform}。登録済みプラットフォーム: {available}。{suggest}",
        "ru": "Адаптер платформы не найден: {platform}. Зарегистрированные платформы: {available}. {suggest}",
    },
    "send_undeliverable": {
        "zh-CN": "发送失败（不可送达）：{platform}/{target_type}/{target_id} "
        "的对方不是机器人的好友或目标不存在——换任何发送方法都不会成功。错误：{error}。请与用户确认目标平台和 "
        "ID 是否正确（可用 list_platforms 核对平台名），或改为在当前会话直接回复",
        "zh-TW": "傳送失敗（不可送達）：{platform}/{target_type}/{target_id} "
        "的對方不是機器人的好友或目標不存在——換任何傳送方法都不會成功。錯誤：{error}。"
        "請與使用者確認目標平台和 ID 是否正確（可用 list_platforms 核對平台名），或改為在目前會話直接回覆",
        "en": "Send failed (undeliverable): the target {platform}/{target_type}/{target_id} is not a friend of the bot "
        "or does not exist — no send method will succeed. Error: {error}. Confirm the platform and id with the "
        "user (verify via list_platforms), or just reply in the current session instead",
        "ja": "送信失敗（配達不能）：{platform}/{target_type}/{target_id} "
        "の相手はボットの好友でないか存在しません——送信方法を変えても成功しません。エラー: {error}。"
        "プラットフォーム名と ID を list_platforms で確認し、"
        "正しくなければ現在のセッションへの返信に切り替えてください",
        "ru": "Отправка не удалась (недоставляемо): цель {platform}/{target_type}/{target_id} не является другом бота "
        "или не существует — смена метода не поможет. Ошибка: {error}. Уточните платформу и ID (проверьте через "
        "list_platforms) либо ответьте в текущей сессии",
    },
    "send_no_session_target": {
        "zh-CN": "当前不是可发送的平台会话，无法确定缺省目标：请明确提供 platform / target_type / "
        "target_id（平台名可用 list_platforms 查询）",
        "zh-TW": "目前不是可傳送的平台會話，無法確定缺省目標：請明確提供 platform / target_type / "
        "target_id（平台名可用 list_platforms 查詢）",
        "en": "Current context is not a sendable platform session, so no default target exists: provide platform / "
        "target_type / target_id explicitly (check list_platforms for the name)",
        "ja": "現在のコンテキストは送信可能なプラットフォームセッションではないため、既定の宛先がありません：platform "
        "/ target_type / target_id を明示してください（プラットフォーム名は list_platforms で確認）",
        "ru": "Текущий контекст — не платформенная сессия, цель по умолчанию недоступна: укажите platform / "
        "target_type / target_id явно (имя платформы — через list_platforms)",
    },
    "adapter_suggest": {
        "zh-CN": "你是不是想用「{suggestion}」？",
        "zh-TW": "你是不是想用「{suggestion}」？",
        "en": "Did you mean '{suggestion}'?",
        "ja": "「{suggestion}」のことですか？",
        "ru": "Возможно, вы имели в виду '{suggestion}'?",
    },
    "takeover_already": {
        "zh-CN": "该会话已处于接管状态",
        "zh-TW": "該會話已處於接管狀態",
        "en": "This session is already taken over",
        "ja": "このセッションは既に接管中です",
        "ru": "Эта сессия уже под контролем",
    },
    "takeover_busy": {
        "zh-CN": "会话正被其他模块占用，接管失败",
        "zh-TW": "會話正被其他模組佔用，接管失敗",
        "en": "Session is occupied by another module, takeover failed",
        "ja": "セッションは他モジュールが占有中のため接管できません",
        "ru": "Сессия занята другим модулем, перехват не удался",
    },
    "takeover_done": {
        "zh-CN": "已接管会话 {chat_key}，持续 {minutes} 分钟；期间所有消息由智能体优先处理",
        "zh-TW": "已接管會話 {chat_key}，持續 {minutes} 分鐘；期間所有訊息由智慧代理優先處理",
        "en": "Session {chat_key} taken over for {minutes} minutes; all messages are handled by the agent first",
        "ja": "セッション {chat_key} を {minutes} 分間接管しました。全メッセージをエージェントが優先処理します",
        "ru": "Сессия {chat_key} под контролем на {minutes} мин; все сообщения обрабатывает агент",
    },
    "takeover_not_active": {
        "zh-CN": "该会话未处于接管状态",
        "zh-TW": "該會話未處於接管狀態",
        "en": "This session is not taken over",
        "ja": "このセッションは接管されていません",
        "ru": "Эта сессия не под контролем",
    },
    "takeover_released": {
        "zh-CN": "已释放会话 {chat_key}",
        "zh-TW": "已釋放會話 {chat_key}",
        "en": "Session {chat_key} released",
        "ja": "セッション {chat_key} を解放しました",
        "ru": "Сессия {chat_key} освобождена",
    },
    "computer_denied": {
        "zh-CN": "当前安全级别 strict 禁止执行命令",
        "zh-TW": "目前安全級別 strict 禁止執行命令",
        "en": "Command execution is disabled at security level strict",
        "ja": "セキュリティレベル strict ではコマンド実行は禁止です",
        "ru": "На уровне strict выполнение команд запрещено",
    },
    "code_denied": {
        "zh-CN": "当前安全级别 strict 禁止执行代码",
        "zh-TW": "目前安全級別 strict 禁止執行程式碼",
        "en": "Code execution is disabled at security level strict",
        "ja": "セキュリティレベル strict ではコード実行は禁止です",
        "ru": "На уровне strict выполнение кода запрещено",
    },
    "path_not_allowed": {
        "zh-CN": "路径不在白名单内: {path}",
        "zh-TW": "路徑不在白名單內: {path}",
        "en": "Path is outside the allowed directories: {path}",
        "ja": "パスが許可ディレクトリ外です: {path}",
        "ru": "Путь вне разрешённых каталогов: {path}",
    },
    "file_not_found": {
        "zh-CN": "文件不存在: {path}",
        "zh-TW": "檔案不存在: {path}",
        "en": "File not found: {path}",
        "ja": "ファイルが見つかりません: {path}",
        "ru": "Файл не найден: {path}",
    },
    "file_too_large": {
        "zh-CN": "文件过大，仅读取前 {limit} 字节",
        "zh-TW": "檔案過大，僅讀取前 {limit} 位元組",
        "en": "File too large, reading first {limit} bytes only",
        "ja": "ファイルが大きすぎます。先頭 {limit} バイトのみ読み込み",
        "ru": "Файл слишком велик, читаю первые {limit} байт",
    },
    "write_done": {
        "zh-CN": "已写入 {path}（{bytes} 字节）",
        "zh-TW": "已寫入 {path}（{bytes} 位元組）",
        "en": "Written {path} ({bytes} bytes)",
        "ja": "{path} に書き込みました（{bytes} バイト）",
        "ru": "Записано {path} ({bytes} байт)",
    },
    "command_blocked": {
        "zh-CN": "命令命中黑名单，已拒绝执行: {command}",
        "zh-TW": "命令命中黑名單，已拒絕執行: {command}",
        "en": "Command matches the blocklist and was rejected: {command}",
        "ja": "コマンドがブラックリストに一致し拒否されました: {command}",
        "ru": "Команда в чёрном списке, выполнение отклонено: {command}",
    },
    "command_finished": {
        "zh-CN": "命令执行完成，退出码 {code}",
        "zh-TW": "命令執行完成，退出碼 {code}",
        "en": "Command finished, exit code {code}",
        "ja": "コマンド完了、終了コード {code}",
        "ru": "Команда завершена, код выхода {code}",
    },
    "confirm_prompt": {
        "zh-CN": "以下操作存在风险，回复「确认」执行，回复其他内容取消：\n{content}",
        "zh-TW": "以下操作存在風險，回覆「確認」執行，回覆其他內容取消：\n{content}",
        "en": 'This operation is risky. Reply "confirm" to proceed, anything else cancels:\n{content}',
        "ja": "以下の操作はリスクがあります。「確認」と返信で実行、他の返信でキャンセル：\n{content}",
        "ru": "Операция рискованна. Ответьте «подтвердить» для запуска, иначе отмена:\n{content}",
    },
    "confirm_declined": {
        "zh-CN": "确认超时或被拒绝，操作已取消",
        "zh-TW": "確認逾時或被拒絕，操作已取消",
        "en": "Confirmation timed out or declined, operation cancelled",
        "ja": "確認がタイムアウトまたは拒否され、操作を取り消しました",
        "ru": "Подтверждение не получено, операция отменена",
    },
    "memory_empty": {
        "zh-CN": "还没有任何记忆",
        "zh-TW": "還沒有任何記憶",
        "en": "No memories stored yet",
        "ja": "まだ記憶がありません",
        "ru": "Память пока пуста",
    },
    "task_created": {
        "zh-CN": "任务已创建 [{id}]，下次触发 {next}",
        "zh-TW": "任務已建立 [{id}]，下次觸發 {next}",
        "en": "Task created [{id}], next run {next}",
        "ja": "タスク作成 [{id}]、次回実行 {next}",
        "ru": "Задача создана [{id}], следующий запуск {next}",
    },
    "task_cancelled": {
        "zh-CN": "任务已取消 [{id}]",
        "zh-TW": "任務已取消 [{id}]",
        "en": "Task cancelled [{id}]",
        "ja": "タスクをキャンセルしました [{id}]",
        "ru": "Задача отменена [{id}]",
    },
    "task_sys_edit_hint": {
        "zh-CN": "系统内置任务由配置管理，不能直接编辑。请用 manage_config 修改 {config}（小时数，0 关闭）",
        "zh-TW": "系統內建任務由配置管理，不能直接編輯。請用 manage_config 修改 {config}（小時數，0 關閉）",
        "en": "Built-in tasks are config-managed and cannot be edited directly. Use manage_config to change {config} "
        "(hours, 0 disables)",
        "ja": "システム内蔵タスクは設定で管理されており、直接編集できません。manage_config で {config} "
        "を変更してください（時間、0 で無効）",
        "ru": "Встроенные задачи управляются конфигом и не редактируются напрямую. Измените {config} через "
        "manage_config (часы, 0 — выкл)",
    },
    "kb_empty": {
        "zh-CN": "知识库中还没有相关内容。",
        "zh-TW": "知識庫中還沒有相關內容。",
        "en": "The knowledge base has nothing relevant yet.",
        "ja": "ナレッジベースに関連する内容はまだありません。",
        "ru": "В базе знаний пока нет подходящего содержимого.",
    },
    "schedule_invalid": {
        "zh-CN": "时间格式无法识别: {error}",
        "zh-TW": "時間格式無法識別: {error}",
        "en": "Unrecognized schedule format: {error}",
        "ja": "スケジュール形式を認識できません: {error}",
        "ru": "Неизвестный формат расписания: {error}",
    },
    "image_type_unsupported": {
        "zh-CN": "不是可识别的图片文件: {path}（支持 png/jpg/jpeg/gif/webp/bmp）",
        "zh-TW": "不是可識別的圖片檔案: {path}（支援 png/jpg/jpeg/gif/webp/bmp）",
        "en": "Not a recognized image file: {path} (png/jpg/jpeg/gif/webp/bmp supported)",
        "ja": "認識できる画像ファイルではありません: {path}（png/jpg/jpeg/gif/webp/bmp に対応）",
        "ru": "Файл не распознан как изображение: {path} (поддерживаются png/jpg/jpeg/gif/webp/bmp)",
    },
    "image_too_large": {
        "zh-CN": "图片过大（超过 8MB）: {path}",
        "zh-TW": "圖片過大（超過 8MB）: {path}",
        "en": "Image too large (over 8MB): {path}",
        "ja": "画像が大きすぎます（8MB 超）: {path}",
        "ru": "Изображение слишком велико (более 8МБ): {path}",
    },
    "render_unavailable": {
        "zh-CN": "未安装 Takumi 渲染扩展，无法把 HTML 渲染为图片。可改用合并转发承载长文本。",
        "zh-TW": "未安裝 Takumi 渲染擴充，無法把 HTML 渲染為圖片。可改用合併轉發承載長文字。",
        "en": "The Takumi rendering extension is not installed; cannot render HTML to an image. Use a merged-forward "
        "message for long text instead.",
        "ja": "Takumi レンダリング拡張が未インストールのため、HTML を画像にできません。"
        "長文はまとめ転送をご利用ください。",
        "ru": "Расширение рендеринга Takumi не установлено; HTML нельзя преобразовать в изображение. Для длинного "
        "текста используйте пересылаемое сообщение.",
    },
    "render_need_html": {
        "zh-CN": "html 参数不能为空",
        "zh-TW": "html 參數不能為空",
        "en": "html parameter is required",
        "ja": "html パラメータは必須です",
        "ru": "Параметр html обязателен",
    },
    "handover_active_now": {
        "zh-CN": "会话让渡已开始（子会话 {session}，模型 {model}，触发 {listen}）。"
        "请立刻用符合当前对话的口吻说一段自然的交接词，宣告角色/任务开始——这就是你本轮的回复内容，"
        "说完本轮即自然结束；后续消息由该角色直接接管回复。",
        "zh-TW": "會話讓渡已開始（子會話 {session}，模型 {model}，觸發 {listen}）。"
        "請立刻用符合當前對話的口吻說一段自然的交接詞，宣告角色/任務開始——這就是你本輪的回覆內容，"
        "說完本輪即自然結束；後續訊息由該角色直接接管回覆。",
        "en": "Handover started (stand-in session {session}, model {model}, trigger {listen}). Right now, in THIS "
        "reply, say a natural in-context transition line announcing the role/scene has begun — that is your "
        "whole reply for this turn; afterwards the stand-in answers messages directly.",
        "ja": "譲渡を開始しました（サブセッション {session}、モデル {model}、トリガー {listen}）。今の返信で、"
        "文脈に合う自然な受け渡しの一言でロール/シーンの開始を宣言してください（それがこのターンの返信のすべてで"
        "す）。以降のメッセージは代替エージェントが直接返信します。",
        "ru": "Передача начата (сессия замены {session}, модель {model}, триггер {listen}). В ЭТОМ ответе скажите "
        "естественную переходную фразу, объявляющую начало роли/сцены — это весь ваш ответ в этом ходу; далее "
        "сообщения отвечает замена напрямую.",
    },
    "handover_no_nested": {
        "zh-CN": "让渡/子智能体会话内不能再发起让渡。",
        "zh-TW": "讓渡/子智能體會話內不能再發起讓渡。",
        "en": "A handover cannot be started inside a stand-in or sub-agent session.",
        "ja": "譲渡中やサブエージェントのセッション内でさらに譲渡を開始することはできません。",
        "ru": "Нельзя начать передачу внутри сессии замены или суб-агента.",
    },

    "flow_saved": {
        "zh-CN": "流程 {id} 已保存（{nodes} 个节点）",
        "zh-TW": "流程 {id} 已儲存（{nodes} 個節點）",
        "en": "Flow {id} saved ({nodes} nodes)",
        "ja": "フロー {id} を保存しました（{nodes} ノード）",
        "ru": "Поток {id} сохранён (узлов: {nodes})",
    },
    "flow_deleted": {
        "zh-CN": "流程 {id} 已删除",
        "zh-TW": "流程 {id} 已刪除",
        "en": "Flow {id} deleted",
        "ja": "フロー {id} を削除しました",
        "ru": "Поток {id} удалён",
    },
    "flow_not_found": {
        "zh-CN": "流程 {id} 不存在",
        "zh-TW": "流程 {id} 不存在",
        "en": "Flow {id} not found",
        "ja": "フロー {id} は存在しません",
        "ru": "Поток {id} не найден",
    },
    "role_saved": {
        "zh-CN": "角色 {id} 已保存",
        "zh-TW": "角色 {id} 已儲存",
        "en": "Role {id} saved",
        "ja": "ロール {id} を保存しました",
        "ru": "Роль {id} сохранена",
    },
    "role_deleted": {
        "zh-CN": "角色 {id} 已删除",
        "zh-TW": "角色 {id} 已刪除",
        "en": "Role {id} deleted",
        "ja": "ロール {id} を削除しました",
        "ru": "Роль {id} удалена",
    },
    "role_not_found": {
        "zh-CN": "角色 {id} 不存在",
        "zh-TW": "角色 {id} 不存在",
        "en": "Role {id} not found",
        "ja": "ロール {id} は存在しません",
        "ru": "Роль {id} не найдена",
    },
    "flow_run_finished": {
        "zh-CN": "流程 {id} 执行完成（运行 {run_id}）：",
        "zh-TW": "流程 {id} 執行完成（運行 {run_id}）：",
        "en": "Flow {id} finished (run {run_id}):",
        "ja": "フロー {id} の実行が完了しました（実行 {run_id}）：",
        "ru": "Поток {id} завершён (запуск {run_id}):",
    },
}
