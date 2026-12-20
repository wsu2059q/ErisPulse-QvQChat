"""通用文案
被多个子包共用、或未能定位到单一使用方的界面文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "tool_timeout": {
        "zh-CN": "工具 {name} 执行超时（超过 {seconds} 秒）",
        "zh-TW": "工具 {name} 執行逾時（超過 {seconds} 秒）",
        "en": "Tool {name} timed out (over {seconds}s)",
        "ja": "ツール {name} がタイムアウトしました（{seconds} 秒超）",
        "ru": "Инструмент {name} превысил время (более {seconds} с)",
    },
    "skills_name_required": {
        "zh-CN": "技能名不能为空",
        "zh-TW": "技能名不能為空",
        "en": "Skill name is required",
        "ja": "スキル名は必須です",
        "ru": "Имя навыка обязательно",
    },
    "needs_admin": {
        "zh-CN": "需要管理员权限",
        "zh-TW": "需要管理員權限",
        "en": "Administrator permission required",
        "ja": "管理者権限が必要です",
        "ru": "Требуются права администратора",
    },
    "task_not_found": {
        "zh-CN": "任务不存在: {id}",
        "zh-TW": "任務不存在: {id}",
        "en": "Task not found: {id}",
        "ja": "タスクが見つかりません: {id}",
        "ru": "Задача не найдена: {id}",
    },
    "task_triggered": {
        "zh-CN": "已手动触发任务「{name}」[{id}]，正在执行（不影响下次计划时间）",
        "zh-TW": "已手動觸發任務「{name}」[{id}]，正在執行（不影響下次計劃時間）",
        "en": 'Task "{name}" [{id}] triggered manually, running now (schedule unchanged)',
        "ja": "タスク「{name}」[{id}] を手動実行中です（予定は変更されません）",
        "ru": "Задача «{name}» [{id}] запущена вручную (расписание не изменено)",
    },
    "kb_not_found": {
        "zh-CN": "知识库条目不存在: {kb_id}",
        "zh-TW": "知識庫條目不存在: {kb_id}",
        "en": "Knowledge base entry not found: {kb_id}",
        "ja": "ナレッジベースのエントリが存在しません: {kb_id}",
        "ru": "Запись базы знаний не найдена: {kb_id}",
    },
    "kb_triggers_enabled": {
        "zh-CN": "世界书触发注入：条目配置 triggers 关键词后，最近对话命中即注入该条目（SillyTavern World Info 模式，"
        "与检索注入并存）",
        "zh-TW": "世界書觸發注入：條目設定 triggers 關鍵詞後，最近對話命中即注入該條目（SillyTavern World Info 模式，"
        "與檢索注入並存）",
        "en": "Lorebook triggered injection: entries with trigger keywords are injected when recent chat matches "
        "(SillyTavern World Info style, coexists with retrieval injection)",
        "ja": "ワールドブック（Lorebook）トリガー注入：triggers キーワードを設定した項目は、"
        "直近の会話が一致すると注入されます（SillyTavern World Info 方式、検索注入と併用）",
        "ru": "Внедрение по триггерам (лорбук): записи с ключевыми словами triggers внедряются при совпадении в "
        "недавнем чате (режим SillyTavern World Info, работает вместе с поиском)",
    },
    "kb_trigger_window": {
        "zh-CN": "世界书触发扫描的最近消息条数（含本次消息）",
        "zh-TW": "世界書觸發掃描的最近訊息條數（含本次訊息）",
        "en": "Number of recent messages scanned for lorebook triggers (including the current one)",
        "ja": "ワールドブックのトリガー走査対象の直近メッセージ数（現在の発言を含む）",
        "ru": "Сколько недавних сообщений сканируется на триггеры лорбука (включая текущее)",
    },
    "kb_cooldown_min": {
        "zh-CN": "世界书条目新添加时的默认触发冷却分钟数（冷却期内不再注入，条目级 cooldown_min 可覆盖；0 不冷却）",
        "zh-TW": "世界書條目新增時的預設觸發冷卻分鐘數（冷卻期內不再注入，條目級 cooldown_min 可覆蓋；0 不冷卻）",
        "en": "Default trigger cooldown (minutes) for new lorebook entries (not re-injected during cooldown; per-entry "
        "cooldown_min overrides; 0 = no cooldown)",
        "ja": "ワールドブック項目を新規追加する際のデフォルト冷却時間（分。冷却中は再注入されず、項目ごとの "
        "cooldown_min で上書き可能。0 で冷却なし）",
        "ru": "Период охлаждения триггера по умолчанию (минуты) для новых записей лорбука (в течение него повторно не "
        "внедряется; переопределяется на уровне записи cooldown_min; 0 — без охлаждения)",
    },
    "embedding_model": {
        "zh-CN": "向量模型名字符串（配合 embedding_provider，如 text-embedding-3-small；留空用 provider 内 model）",
        "zh-TW": "向量模型名字串（配合 embedding_provider，如 text-embedding-3-small；留空用 provider 內 model）",
        "en": "Embedding model name (used with embedding_provider, e.g. text-embedding-3-small; empty = use the model "
        "inside the provider)",
        "ja": "埋め込みモデル名（embedding_provider と併用、例: text-embedding-3-small。空欄なら provider 内の model "
        "を使用）",
        "ru": "Имя модели эмбеддингов (используется с embedding_provider, напр. text-embedding-3-small; пусто — модель "
        "из provider)",
    },
    "embedding_provider": {
        "zh-CN": "embedding 服务提供者（JSON："
        '{"base_url": "https://…/v1", "api_key": "sk-…", "model": "text-embedding-3-small"}，OpenAI 兼容 '
        "/v1/embeddings；api_key 为敏感信息）",
        "zh-TW": "embedding 服務提供者（JSON："
        '{"base_url": "https://…/v1", "api_key": "sk-…", "model": "text-embedding-3-small"}，OpenAI 相容 '
        "/v1/embeddings；api_key 為敏感資訊）",
        "en": "Embedding provider (JSON: "
        '{"base_url": "https://…/v1", "api_key": "sk-…", "model": "text-embedding-3-small"}, OpenAI-compatible '
        "/v1/embeddings; api_key is sensitive)",
        "ja": "embedding プロバイダー（JSON: "
        '{"base_url": "https://…/v1", "api_key": "sk-…", "model": "text-embedding-3-small"}、OpenAI 互換 '
        "/v1/embeddings。api_key は機密情報）",
        "ru": "Провайдер эмбеддингов (JSON: "
        '{"base_url": "https://…/v1", "api_key": "sk-…", "model": "text-embedding-3-small"}, OpenAI-совместимый '
        "/v1/embeddings; api_key — секрет)",
    },
    "session_deleted": {
        "zh-CN": "会话已删除",
        "zh-TW": "會話已刪除",
        "en": "Session deleted",
        "ja": "セッションを削除しました",
        "ru": "Сессия удалена",
    },
    "session_delete_confirm": {
        "zh-CN": "删除该会话？历史、记忆与人设绑定将一并清除，不可恢复。",
        "zh-TW": "刪除該會話？歷史、記憶與人設綁定將一併清除，不可恢復。",
        "en": "Delete this session? History, memories and persona binding will be removed permanently.",
        "ja": "このセッションを削除しますか？履歴・記憶・ペルソナ紐付けも消え、元に戻せません。",
        "ru": "Удалить сессию? История, память и привязка личности будут удалены безвозвратно.",
    },
    "chat_delete": {
        "zh-CN": "删除会话",
        "zh-TW": "刪除會話",
        "en": "Delete session",
        "ja": "セッション削除",
        "ru": "Удалить сессию",
    },
    "queue_badge": {
        "zh-CN": "待发送",
        "zh-TW": "待傳送",
        "en": "Queued",
        "ja": "送信待ち",
        "ru": "В очереди",
    },
    "chat_purge_archived": {
        "zh-CN": "清空已归档",
        "zh-TW": "清空已歸檔",
        "en": "Purge archived",
        "ja": "アーカイブを一括削除",
        "ru": "Очистить архив",
    },
    "batch_exit": {
        "zh-CN": "退出选择",
        "zh-TW": "退出選擇",
        "en": "Exit selection",
        "ja": "選択を終了",
        "ru": "Выйти из выбора",
    },
    "todo_title": {
        "zh-CN": "TODO 清单",
        "zh-TW": "TODO 清單",
        "en": "TODO list",
        "ja": "TODO リスト",
        "ru": "TODO список",
    },
    "todo_new_ph": {
        "zh-CN": "新待办内容…",
        "zh-TW": "新待辦內容…",
        "en": "New todo…",
        "ja": "新しいTODO…",
        "ru": "Новое дело…",
    },
    "todo_s_pending": {"zh-CN": "待办", "zh-TW": "待辦", "en": "pending", "ja": "未着手", "ru": "ожидает"},
    "todo_s_in_progress": {"zh-CN": "进行中", "zh-TW": "進行中", "en": "in progress", "ja": "進行中", "ru": "в работе"},
    "todo_s_completed": {"zh-CN": "已完成", "zh-TW": "已完成", "en": "done", "ja": "完了", "ru": "готово"},
    "probe_report": {
        "zh-CN": "〔健康探针〕发现异常：\n{problems}\n\n需要我处理就说一声。",
        "zh-TW": "〔健康探針〕發現異常：\n{problems}\n\n需要我處理就說一聲。",
        "en": "[Health probe] Problems found:\n{problems}\n\nTell me if you want me to handle them.",
        "ja": "〔ヘルスプローブ〕異常を検出：\n{problems}\n\n対応が必要なら声をかけてください。",
        "ru": "〔Проверка здоровья〕Обнаружены проблемы:\n{problems}\n\nСкажите, если нужно что-то сделать.",
    },
    "provider_disable": {
        "zh-CN": "临时停用",
        "zh-TW": "暫時停用",
        "en": "Disable",
        "ja": "一時無効化",
        "ru": "Отключить",
    },
    "provider_enable": {"zh-CN": "重新启用", "zh-TW": "重新啟用", "en": "Enable", "ja": "再度有効化", "ru": "Включить"},
    "provider_disabled": {"zh-CN": "已停用", "zh-TW": "已停用", "en": "disabled", "ja": "無効", "ru": "отключён"},
    "home.entry": {
        "zh-CN": "QvQChat",
        "zh-TW": "QvQChat",
        "en": "QvQChat",
        "ja": "QvQChat",
        "ru": "QvQChat",
    },
    "origin.builtin": {
        "zh-CN": "内置",
        "zh-TW": "內建",
        "en": "builtin",
        "ja": "內蔵",
        "ru": "встроенный",
    },
    "origin.eco": {
        "zh-CN": "生态",
        "zh-TW": "生態",
        "en": "eco",
        "ja": "生態",
        "ru": "эко",
    },
    "origin.mcp": {
        "zh-CN": "MCP",
        "zh-TW": "MCP",
        "en": "MCP",
        "ja": "MCP",
        "ru": "MCP",
    },
    "origin.plugin": {
        "zh-CN": "插件",
        "zh-TW": "外掛",
        "en": "plugin",
        "ja": "プラグイン",
        "ru": "плагин",
    },
    "routing_enabled": {
        "zh-CN": "难度感知模型路由（实验性，默认关闭）："
        "按本轮首条用户消息的难度自动选择便宜/均衡/高质量模型（寒暄短句走便宜、含代码或长分析走高质量）；"
        "仅对未显式指定模型/偏好/能力过滤的对话生效",
        "zh-TW": "難度感知模型路由（實驗性，預設關閉）："
        "按本輪首條使用者訊息的難度自動選擇便宜/均衡/高品質模型（寒暄短句走便宜、含程式碼或長分析走高品質）；"
        "僅對未明確指定模型/偏好/能力過濾的對話生效",
        "en": "Difficulty-aware model routing (experimental, off by default): pick a cheap/balanced/quality model per "
        "turn based on the first user message (small talk goes cheap, code or long analysis goes quality); only "
        "applies to chats without an explicit model/preference/capability filter",
        "ja": "難度連動モデルルーティング（実験的、デフォルト無効）："
        "各ターンの先頭ユーザーメッセージの難度に応じて安価/バランス/高品質モデルを自動選択します（雑談は安価、"
        "コードや長い分析は高品質）。モデル/偏好/能力フィルタを明示指定した会話には適用されません",
        "ru": "Маршрутизация моделей по сложности (экспериментальная, по умолчанию выключена): выбор "
        "дешёвой/сбалансированной/качественной модели по первому сообщению пользователя (болтовня — дешёвая, код "
        "или длинный анализ — качественная); применяется только к чатам без явной модели/предпочтения/фильтра "
        "возможностей",
    },
    "routing_ttl": {
        "zh-CN": "难度分级结果的会话内缓存秒数：同会话短时间连续消息复用上次分级（0 表示不缓存，每条独立分级）",
        "zh-TW": "難度分級結果的會話內快取秒數：同會話短時間連續訊息複用上次分級（0 表示不快取，每條獨立分級）",
        "en": "Seconds to cache the difficulty rating per chat: consecutive messages in the same session reuse the "
        "last rating (0 disables caching; each message is rated independently)",
        "ja": "難度判定結果のセッション内キャッシュ秒数：同じセッションの連続メッセージは前回の判定を再利用します（0 "
        "でキャッシュ無効、毎回独立に判定）",
        "ru": "Секунды кеширования оценки сложности в чате: подряд идущие сообщения одной сессии используют последнюю "
        "оценку (0 — без кеша, каждая оценка независимо)",
    },
    "handover_already_active": {
        "zh-CN": "本会话已在让渡中（{setup}）。请先收场：让角色输出 [[交还]]，或由用户执行 /qvq handover off，"
        "之后再开新让渡。",
        "zh-TW": "本會話已在讓渡中（{setup}）。請先收場：讓角色輸出 [[交還]]，或由使用者執行 /qvq handover off，"
        "之後再開新讓渡。",
        "en": "A handover is already active in this chat ({setup}). Close it first: have the stand-in output "
        "[[HANDOVER-END]], or the user runs /qvq handover off; then start a new one.",
        "ja": "このセッションはすでに譲渡中です（{setup}）。まず [[HANDOVER-END]] の出力か、ユーザーによる /qvq "
        "handover off で終了してから新しい譲渡を開始してください。",
        "ru": "В этом чате уже идёт передача ({setup}). Сначала завершите её: замена выводит [[HANDOVER-END]] или "
        "пользователь выполняет /qvq handover off; затем можно начать новую.",
    },
}
