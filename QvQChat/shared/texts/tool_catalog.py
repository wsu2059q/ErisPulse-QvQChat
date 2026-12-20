"""工具目录文案
工具的名称、说明与参数文案；文案键按工具名动态拼接。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "tool.tool_search.name": {
        "zh-CN": "查找工具",
        "zh-TW": "尋找工具",
        "en": "Search tools",
        "ja": "ツール検索",
        "ru": "Поиск инструментов",
    },
    "tool.tool_search.desc": {
        "zh-CN": "在未加载的工具目录中按关键词搜索，返回匹配工具的摘要与参数；匹配项会在下一轮自动加载为可调用工具。",
        "zh-TW": "在未載入的工具目錄中依關鍵字搜尋，回傳符合工具的摘要與參數；符合項會在下一輪自動載入為可呼叫工具。",
        "en": "Search the catalog of tools not currently loaded by keywords; returns summaries and parameters, and loads matches automatically for the next round.",
        "ja": "未読み込みのツール目録をキーワード検索し、要約とパラメータを返します。一致したツールは次のラウンドで自動的に読み込まれます。",
        "ru": "Поиск по каталогу незагруженных инструментов по ключевым словам; возвращает краткие описания и параметры, а найденные инструменты автоматически подключаются к следующему раунду.",
    },
    "tool.manage_personas.name": {
        "zh-CN": "人格管理",
        "zh-TW": "人格管理",
        "en": "Manage personas",
        "ja": "ペルソナ管理",
        "ru": "Управление личностями",
    },
    "tool.manage_personas.desc": {
        "zh-CN": "自我管理人格：list 列出 / save 新增或修改 / delete 删除 / bind 绑定到指定或当前会话 / unbind "
        "解绑会话 / set_global 设全局默认人格 / clear_global 恢复默认。仅管理员。",
        "zh-TW": "自我管理人格：list 列出 / save 新增或修改 / delete 刪除 / bind 綁定到指定或當前會話 / unbind "
        "解綁會話 / set_global 設全域預設人格 / clear_global 恢復預設。僅管理員。",
        "en": "Self-manage personas: list / save (create or update) / delete / bind to a chat or the current one / "
        "unbind / set_global default persona / clear_global. Admin only.",
        "ja": "ペルソナを自己管理：list 一覧 / save 追加・更新 / delete 削除 / bind 指定または現在のセッションに紐付け "
        "/ unbind 解除 / set_global 既定ペルソナ / clear_global 既定解除。管理者のみ。",
        "ru": "Самоуправление личностями: list список / save создать или изменить / delete удалить / bind привязать к "
        "чату или текущему / unbind отвязать / set_global личность по умолчанию / clear_global сброс. Только "
        "админ.",
    },
    "tool.spawn_agent.name": {
        "zh-CN": "派出子智能体",
        "zh-TW": "派出子智能體",
        "en": "Spawn sub-agent",
        "ja": "サブエージェント派出",
        "ru": "Породить суб-агента",
    },
    "tool.spawn_agent.desc": {
        "zh-CN": "派生一个拥有独立会话与上下文的子智能体去独立探索任务，只把结论交回，避免污染主对话记忆；"
        "子智能体的完整过程历史会作为独立会话（sub: 前缀）保留，可在会话页查看。",
        "zh-TW": "派生一個擁有獨立會話與上下文的子智能體去獨立探索任務，只把結論交回，避免污染主對話記憶；"
        "子智能體的完整過程歷史會作為獨立會話（sub: 前綴）保留，可在會話頁查看。",
        "en": "Spawn a sub-agent with its own isolated session/context to explore a task independently and report back "
        "only the conclusion, keeping the main conversation memory clean. The sub-agent's full process history "
        "is preserved as its own session (prefix 'sub:') for review.",
        "ja": "独立したセッションと文脈を持つサブエージェントを派出し、タスクを独立に探索させて結論だけを返す。"
        "メイン会話の記憶を汚染しない。サブエージェントの完全な履歴は独立セッション（sub: 接頭辞）"
        "として保持され、セッションページで閲覧できる。",
        "ru": "Породить суб-агента с изолированной сессией/контекстом для независимого исследования задачи; "
        "возвращается только вывод, память основного диалога остаётся чистой. Полная история суб-агента "
        "сохраняется как отдельная сессия (префикс 'sub:') и доступна на странице сессий.",
    },
    "tool.send_message.name": {
        "zh-CN": "发送消息",
        "zh-TW": "發送訊息",
        "en": "Send message",
        "ja": "メッセージ送信",
        "ru": "Отправить сообщение",
    },
    "tool.send_message.desc": {
        "zh-CN": "向任意平台的用户或群组发送消息，发送方式按平台能力自动选择（Markdown > Html > Text），可用 method "
        "强制指定；支持的方法见 list_platforms。",
        "zh-TW": "向任意平台的使用者或群組發送訊息，發送方式依平台能力自動選擇（Markdown > Html > Text），可用 method "
        "指定；支援的方法見 list_platforms。",
        "en": "Send a message to any user/group on any platform; the method is picked by platform capability (Markdown "
        "> Html > Text) and can be forced with method. See list_platforms.",
        "ja": "任意の平台のユーザー/グループに送信。方式は平台能力で自動選択（Markdown > Html > Text）、method "
        "で指定可。対応方式は list_platforms で確認。",
        "ru": "Отправка сообщения любому пользователю/группе на любой платформе; способ выбирается по возможностям "
        "(Markdown > Html > Text), можно задать через method. См. list_platforms.",
    },
    "tool.send_dsl.name": {
        "zh-CN": "发送链 SendDSL",
        "zh-TW": "發送鏈 SendDSL",
        "en": "SendDSL chain",
        "ja": "送信チェーン SendDSL",
        "ru": "Цепочка SendDSL",
    },
    "tool.send_dsl.desc": {
        "zh-CN": "完整的 SendDSL 能力：Using(账号) + 规则（重试/超时/延迟/优先级）+ 修饰符（Reply/At/AtAll/…），"
        "再调用平台任意发送方法。",
        "zh-TW": "完整的 SendDSL 能力：Using(帳號) + 規則（重試/逾時/延遲/優先級）+ 修飾符（Reply/At/AtAll/…），"
        "再呼叫平台任意發送方法。",
        "en": "Full SendDSL power: Using(account), rules (retry/timeout/defer/priority), modifiers (Reply/At/AtAll/...)"
        ", then any send method the platform supports.",
        "ja": "SendDSL の全機能：Using(アカウント)、規則（再試行/タイムアウト/遅延/優先度）、修飾子（Reply/At/AtAll/…）"
        "、任意の送信メソッド。",
        "ru": "Все возможности SendDSL: Using(аккаунт), правила (retry/timeout/defer/priority), модификаторы "
        "(Reply/At/AtAll/...) и любой метод отправки платформы.",
    },
    "tool.call_adapter_api.name": {
        "zh-CN": "调用适配器 API",
        "zh-TW": "呼叫介面卡 API",
        "en": "Call adapter API",
        "ja": "アダプター API 呼び出し",
        "ru": "Вызвать API адаптера",
    },
    "tool.call_adapter_api.desc": {
        "zh-CN": "直接调用平台适配器的原生 API（Send DSL 未覆盖的管理类接口）。",
        "zh-TW": "直接呼叫平台介面卡的原生 API（Send DSL 未涵蓋的管理類介面）。",
        "en": "Call a platform adapter's native API directly (management endpoints not covered by Send DSL).",
        "ja": "平台アダプターのネイティブ API を直接呼び出す（Send DSL 未対応の管理系エンドポイント）。",
        "ru": "Прямой вызов нативного API адаптера платформы (административные эндпоинты вне Send DSL).",
    },
    "tool.handle_request.name": {
        "zh-CN": "处理好友/群请求",
        "zh-TW": "處理好友/群請求",
        "en": "Handle request",
        "ja": "申請イベント処理",
        "ru": "Обработать заявку",
    },
    "tool.handle_request.desc": {
        "zh-CN": "通过 Request DSL 按请求 id 接受或拒绝好友/加群请求。",
        "zh-TW": "透過 Request DSL 依請求 id 接受或拒絕好友/加群請求。",
        "en": "Handle a friend/group request event via Request DSL: accept or reject it by request id.",
        "ja": "Request DSL で友達/グループ申請を id 指定で承認または拒否する。",
        "ru": "Обработка заявок в друзья/группы через Request DSL: принять или отклонить по id.",
    },
    "tool.call_module.name": {
        "zh-CN": "调用模块服务",
        "zh-TW": "呼叫模組服務",
        "en": "Call module service",
        "ja": "モジュールサービス呼び出し",
        "ru": "Вызвать сервис модуля",
    },
    "tool.call_module.desc": {
        "zh-CN": "调用其他 ErisPulse 模块的服务（未接入生态桥的模块同样可用）。",
        "zh-TW": "呼叫其他 ErisPulse 模組的服務（未接入生態橋的模組同樣可用）。",
        "en": "Call another ErisPulse module's service (also works for modules not in the ecosystem bridge).",
        "ja": "他の ErisPulse モジュールのサービスを呼び出す（生態ブリッジ外のモジュールも可）。",
        "ru": "Вызов сервиса другого модуля ErisPulse (работает и для модулей вне моста экосистемы).",
    },
    "tool.list_platforms.name": {
        "zh-CN": "列出平台",
        "zh-TW": "列出平台",
        "en": "List platforms",
        "ja": "プラットフォーム一覧",
        "ru": "Список платформ",
    },
    "tool.list_platforms.desc": {
        "zh-CN": "列出在线平台适配器及其支持的发送方法。",
        "zh-TW": "列出線上平台介面卡及其支援的發送方法。",
        "en": "List online platform adapters and their supported send methods.",
        "ja": "オンラインの平台アダプターと対応する送信メソッドを一覧する。",
        "ru": "Список онлайн-адаптеров платформ и поддерживаемых методов отправки.",
    },
    "tool.run_command.name": {
        "zh-CN": "执行命令",
        "zh-TW": "執行命令",
        "en": "Run command",
        "ja": "コマンド実行",
        "ru": "Выполнить команду",
    },
    "tool.run_command.desc": {
        "zh-CN": "在宿主机执行 shell 命令。受安全级别约束：strict 禁止，standard 危险命令需确认，permissive "
        "放行但审计。",
        "zh-TW": "在主機執行 shell 命令。受安全級別約束：strict 禁止，standard 危險命令需確認，permissive 放行但審計。",
        "en": "Run a shell command on the host machine. Subject to security level: strict forbids, standard confirms "
        "dangerous ones, permissive runs audited.",
        "ja": "ホストでシェルコマンドを実行。安全レベルに従う：strict は禁止、standard は危険操作を確認、permissive "
        "は監査付きで実行。",
        "ru": "Выполнение shell-команды на хосте. По уровню безопасности: strict — запрет, standard — подтверждение "
        "опасных, permissive — с аудитом.",
    },
    "tool.run_python.name": {
        "zh-CN": "执行 Python",
        "zh-TW": "執行 Python",
        "en": "Run Python",
        "ja": "Python 実行",
        "ru": "Выполнить Python",
    },
    "tool.run_python.desc": {
        "zh-CN": "在临时目录执行独立的 Python 脚本并返回标准输出/错误，安全规则同样适用。",
        "zh-TW": "在臨時目錄執行獨立的 Python 腳本並回傳標準輸出/錯誤，安全規則同樣適用。",
        "en": "Execute a standalone Python script on the host machine in a temp directory and return its stdout/stderr."
        " Security rules apply.",
        "ja": "一時ディレクトリで独立した Python スクリプトを実行し、標準出力/エラーを返す。安全規則も適用。",
        "ru": "Выполнение автономного Python-скрипта во временном каталоге с выводом stdout/stderr. Применяются "
        "правила безопасности.",
    },
    "tool.read_file.name": {
        "zh-CN": "读取文件",
        "zh-TW": "讀取檔案",
        "en": "Read file",
        "ja": "ファイル読み取り",
        "ru": "Читать файл",
    },
    "tool.read_file.desc": {
        "zh-CN": "读取允许目录内的文本文件。",
        "zh-TW": "讀取允許目錄內的文字檔案。",
        "en": "Read a text file from the host machine within allowed directories.",
        "ja": "許可されたディレクトリ内のテキストファイルを読み取る。",
        "ru": "Чтение текстового файла в разрешённых каталогах.",
    },
    "tool.write_file.name": {
        "zh-CN": "写入文件",
        "zh-TW": "寫入檔案",
        "en": "Write file",
        "ja": "ファイル書き込み",
        "ru": "Записать файл",
    },
    "tool.write_file.desc": {
        "zh-CN": "写入或追加文件内容，仅管理员可用；strict 级别需确认。",
        "zh-TW": "寫入或附加檔案內容，僅管理員可用；strict 級別需確認。",
        "en": "Write or append content to a file on the host machine. Admin only; strict level asks confirmation.",
        "ja": "ファイルに内容を書き込み/追記する。管理者のみ。strict レベルでは確認が必要。",
        "ru": "Запись или добавление содержимого в файл. Только для админов; на strict — с подтверждением.",
    },
    "tool.list_dir.name": {
        "zh-CN": "列出目录",
        "zh-TW": "列出目錄",
        "en": "List directory",
        "ja": "ディレクトリ一覧",
        "ru": "Список каталога",
    },
    "tool.list_dir.desc": {
        "zh-CN": "列出允许目录内的目录内容。",
        "zh-TW": "列出允許目錄內的目錄內容。",
        "en": "List a directory on the host machine within allowed directories.",
        "ja": "許可されたディレクトリ内のフォルダ内容を一覧する。",
        "ru": "Список содержимого каталога в разрешённых директориях.",
    },
    "tool.view_image.name": {
        "zh-CN": "查看图片",
        "zh-TW": "查看圖片",
        "en": "View image",
        "ja": "画像を見る",
        "ru": "Смотреть изображение",
    },
    "tool.view_image.desc": {
        "zh-CN": "把本地图片文件作为视觉输入打开并查看（附件消息里给的图片路径可直接用）。"
        "模型不具备视觉能力时看不到内容。",
        "zh-TW": "把本地圖片檔案作為視覺輸入打開並查看（附件訊息裡給的圖片路徑可直接用）。"
        "模型不具備視覺能力時看不到內容。",
        "en": "Open a local image file as visual input and view it (use the image path given with attachment messages)."
        " Requires a vision-capable model.",
        "ja": "ローカル画像ファイルを視覚入力として開いて確認する（添付メッセージの画像パスをそのまま使える）。"
        "視覚能力のないモデルでは見えない。",
        "ru": "Открыть локальный файл изображения как визуальный ввод (используйте путь из сообщения с вложением). "
        "Требуется модель с зрением.",
    },
    "tool.render_image.name": {
        "zh-CN": "渲染图片",
        "zh-TW": "渲染圖片",
        "en": "Render image",
        "ja": "画像レンダリング",
        "ru": "Рендер изображения",
    },
    "tool.render_image.desc": {
        "zh-CN": "把 HTML/CSS 渲染为图片文件（Takumi 扩展）：适合长文本转图片（卡片/海报/表格）。返回 "
        "image_path——模型会同时收到渲染结果供检查，用 send_message 的 image_url 发给用户。",
        "zh-TW": "把 HTML/CSS 渲染為圖片檔案（Takumi 擴充）：適合長文字轉圖片（卡片/海報/表格）。返回 "
        "image_path——模型會同時收到渲染結果供檢查，用 send_message 的 image_url 發給使用者。",
        "en": "Render HTML/CSS into an image file (Takumi extension) — ideal for long text as a picture (cards, "
        "posters, tables). Returns image_path: the model also receives the rendered image for review; send it "
        "with send_message's image_url.",
        "ja": "HTML/CSS を画像ファイルへレンダリング（Takumi 拡張）：長文の画像化に最適（カード/ポスター/表）。"
        "image_path を返し、モデルもレンダリング結果を確認でき、send_message の image_url で送信できる。",
        "ru": "Рендер HTML/CSS в файл изображения (расширение Takumi) — идеально для длинного текста картинкой "
        "(карточки, постеры, таблицы). Возвращает image_path: модель тоже получит результат для проверки; "
        "отправляйте через image_url в send_message.",
    },
    "tool.takeover_session.name": {
        "zh-CN": "接管会话",
        "zh-TW": "接管會話",
        "en": "Take over session",
        "ja": "セッションを接管",
        "ru": "Перехватить сессию",
    },
    "tool.takeover_session.desc": {
        "zh-CN": "接管当前会话：所有新消息先由智能体处理并认领。危险，仅管理员。",
        "zh-TW": "接管目前會話：所有新訊息先由智慧代理處理並認領。危險，僅管理員。",
        "en": "Take over the current session: every incoming message is handled by the agent first and claimed. "
        "Dangerous, admin only.",
        "ja": "現在のセッションを接管：以降の受信メッセージはまずエージェントが処理する。危険、管理者のみ。",
        "ru": "Перехват текущей сессии: все входящие сообщения сначала обрабатывает агент. Опасно, только для админов.",
    },
    "tool.release_takeover.name": {
        "zh-CN": "释放接管",
        "zh-TW": "釋放接管",
        "en": "Release takeover",
        "ja": "接管を解除",
        "ru": "Снять перехват",
    },
    "tool.release_takeover.desc": {
        "zh-CN": "释放对当前会话的接管。",
        "zh-TW": "釋放對目前會話的接管。",
        "en": "Release the takeover of the current session.",
        "ja": "現在のセッションの接管を解除する。",
        "ru": "Снять перехват текущей сессии.",
    },
    "tool.list_takeovers.name": {
        "zh-CN": "接管列表",
        "zh-TW": "接管列表",
        "en": "List takeovers",
        "ja": "接管一覧",
        "ru": "Список перехватов",
    },
    "tool.list_takeovers.desc": {
        "zh-CN": "列出当前被接管的会话。",
        "zh-TW": "列出目前被接管的會話。",
        "en": "List sessions currently taken over.",
        "ja": "現在接管中のセッションを一覧する。",
        "ru": "Список сессий под перехватом.",
    },
    "tool.list_services.name": {
        "zh-CN": "列出服务",
        "zh-TW": "列出服務",
        "en": "List services",
        "ja": "サービス一覧",
        "ru": "Список сервисов",
    },
    "tool.list_services.desc": {
        "zh-CN": "以 模块.服务(参数) 的格式列出 ErisPulse 模块服务及说明，用于发现能力；之后用 call_module "
        "调用（未桥接为 eco_* 工具的模块也覆盖）。",
        "zh-TW": "以 模塊.服務(參數) 的格式列出 ErisPulse 模組服務及說明，用於發現能力；之後用 call_module "
        "調用（未橋接為 eco_* 工具的模組也覆蓋）。",
        "en": "List ErisPulse module services as module.service(params) with description lines. Use it to discover "
        "capabilities, then invoke them via call_module (covers modules whose services are not bridged as eco_* "
        "tools).",
        "ja": "ErisPulse モジュールのサービスを module.service(params) 形式で一覧し、能力を発見する。その後 "
        "call_module で呼び出す（eco_* ツール未橋接のモジュールも対象）。",
        "ru": "Список сервисов модулей ErisPulse в виде модуль.сервис(параметры) с описаниями — для обнаружения "
        "возможностей; затем вызывайте через call_module (включая модули, не мостовые как eco_* инструменты).",
    },
    "tool.list_skills.name": {
        "zh-CN": "列出技能",
        "zh-TW": "列出技能",
        "en": "List skills",
        "ja": "スキル一覧",
        "ru": "Список навыков",
    },
    "tool.list_skills.desc": {
        "zh-CN": "列出当前启用的技能及其描述。",
        "zh-TW": "列出目前啟用的技能及其描述。",
        "en": "List currently enabled skills with their descriptions.",
        "ja": "現在有効なスキルとその説明を一覧する。",
        "ru": "Список включённых навыков с их описаниями.",
    },
    "tool.load_skill.name": {
        "zh-CN": "加载技能",
        "zh-TW": "載入技能",
        "en": "Load skill",
        "ja": "スキル読込",
        "ru": "Загрузить навык",
    },
    "tool.load_skill.desc": {
        "zh-CN": "按名称加载技能的完整说明；技能清单已在系统提示词中，当任务与某技能匹配时使用。",
        "zh-TW": "按名稱載入技能的完整說明；技能清單已在系統提示詞中，當任務與某技能匹配時使用。",
        "en": "Load the full instructions of a skill by name. Skills and their descriptions are listed in your system "
        "prompt; use this when a task matches a skill.",
        "ja": "名前でスキルの完全な説明をロードする。スキル一覧はシステムプロンプトにあり、タスクが一致する時に使う。",
        "ru": "Загрузить полные инструкции навыка по имени. Навыки перечислены в системном промпте; используйте при "
        "совпадении с задачей.",
    },
    "tool.run_python_sdk.name": {
        "zh-CN": "进程内执行",
        "zh-TW": "程序內執行",
        "en": "In-process exec",
        "ja": "プロセス内実行",
        "ru": "Процессный exec",
    },
    "tool.run_python_sdk.desc": {
        "zh-CN": "在 ErisPulse 主进程内执行 Python 代码（非子进程），可直接访问 sdk（模块/适配器/存储等）、main、"
        "config、asyncio，用于调用活动服务、读写存储、检查运行时状态。不支持顶层 await；定义 async def main() "
        "会被自动执行并返回其结果。安全规则同样适用（管理员/确认）。",
        "zh-TW": "在 ErisPulse 主程序內執行 Python 程式碼（非子程序），可直接存取 sdk（模組/適配器/儲存等）、main、"
        "config、asyncio，用於呼叫活動服務、讀寫儲存、檢查執行時狀態。不支援頂層 await；定義 async def main() "
        "會被自動執行並回傳其結果。安全規則同樣適用（管理員/確認）。",
        "en": "Execute Python code INSIDE the running ErisPulse bot process (not a subprocess). Directly access sdk "
        "(modules/adapters/storage and more), main, config, asyncio — call live services, read/write storage, or "
        "inspect runtime state. Top-level await is not allowed; define async def main() and it will be awaited "
        "automatically (its return value is reported). Security rules apply (admin / confirmation).",
        "ja": "稼働中の ErisPulse プロセス内で Python コードを実行（サブプロセスではない）。"
        "sdk（モジュール/アダプタ/ストレージ等）、main、config、asyncio に直接アクセスし、"
        "稼働中のサービス呼び出しやストレージ読み書き、状態確認に使う。トップレベル await は不可。async def "
        "main() を定義すると自動実行され結果を返す。セキュリティ規則適用（管理者/確認）。",
        "ru": "Выполнять Python-код ВНУТРИ работающего процесса ErisPulse (не субпроцесс). Прямой доступ к sdk "
        "(модули/адаптеры/хранилище и др.), main, config, asyncio — вызов живых сервисов, чтение/запись "
        "хранилища, осмотр состояния. Top-level await запрещён; определите async def main() — она будет "
        "выполнена автоматически с возвратом результата. Действуют правила безопасности (админ/подтверждение).",
    },
    "tool.remember.name": {
        "zh-CN": "记住",
        "zh-TW": "記住",
        "en": "Remember",
        "ja": "記憶する",
        "ru": "Запомнить",
    },
    "tool.remember.desc": {
        "zh-CN": "为当前聊天（或全局）存一条长期记忆，适合稳定的用户事实、偏好、待办。",
        "zh-TW": "為目前聊天（或全域）存一條長期記憶，適合穩定的使用者事實、偏好、待辦。",
        "en": "Store a long-term memory for the current chat (or globally). Use for stable facts about the user, "
        "preferences, ongoing matters.",
        "ja": "現在のチャット（または全体）に長期記憶を保存。安定した事実・好み・保留事項に使う。",
        "ru": "Сохранить долговременную память для чата (или глобально). Для устойчивых фактов, предпочтений, дел.",
    },
    "tool.recall.name": {
        "zh-CN": "回忆",
        "zh-TW": "回憶",
        "en": "Recall",
        "ja": "記憶を検索",
        "ru": "Вспомнить",
    },
    "tool.recall.desc": {
        "zh-CN": "检索与查询相关的长期记忆（当前聊天或全局）。",
        "zh-TW": "檢索與查詢相關的長期記憶（目前聊天或全域）。",
        "en": "Search long-term memories relevant to a query for the current chat (or global scope).",
        "ja": "クエリに関連する長期記憶を検索する（現在のチャットまたは全体）。",
        "ru": "Поиск долговременных воспоминаний по запросу (для чата или глобально).",
    },
    "tool.list_memory.name": {
        "zh-CN": "记忆列表",
        "zh-TW": "記憶列表",
        "en": "List memory",
        "ja": "記憶一覧",
        "ru": "Список памяти",
    },
    "tool.list_memory.desc": {
        "zh-CN": "列出当前聊天（或全局）的全部长期记忆。",
        "zh-TW": "列出目前聊天（或全域）的全部長期記憶。",
        "en": "List all long-term memories of the current chat (or global scope).",
        "ja": "現在のチャット（または全体）の全長期記憶を一覧する。",
        "ru": "Список всех долговременных воспоминаний чата (или глобальных).",
    },
    "tool.forget.name": {
        "zh-CN": "遗忘",
        "zh-TW": "遺忘",
        "en": "Forget",
        "ja": "記憶を削除",
        "ru": "Забыть",
    },
    "tool.forget.desc": {
        "zh-CN": "删除当前聊天（或全局）中匹配查询的长期记忆。",
        "zh-TW": "刪除目前聊天（或全域）中符合查詢的長期記憶。",
        "en": "Delete long-term memories matching a query for the current chat (or global scope).",
        "ja": "クエリに一致する長期記憶を削除する（現在のチャットまたは全体）。",
        "ru": "Удаление долговременных воспоминаний по запросу (для чата или глобально).",
    },
    "tool.create_scheduled_task.name": {
        "zh-CN": "创建定时任务",
        "zh-TW": "建立定時任務",
        "en": "Create scheduled task",
        "ja": "定時タスク作成",
        "ru": "Создать задачу",
    },
    "tool.create_scheduled_task.desc": {
        "zh-CN": "创建定时任务：到点后智能体执行该 prompt 并把结果发给目标。格式：'cron:分 时 日 月 周' | 'at:"
        "YYYY-MM-DD HH:MM' 一次性 | 'in:30m' 延迟（m/h/d）| 'every:2h' 间隔。",
        "zh-TW": "建立定時任務：到點後智慧代理執行該 prompt 並把結果發給目標。格式：'cron:分 時 日 月 週' | 'at:"
        "YYYY-MM-DD HH:MM' 單次 | 'in:30m' 延遲（m/h/d）| 'every:2h' 間隔。",
        "en": "Create a scheduled task: at the scheduled time the agent runs the prompt and sends the result to the "
        "target. Formats: 'cron:min hour day month weekday' | 'at:YYYY-MM-DD HH:MM' one-shot | 'in:30m' delay "
        "(m/h/d) | 'every:2h' interval.",
        "ja": "定時タスクを作成：指定時刻にエージェントがプロンプトを実行し結果を送信。形式：'cron:分 時 日 月 曜' | "
        "'at:YYYY-MM-DD HH:MM' 一回 | 'in:30m' 遅延（m/h/d）| 'every:2h' 間隔。",
        "ru": "Создать задачу: в назначенное время агент выполнит промпт и отправит результат цели. Форматы: 'cron:мин "
        "час день месяц weekday' | 'at:YYYY-MM-DD HH:MM' | 'in:30m' | 'every:2h'.",
    },
    "tool.list_scheduled_tasks.name": {
        "zh-CN": "任务列表",
        "zh-TW": "任務列表",
        "en": "List scheduled tasks",
        "ja": "タスク一覧",
        "ru": "Список задач",
    },
    "tool.list_scheduled_tasks.desc": {
        "zh-CN": "列出全部定时任务。",
        "zh-TW": "列出全部定時任務。",
        "en": "List all scheduled tasks.",
        "ja": "全ての定時タスクを一覧する。",
        "ru": "Список всех запланированных задач.",
    },
    "tool.cancel_scheduled_task.name": {
        "zh-CN": "取消任务",
        "zh-TW": "取消任務",
        "en": "Cancel scheduled task",
        "ja": "タスク取消",
        "ru": "Отменить задачу",
    },
    "tool.cancel_scheduled_task.desc": {
        "zh-CN": "按 id 取消定时任务。",
        "zh-TW": "依 id 取消定時任務。",
        "en": "Cancel a scheduled task by id.",
        "ja": "id を指定して定時タスクをキャンセルする。",
        "ru": "Отменить задачу по id.",
    },
    "tool.manage_models.name": {
        "zh-CN": "模型池管理",
        "zh-TW": "模型池管理",
        "en": "Manage model pool",
        "ja": "モデルプール管理",
        "ru": "Управление моделями",
    },
    "tool.manage_models.desc": {
        "zh-CN": "自我配置模型池：action=list 列出提供商与模型 / presets 查看预设 / save 保存提供商（api_key "
        "留空保留原值；models 指定启用的模型）/ delete 删除提供商 / fetch_models 拉取远端可用模型列表 / "
        "set_default 设置默认模型。仅管理员。",
        "zh-TW": "自我配置模型池：action=list 列出提供商與模型 / presets 查看預設 / save 儲存提供商（api_key "
        "留空保留原值；models 指定啟用的模型）/ delete 刪除提供商 / fetch_models 拉取遠端可用模型列表 / "
        "set_default 設定預設模型。僅管理員。",
        "en": "Self-configure the model pool: action=list providers & models / presets show presets / save a provider "
        "(empty api_key keeps the stored one; models lists enabled models) / delete a provider / fetch_models "
        "fetch the remote model list / set_default set the default model. Admin only.",
        "ja": "モデルプールを自己設定：action=list 一覧 / presets プリセット / save プロバイダー保存（api_key "
        "空なら既存値を維持、models で有効モデル指定）/ delete 削除 / fetch_models リモートモデル一覧取得 / "
        "set_default 既定モデル設定。管理者のみ。",
        "ru": "Самонастройка пула моделей: action=list список / presets пресеты / save провайдер (пустой api_key "
        "сохраняет старый; models — включённые модели) / delete удаление / fetch_models список удалённых моделей "
        "/ set_default модель по умолчанию. Только админ.",
    },
    "tool.manage_mcp.name": {
        "zh-CN": "MCP 管理",
        "zh-TW": "MCP 管理",
        "en": "Manage MCP",
        "ja": "MCP 管理",
        "ru": "Управление MCP",
    },
    "tool.manage_mcp.desc": {
        "zh-CN": "自我配置 MCP 服务器：action=list 列出 / save 添加或更新并立即连接 / remove 删除 / connect 重连 / "
        "disconnect 断开 / status 查看运行状态与工具清单。仅管理员。",
        "zh-TW": "自我配置 MCP 伺服器：action=list 列出 / save 新增或更新並立即連線 / remove 刪除 / connect 重連 / "
        "disconnect 斷線 / status 查看執行狀態與工具清單。僅管理員。",
        "en": "Self-configure MCP servers: action=list / save (add or update and connect immediately) / remove / "
        "reconnect / disconnect / status (running state and tool list). Admin only.",
        "ja": "MCP サーバーを自己設定：action=list 一覧 / save 追加・更新して即接続 / remove 削除 / connect 再接続 / "
        "disconnect 切断 / status 状態とツール一覧。管理者のみ。",
        "ru": "Самонастройка MCP-серверов: action=list список / save (добавить/обновить и сразу подключить) / remove / "
        "connect / disconnect / status (состояние и список инструментов). Только админ.",
    },
    "tool.manage_config.name": {
        "zh-CN": "配置管理",
        "zh-TW": "配置管理",
        "en": "Manage config",
        "ja": "設定管理",
        "ru": "Управление настройками",
    },
    "tool.manage_config.desc": {
        "zh-CN": "读取或修改本模块配置：action=get 查看全部或指定键（key 参数）/ set 按键值对更新（updates 参数，"
        "仅本模块的有效配置键）。可用于调整触发方式、聚合窗口、转发阈值等。仅管理员。",
        "zh-TW": "讀取或修改本模組配置：action=get 查看全部或指定鍵（key 參數）/ set 按鍵值對更新（updates 參數，"
        "僅本模組的有效配置鍵）。可用於調整觸發方式、聚合視窗、轉發閾值等。僅管理員。",
        "en": "Read or change this module's config: action=get all fields or one key (key param) / set key-value "
        "updates (updates param, valid config keys of this module only). Covers triggers, aggregate window, "
        "forward threshold, etc. Admin only.",
        "ja": "本モジュールの設定を取得・変更：action=get 全件または指定キー（key）/ set キー値で更新（updates、"
        "本モジュールの有効キーのみ）。トリガー、集約ウィンドウ、転送閾値などを調整可能。管理者のみ。",
        "ru": "Чтение и изменение настроек модуля: action=get всё или один ключ (key) / set обновления ключ-значение "
        "(updates, только валидные ключи модуля). Триггеры, окно агрегации, порог пересылки и т.д. Только админ.",
    },
    "tool.risk": {
        "zh-CN": "风险",
        "zh-TW": "風險",
        "en": "risk",
        "ja": "リスク",
        "ru": "риск",
    },
}
