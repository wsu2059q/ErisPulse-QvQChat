"""并发、打断与恢复配置
并发、打断与恢复领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .chat_access import ChatAccessConfig, ChatAccessI18n
from .meta import describe, translations

__all__ = ["ChatFlowConfig", "ChatFlowI18n"]


@dataclass
class ChatFlowConfig(ChatAccessConfig):
    """并发、打断与恢复配置字段（设置页分组 `chat`）"""

    tool_notice_mode: str = field(
        default="brief",
        metadata=describe(
            "tool_notice_mode",
            "平台侧长任务播报（对话风格）：off 静默 / first_last 首尾（只发开场一句与最终结论，中间阶段发言静默）/ "
            "brief 发送全部开场与阶段性发言（默认，不发工具明细）/ all 另加每轮工具明细",
            "chat",
            43,
            "select",
            ["off", "first_last", "brief", "all"],
        ),
    )

    interrupt_mode: str = field(
        default="auto",
        metadata=describe(
            "interrupt_mode",
            "任务运行中来新消息的处理：auto 由 AI 三选——中止（新消息纠正/取消任务）· 并行（旧任务原地继续，"
            "新消息立即另起一条回复）· 排队（失败回退排队）/ queue 一律排队 / interrupt 一律中止",
            "chat",
            44,
            "select",
            ["auto", "queue", "interrupt"],
        ),
    )

    interrupt_say_mode: str = field(
        default="persona",
        metadata=describe(
            "interrupt_say_mode",
            '任务让路时的用户回执：persona 用人格口吻说一句（判定模型顺手生成，如"先回你这个，那个任务排着"）/ plain '
            "直白模板（不额外调用模型）/ off 静默处理不播报；排队消息只在第一条时回执一次",
            "chat",
            45,
            "select",
            ["persona", "plain", "off"],
        ),
    )

    aggregate_window: float = field(
        default=5.0,
        metadata=describe(
            "aggregate_window", "消息聚合窗口（秒）：窗口内的多条消息合并为一次请求，0 关闭", "chat", 28, "number"
        ),
    )

    reply_merge_window: float = field(
        default=8.0,
        metadata=describe(
            "reply_merge_window",
            "回复合并窗口（秒）：刚回复过的会话先不开新回合，窗口内陆续到达的消息合并为一次后续回复，"
            "防短时多条逐条轰炸；0 关闭",
            "chat",
            29,
            "number",
        ),
    )

    max_concurrent_requests: int = field(
        default=0,
        metadata=describe(
            "max_concurrent_requests",
            "全局同时在飞的模型请求数上限（0 不限流）。多人高负载平台建议 2~4：满载时直接提问优先排队，"
            "插话/后台任务让位",
            "chat",
            47,
            "number",
        ),
    )

    interject_stale_seconds: int = field(
        default=90,
        metadata=describe(
            "interject_stale_seconds",
            "插话（参与决策触发）从入队到实际处理超过该秒数直接丢弃，不追过期话题（0 不丢弃；用户直接提问不受影响）",
            "chat",
            48,
            "number",
        ),
    )

    recovery_enabled: bool = field(
        default=True, metadata=describe("recovery_enabled", "实例重启后自动恢复被中断的回复", "chat", 49, "switch")
    )

    recovery_min_age: int = field(
        default=90,
        metadata=describe("recovery_min_age", "标记距今超过该秒数才恢复（防误判正常在跑）", "chat", 50, "number"),
    )

    replay_on_boot: bool = field(
        default=True, metadata=describe("replay_on_boot", "启动时重放发送失败队列", "chat", 51, "switch")
    )

    turn_timeout: float = field(
        default=900.0,
        metadata=describe(
            "turn_timeout",
            "单回合执行超时（秒）：回合超过该时长（任务卡死/模型无响应）自动收束并放行后续消息，部分输出照常入库；0 "
            "关闭",
            "chat",
            46,
            "number",
        ),
    )

    join_agg_window: float = field(
        default=0.0,
        metadata=describe(
            "join_agg_window",
            "入群欢迎合并窗口（秒）：窗口内多人先后进群合并为一次欢迎回合，0 按消息聚合窗口（aggregate_window）取值；"
            "负数或显式 0.5-60 之间可覆盖",
            "chat",
            30,
            "number",
        ),
    )


class ChatFlowI18n(ChatAccessI18n):
    """并发、打断与恢复配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    tool_notice_mode = translations(
        "平台侧长任务播报（对话风格）：off 静默 / first_last 首尾（只发开场一句与最终结论）/ brief "
        "发送全部开场与阶段性发言（默认，不发工具明细）/ all 另加每轮工具明细",
        "平台側長任務播報（對話風格）：off 靜默 / first_last 首尾（只發開場一句與最終結論）/ brief "
        "發送全部開場與階段性發言（預設，不發工具明細）/ all 另加每輪工具明細",
        "Long-task announcements (chat style): off silent / first_last bookends (opening line and final reply only) / "
        "brief post all opening and milestone messages (default, no tool details) / all also post per-round tool "
        "details",
        "長時間タスクの通知（会話スタイル）：off サイレント / first_last 最初と最後のみ（開場の一言と最終結論）/ brief "
        "AI の開場と経過発言を送信（既定、ツール詳細なし）/ all 加えて每回のツール詳細も送信",
        "Оповещения о длинных задачах (стиль чата): off тихо / first_last только начало и конец (вступление и итог) / "
        "brief все вступительные и промежуточные сообщения ИИ (по умолчанию, без деталей инструментов) / all ещё и "
        "детали каждого раунда",
    )

    interrupt_mode = translations(
        "任务运行中来新消息的处理：queue 新消息排队、当前任务后台继续（推荐）/ interrupt 取消当前任务、"
        "新消息带中断上下文重新开始",
        "任务运行中来新訊息的处理：queue 新訊息排队、当前任务後台继续（推荐）/ interrupt 取消当前任务、"
        "新訊息带中斷上下文重新开始",
        "Handling of a new message while a task runs: queue = queue it, current task continues in background "
        "(recommended) / interrupt = cancel the task, restart with the new message carrying interrupt context",
        "タスク実行中に新メッセージが来た場合の処理：queue は新メッセージをキューに入れ現在タスクを"
        "バックグラウンドで継続（推奨）/ interrupt は現在タスクを取り消し、新メッセージが中断コンテキスト付きで再開",
        "Обработка нового сообщения во время задачи: queue — поставить в очередь, текущая задача продолжается в фоне "
        "(рекомендуется) / interrupt — отменить задачу и начать заново с новым сообщением как контекстом прерывания",
    )

    interrupt_say_mode = translations(
        '任务让路时的用户回执：persona 用人格口吻说一句（判定模型顺手生成，如"先回你这个，那个任务排着"）/ plain '
        "直白模板（不额外调用模型）/ off 静默处理不播报；排队消息只在第一条时回执一次",
        '任務讓路時的使用者回執：persona 用人格口吻說一句（判定模型順手生成，如"先回你這個，那個任務排著"）/ plain '
        "直白模板（不額外呼叫模型）/ off 靜默處理不播報；排隊訊息只在第一條時回執一次",
        "User receipt when a task yields: persona speaks one line in-character (generated by the decision model, e.g. "
        '"answering you first, that task can wait") / plain fixed template (no extra model call) / off silent; only '
        "the first queued message gets a receipt",
        "タスクが退く時のユーザーへの通知：persona はペルソナ口調で一言（判定モデルが生成、例「先にこれに答えるね、"
        "あのタスクは待ってて」）/ plain 定型文（追加モデル呼び出しなし）/ off 無言で処理。キュー先頭の 1 件のみ通知",
        "Уведомление при уступке задачи: persona — одна фраза в характере (генерирует решающая модель) / plain — "
        "шаблон без вызова модели / off — молча; уведомление только для первого сообщения в очереди",
    )

    aggregate_window = translations(
        "消息聚合窗口（秒）：窗口内的多条消息合并为一次请求，0 关闭",
        "訊息聚合視窗（秒）：視窗內的多條訊息合併為一次請求，0 關閉",
        "Message aggregation window in seconds; messages within merge into one request (0 disables)",
        "メッセージ集約ウィンドウ（秒）。0 で無効",
        "Окно агрегации сообщений (сек), 0 — выкл",
    )

    reply_merge_window = translations(
        "回复合并窗口（秒）：刚回复过的会话先不开新回合，窗口内陆续到达的消息合并为一次后续回复，防短时多条逐条轰炸；0 "
        "关闭",
        "回覆合併視窗（秒）：剛回覆過的會話先不開新回合，視窗內陸續到達的訊息合併為一次後續回覆，防短時多條逐條轟炸；0 "
        "關閉",
        "Reply merge window (seconds): hold a new turn briefly after replying and merge messages arriving within the "
        "window into one follow-up; 0 = off",
        "返信マージ窓（秒）：返信直後のセッションでは新しいターンを開かず、窓内に届いたメッセージを 1 "
        "回の追加返信にまとめる。0=オフ",
        "Окно объединения ответов (сек): после ответа новый ход не открывается сразу, сообщения в окне объединяются в "
        "один ответ; 0 — выкл.",
    )

    max_concurrent_requests = translations(
        "全局同时在飞的模型请求数上限（0 不限流）。多人高负载平台建议 2~4：满载时直接提问优先排队，插话/后台任务让位",
        "全域同時在飛的模型請求數上限（0 不限流）。多人高負載平台建議 2~4：滿載時直接提問優先排隊，插話/後台任務讓位",
        "Global cap on in-flight model requests (0 = unlimited). For busy platforms 2-4 is recommended: direct "
        "questions queue first, interjections/background tasks yield",
        "同時実行中のモデル要求数のグローバル上限（0=無制限）。高負荷環境では 2〜4 推奨：直接質問を優先し、"
        "割り込み/バックグラウンドは譲る",
        "Глобальный лимит одновременных запросов к модели (0 = без лимита). При высокой нагрузке рекомендуем 2–4: "
        "прямые вопросы в приоритете, вставки/фоновые задачи уступают",
    )

    interject_stale_seconds = translations(
        "插话（参与决策触发）从入队到实际处理超过该秒数直接丢弃，不追过期话题（0 不丢弃；用户直接提问不受影响）",
        "插話（參與決策觸發）從入隊到實際處理超過該秒數直接丟棄，不追過期話題（0 不丟棄；使用者直接提問不受影響）",
        "Drop an interjection (participation decision) if its queue wait exceeds this many seconds (0 = never drop; "
        "direct user questions unaffected)",
        "割り込み（参加判断トリガー）がキュー投入から処理までにこの秒数を超えたら破棄（0=破棄しない。"
        "直接質問は影響なし）",
        "Вставка (по решению участия) отбрасывается, если ожидание в очереди превышает это число секунд (0 — не "
        "отбрасывать; прямые вопросы не затрагиваются)",
    )

    recovery_enabled = translations(
        "实例重启后自动恢复被中断的回复",
        "实例重啟后自動恢復被中斷的回覆",
        "Auto-resume interrupted replies after a restart",
        "インスタンス再起動後に中断された返信を自動再開",
        "После перезапуска экземпляра автоматически возобновлять прерванные ответы",
    )

    recovery_min_age = translations(
        "标记距今超过该秒数才恢复（防误判正常在跑）",
        "標記距今超过该秒数才恢復（防误判正常在跑）",
        "Only interrupt marks older than this many seconds are recovered (avoids resuming runs still in progress)",
        "マークがこの秒数より古い場合のみ復元（実行中のランの誤復元を防ぐ）",
        "Восстанавливать только отметки старше этого числа секунд (защита от ложного возобновления ещё идущих "
        "запусков)",
    )

    replay_on_boot = translations(
        "启动时重放发送失败队列",
        "啟動时重放发送失敗佇列",
        "Replay the failed-send queue on startup",
        "起動時に送信失敗キューを再生する",
        "При запуске воспроизвести очередь неудачных отправок",
    )

    turn_timeout = translations(
        "单回合执行超时（秒）：回合超过该时长（任务卡死/模型无响应）自动收束并放行后续消息，部分输出照常入库；0 关闭",
        "單回合執行逾時（秒）：回合超過該時長（任務卡死/模型無回應）自動收束並放行後續訊息，部分輸出照常入庫；0 關閉",
        "Turn execution timeout in seconds: if a turn exceeds it (stuck task/unresponsive model), wrap up and unblock "
        "later messages; partial output is still saved; 0 = off",
        "ターン実行タイムアウト（秒）：超過時（タスク停止/モデル無応答）自動で収束し後続メッセージを解放、"
        "部分出力はそのまま保存。0=オフ",
        "Тайм-аут выполнения хода (сек): при превышении (зависшая задача/модель не отвечает) ход завершается, "
        "следующие сообщения пропускаются, частичный вывод сохраняется; 0 — выкл.",
    )

    join_agg_window = translations(
        "入群欢迎合并窗口（秒）：窗口内多人先后进群合并为一次欢迎回合，0 按消息聚合窗口（aggregate_window）取值；"
        "负数或显式 0.5-60 之间可覆盖",
        "入群歡迎合併視窗（秒）：視窗內多人先後進群合併為一次歡迎回合，0 按訊息聚合視窗（aggregate_window）取值；"
        "負數或顯式 0.5-60 之間可覆蓋",
        "Join-welcome merge window (seconds): multiple joins in this window merge into one welcome turn; 0 uses "
        "aggregate_window; negative or explicit 0.5-60 overrides",
        "入群歓迎のマージ窓（秒）：窓内の複数参加を 1 回の歓迎ターンにまとめる。0 "
        "はメッセージ集約窓（aggregate_window）の値、負数または明示 0.5-60 で上書き可",
        "Окно объединения приветствий при входе (сек): несколько входов в окне объединяются в один приветственный ход; "
        "0 — берётся aggregate_window; отрицательное или явное 0.5–60 переопределяет",
    )
