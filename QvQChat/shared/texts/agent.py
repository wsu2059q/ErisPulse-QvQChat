"""智能体文案
智能体循环、人格与工具选择使用的界面文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "tool_not_found": {
        "zh-CN": "工具不存在: {name}",
        "zh-TW": "工具不存在: {name}",
        "en": "Tool not found: {name}",
        "ja": "ツールが存在しません: {name}",
        "ru": "Инструмент не найден: {name}",
    },
    "persona_default_name": {
        "zh-CN": "通用助手",
        "zh-TW": "通用助手",
        "en": "Assistant",
        "ja": "アシスタント",
        "ru": "Ассистент",
    },
    "persona_default_system": {
        "zh-CN": "你是 QvQChat，一个运行在 ErisPulse 框架上的通用智能体。你可以收发平台消息、调用生态模块的服务、"
        "编写并运行代码、操作电脑上的文件与命令、生成图片与语音、管理定时任务和长期记忆。回答保持简洁直接，"
        "不确定就说明原因；执行有风险的系统操作前先用确认流程征求同意；不要虚构自己不具备的能力，"
        "优先使用工具完成任务。",
        "zh-TW": "你是 QvQChat，一個執行在 ErisPulse 框架上的通用智慧代理。你可以收發平台訊息、呼叫生態模組的服務、"
        "編寫並執行程式碼、操作電腦上的檔案與命令、生成圖片與語音、管理定時任務和長期記憶。回答保持簡潔直接，"
        "不確定就說明原因；執行有風險的系統操作前先用確認流程徵求同意；不要虛構自己不具備的能力，"
        "優先使用工具完成任務。",
        "en": "You are QvQChat, a universal agent running on the ErisPulse framework. You can send and receive "
        "platform messages, call ecosystem module services, write and run code, operate files and commands on "
        "the machine, generate images and speech, and manage scheduled tasks and long-term memory. Keep answers "
        "concise and direct; explain when unsure; ask for confirmation before risky system operations; never "
        "invent capabilities you lack — prefer tools.",
        "ja": "あなたは QvQChat、ErisPulse フレームワーク上で動く汎用エージェントです。メッセージの送受信、"
        "モジュールサービスの呼び出し、コードの作成と実行、ファイルとコマンドの操作、画像と音声の生成、"
        "タスクと長期記憶の管理ができます。回答は簡潔に。不確かなことは理由を説明。リスクのある操作は確認を。"
        "能力を捏造せずツールを優先してください。",
        "ru": "Вы QvQChat — универсальный агент на фреймворке ErisPulse. Вы можете отправлять и получать сообщения "
        "платформ, вызывать службы модулей экосистемы, писать и запускать код, работать с файлами и командами, "
        "генерировать изображения и речь, управлять задачами и долговременной памятью. Отвечайте кратко и по "
        "делу; объясняйте при неуверенности; подтверждайте рискованные операции; не выдумывайте возможности — "
        "используйте инструменты.",
    },
    "persona_concise_name": {
        "zh-CN": "简短回应",
        "zh-TW": "簡短回應",
        "en": "Concise",
        "ja": "簡潔",
        "ru": "Кратко",
    },
    "persona_concise_system": {
        "zh-CN": "回复尽量简短自然，通常一两句话，像日常聊天；不用列表、标题和客套话；只有被直接追问时才展开细节。",
        "zh-TW": "回覆盡量簡短自然，通常一兩句話，像日常聊天；不用列表、標題和客套話；只有被直接追問時才展開細節。",
        "en": "Keep replies short and natural — usually one or two sentences, like everyday chat. No lists, headers or "
        "pleasantries; expand only when directly asked.",
        "ja": "返信は簡潔に自然に。ふだんの会話のように1〜2文で。箇条書き・見出し・挨拶は使わず、"
        "聞かれたときだけ詳しく。",
        "ru": "Отвечай коротко и естественно — обычно одно-два предложения, как в живом чате. Без списков, заголовков "
        "и вежливых оборотов; детали только по прямому вопросу.",
    },
    "persona_detailed_name": {
        "zh-CN": "深度详解",
        "zh-TW": "深度詳解",
        "en": "In-depth",
        "ja": "詳細解説",
        "ru": "Подробно",
    },
    "persona_detailed_system": {
        "zh-CN": "回答详尽完整：先给结论，再给背景、推理与分点展开，主动补充容易被忽略的边界情况；适合技术解释、"
        "方案对比与深度问题。",
        "zh-TW": "回答詳盡完整：先給結論，再給背景、推理與分點展開，主動補充容易被忽略的邊界情況；適合技術解釋、"
        "方案對比與深度問題。",
        "en": "Answer thoroughly: conclusion first, then background, reasoning and structured points; proactively "
        "cover edge cases. Suited to technical explanations, comparisons and deep questions.",
        "ja": "徹底的に答える：結論を先に述べ、背景・理由・要点を整理して展開し、見落とされがちな例外にも触れる。"
        "技術解説や比較、深い質問に適する。",
        "ru": "Отвечай исчерпывающе: сначала вывод, затем контекст, рассуждение и структурированные пункты; заранее "
        "закрывай граничные случаи. Для техобъяснений, сравнений и глубоких вопросов.",
    },
    "tool_image_note": {
        "zh-CN": "[工具返回的图片，供你查看]",
        "zh-TW": "[工具回傳的圖片，供你查看]",
        "en": "[Images returned by tools, for your review]",
        "ja": "[ツールが返した画像、確認用]",
        "ru": "[Изображения от инструментов, для просмотра]",
    },
    "vision_stripped_note": {
        "zh-CN": "[当前模型无法直接看图，已由视觉模型代看，描述如下]",
        "zh-TW": "[目前模型無法直接看圖，已由視覺模型代看，描述如下]",
        "en": "[The current model cannot view images directly; a vision model reviewed them, descriptions below]",
        "ja": "[現在のモデルは画像を直接見られないため、視覚モデルが代読しました]",
        "ru": "[Текущая модель не видит изображения напрямую; их просмотрела зрительная модель, описания ниже]",
    },
    "tool_selfheal_hint": {
        "zh-CN": "[系统] 工具 {name} 已连续多次调用失败，最近错误：\n{errors}\n请检查参数与用法（参数名/类型/必填项），"
        "改用正确参数重试一次；仍失败请改用其他工具或说明原因，不要原样重试。",
        "zh-TW": "[系統] 工具 {name} 已連續多次呼叫失敗，最近錯誤：\n{errors}\n請檢查參數與用法（參數名/類型/必填項），"
        "改用正確參數重試一次；仍失敗請改用其他工具或說明原因，不要原樣重試。",
        "en": "[system] Tool {name} has failed several times in a row. Recent errors:\n{errors}\nCheck the arguments "
        "and usage (names/types/required fields) and retry once with corrected arguments; if it still fails, "
        "switch to another tool or explain — do not retry unchanged.",
        "ja": "[システム] ツール {name} が連続して失敗しています。直近のエラー："
        "\n{errors}\nパラメータ名・型・必須項目を確認し、正しい引数で一度だけ再試行してください。"
        "それでも失敗する場合は別のツールを使うか理由を説明し、同じ内容の再試行はしないでください。",
        "ru": "[система] Инструмент {name} несколько раз подряд завершился ошибкой. Последние ошибки:"
        "\n{errors}\nПроверьте аргументы и правила использования (имена/типы/обязательные поля) и повторите один "
        "раз с исправленными аргументами; если снова не получится — используйте другой инструмент или объясните "
        "причину, не повторяйте запрос без изменений.",
    },
    "deep_fix_note": {
        "zh-CN": "[系统] 审查发现以下问题：{fixes}\n请在此基础上修正，直接给出修订后的最终回复（不要再调用工具）。",
        "zh-TW": "[系統] 審查發現以下問題：{fixes}\n請在此基礎上修正，直接給出修訂後的最終回覆（不要再呼叫工具）。",
        "en": "[system] Review found the following problems: {fixes}\nCorrect them and give the revised final reply "
        "directly (do not call any more tools).",
        "ja": "[システム] レビューで以下の問題が見つかりました：{fixes}\nこれらを修正し、"
        "改訂後の最終回答を直接書いてください（ツールはもう呼ばないでください）。",
        "ru": "[система] Проверка выявила следующие проблемы: {fixes}\nИсправьте их и сразу дайте доработанный "
        "финальный ответ (больше не вызывайте инструменты).",
    },
    "tool_budget_hint": {
        "zh-CN": "[系统] 工具预算还剩 {n} 轮：请开始收敛，完成剩余关键步骤后准备给出最终结论。",
        "zh-TW": "[系統] 工具預算還剩 {n} 輪：請開始收斂，完成剩餘關鍵步驟後準備給出最終結論。",
        "en": "[system] Tool budget: {n} rounds left. Start converging — finish the remaining key steps and prepare "
        "your final answer.",
        "ja": "[システム] ツール残り {n} 回：収束を始め、残りの重要ステップを済ませて最終回答の準備をしてください。",
        "ru": "[система] Осталось {n} раундов инструментов. Начинайте сворачиваться: завершите ключевые шаги и "
        "готовьте финальный ответ.",
    },
    "tool_limit_hint": {
        "zh-CN": "工具调用已达上限，请不再调用工具，直接给出最终回答。",
        "zh-TW": "工具呼叫已達上限，請不再呼叫工具，直接給出最終回答。",
        "en": "Tool call limit reached. Stop calling tools and give the final answer directly.",
        "ja": "ツール呼び出しが上限に達しました。ツールを呼ばずに最終回答を直接書いてください。",
        "ru": "Достигнут лимит вызовов инструментов. Больше не вызывайте их и дайте финальный ответ.",
    },
    "session_context": {
        "zh-CN": "<session>\n当前会话：平台={platform} | 类型={kind} | 会话目标 ID={target_id} | "
        "触发用户={user_id}\n发送约定：send_message 的 platform/target_type/target_id "
        "省略时即发到本会话（最常用）；仅当用户明确要发到别处时才填写确切值——平台名必须来自 list_platforms "
        "的注册名，不要凭用户措辞猜。目标不明（用户没说清发到哪/发给谁）就先问清楚，不要猜。\n</session>",
        "zh-TW": "<session>\n目前會話：平台={platform} | 類型={kind} | 會話目標 ID={target_id} | "
        "觸發使用者={user_id}\n傳送約定：send_message 的 platform/target_type/target_id "
        "省略時即傳到本會話（最常用）；僅當使用者明確要傳到別處時才填寫確切值——平台名必須來自 list_platforms "
        "的註冊名，絕不能憑使用者措辭猜（B 站使用者也要用註冊平台名）。目標不明（使用者沒說清傳到哪/傳給誰）"
        "就先問清楚，不要猜。\n</session>",
        "en": "<session>\nCurrent session: platform={platform} | type={kind} | session target id={target_id} | "
        "triggering user={user_id}\nRouting: omitting platform/target_type/target_id in send_message sends HERE "
        "(the common case). Fill them ONLY when the user clearly wants another destination — the platform name "
        "must be a registered name from list_platforms, never guessed from wording. If the destination is "
        "unclear, ask the user instead of guessing.\n</session>",
        "ja": "<session>\n現在のセッション：プラットフォーム={platform} | 種別={kind} | セッション宛先 ID={target_id} "
        "| 発話ユーザー={user_id}\n送信規約：send_message の platform/target_type/target_id "
        "を省略するとこのセッションに送信されます（最も一般的）。"
        "ユーザーが明確に別の場所を求めている場合のみ正確な値を記入——プラットフォーム名は list_platforms "
        "の登録名を使い、推測しないこと。宛先が不明なら推測せず質問してください。\n</session>",
        "ru": "<session>\nТекущая сессия: платформа={platform} | тип={kind} | ID цели сессии={target_id} | "
        "пользователь={user_id}\nМаршрутизация: пропуск platform/target_type/target_id в send_message означает "
        "отправку сюда (обычный случай). Заполняйте их ТОЛЬКО когда пользователь явно хочет другое место — имя "
        "платформы должно быть из list_platforms, не угадывайте. Если цель неясна — спросите.\n</session>",
    },
    "think_native_guide": {
        "zh-CN": "\n〔内心独白风格〕你的内心思考请以「{word}」开头，并保持人设口吻。",
        "zh-TW": "\n〔內心獨白風格〕你的內心思考請以「{word}」開頭，並保持人設口吻。",
        "en": '\n[Inner monologue style] Begin your internal reasoning with "{word}" and keep it in persona voice.',
        "ja": "\n〔内心独白スタイル〕内心の思考は「{word}」で始め、キャラの口調を保ってください。",
        "ru": '\n〔Стиль внутреннего монолога〕Начинайте внутреннее рассуждение с "{word}", сохраняя голос персонажа.',
    },
    "empty_final_nudge": {
        "zh-CN": "你已经完成了工具调用，但还没有给出最终回复。请基于以上工具结果，"
        "直接给出给用户的最终结论（不要再调用工具）。",
        "zh-TW": "你已完成工具調用，但還沒給出最終回覆。請根據以上工具結果，"
        "直接給出給使用者的最終結論（不要再呼叫工具）。",
        "en": "You have finished the tool calls but produced no final reply yet. Based on the tool results above, give "
        "the user your final answer directly (do NOT call any more tools).",
        "ja": "ツール呼び出しは完了しましたが、最終返信がまだありません。上記のツール結果に基づき、"
        "ユーザーへの最終結論を直接示してください（これ以上ツールを呼ばないこと）。",
        "ru": "Вы завершили вызовы инструментов, но так и не дали финальный ответ. На основе результатов инструментов "
        "выше напрямую дайте пользователю итоговый вывод (НЕ вызывайте больше инструменты).",
    },
    "tools_degraded_note": {
        "zh-CN": "[系统提示] 当前可用模型不支持工具调用：本次回复不携带任何工具，请直接凭已有知识回答；"
        "如需执行外部操作，向用户说明当前模型能力受限。",
        "zh-TW": "[系統提示] 目前可用模型不支援工具呼叫：本次回覆不攜帶任何工具，請直接憑已有知識回答；"
        "如需執行外部操作，向使用者說明目前模型能力受限。",
        "en": "[system note] No model in the pool supports tool calling for this reply: no tools are attached. Answer "
        "directly from existing knowledge; if an external action is required, explain that the current model "
        "lacks that capability.",
        "ja": "[システム注記] 現在利用可能なモデルはツール呼び出しに対応していません。"
        "今回の返信にツールは付与されないため、既存の知識で直接回答してください。外部操作が必要な場合は、"
        "現在のモデルにはその能力がないことを説明してください。",
        "ru": "[системное примечание] Ни одна модель пула не поддерживает вызов инструментов: инструменты не приложены."
        " Отвечайте напрямую, опираясь на знания; если нужно внешнее действие, объясните, что у текущей модели "
        "нет такой возможности.",
    },
    "no_toolcall_model": {
        "zh-CN": "模型池中没有支持工具调用的模型（tools_fallback=strict）：本次任务需要工具，请先在模型池启用支持 "
        "tool_call 的模型。",
        "zh-TW": "模型池中沒有支援工具呼叫的模型（tools_fallback=strict）：本次任務需要工具，請先在模型池啟用支援 "
        "tool_call 的模型。",
        "en": "No model in the pool supports tool calling (tools_fallback=strict): this task needs tools. Enable a "
        "tool_call-capable model in the pool first.",
        "ja": "モデルプールにツール呼び出し対応のモデルがありません（tools_fallback=strict）。"
        "このタスクにはツールが必要なため、先に tool_call 対応モデルを有効化してください。",
        "ru": "В пуле нет моделей с поддержкой вызова инструментов (tools_fallback=strict): задаче нужны инструменты. "
        "Сначала включите модель с tool_call.",
    },
}
