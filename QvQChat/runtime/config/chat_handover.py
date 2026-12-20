"""会话让渡配置
会话让渡领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .chat_delivery import ChatDeliveryConfig, ChatDeliveryI18n
from .meta import describe, translations

__all__ = ["ChatHandoverConfig", "ChatHandoverI18n"]


@dataclass
class ChatHandoverConfig(ChatDeliveryConfig):
    """会话让渡配置字段（设置页分组 `chat`）"""

    handover_enabled: bool = field(
        default=True,
        metadata=describe(
            "handover_enabled",
            "会话让渡：允许主智能体把对话窗口让渡给一个全新上下文的智能体（扮演病人/临时人格/剧本主持等场景），"
            "让渡期间用户消息由它直接回复，主会话上下文完全不动；关闭即下线 handover_session 工具与 /qvq handover 命令",
            "chat",
            91,
            "switch",
        ),
    )

    handover_max_turns: int = field(
        default=30,
        metadata=describe(
            "handover_max_turns",
            "会话让渡单场最大轮数（每次用户消息计一轮）：到顶自动收场并在主会话留一行注记；"
            "工具/命令可按场覆盖（工具钳制 2-100）",
            "chat",
            92,
            "number",
            minimum=2,
            maximum=200,
        ),
    )

    handover_idle_minutes: float = field(
        default=15.0,
        metadata=describe(
            "handover_idle_minutes",
            "会话让渡空闲超时（分钟）：超过该时长没有新消息自动收场并在主会话留一行注记；0 "
            "关闭（仅靠轮数上限与手动结束收场）",
            "chat",
            93,
            "number",
        ),
    )

    handover_turn_timeout: float = field(
        default=180.0,
        metadata=describe(
            "handover_turn_timeout",
            "让渡回合专属超时（秒）：卡死/流口水的让渡回合到点中止，远短于主回合的 turn_timeout（900s）"
            "——让渡占锁曾让整群假死一刻钟；0 跟随全局 turn_timeout",
            "chat",
            94,
            "number",
        ),
    )

    handover_think_cap: int = field(
        default=24000,
        metadata=describe(
            "handover_think_cap",
            "让渡单轮思考流字符上限：推理模型对着收场守则反复纠结（思考无限复读）时，单轮思考超过该量直接中止并收场，"
            "防止整群假死；0 关闭",
            "chat",
            95,
            "number",
        ),
    )


class ChatHandoverI18n(ChatDeliveryI18n):
    """会话让渡配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    handover_enabled = translations(
        "会话让渡：允许主智能体把对话窗口让渡给一个全新上下文的智能体（扮演病人/临时人格/剧本主持等场景），"
        "让渡期间用户消息由它直接回复，主会话上下文完全不动；关闭即下线 handover_session 工具与 /qvq handover 命令",
        "會話讓渡：允許主智慧代理把對話視窗讓渡給一個全新上下文的智慧代理（扮演病人/臨時人格/劇本主持等場景），"
        "讓渡期間使用者訊息由它直接回覆，主會話上下文完全不動；關閉即下線 handover_session 工具與 /qvq handover 命令",
        "Session handover: let the main agent hand the chat window to a fresh-context agent (roleplay "
        "patient/temporary persona/script host); during handover it replies directly while the main context stays "
        "untouched; off removes the handover_session tool and /qvq handover command",
        "セッション譲渡：メインエージェントが会話を新しい文脈のエージェント（患者役/一時ペルソナ/脚本進行など）"
        "へ譲渡可能。譲渡中はユーザーへの返信を担当しメイン文脈は不変。オフで handover_session ツールと /qvq handover "
        "コマンドを停止",
        "Передача сессии: главный агент может передать окно диалога новому агенту с чистым контекстом (роль "
        "пациента/временная персона/ведущий сценария); во время передачи он отвечает напрямую, основной контекст не "
        "меняется; выкл. убирает инструмент handover_session и команду /qvq handover",
    )

    handover_max_turns = translations(
        "会话让渡单场最大轮数（每次用户消息计一轮）：到顶自动收场并在主会话留一行注记；工具/命令可按场覆盖（工具钳制 "
        "2-100）",
        "會話讓渡單場最大輪數（每次使用者訊息計一輪）：到頂自動收場並在主會話留一行注記；工具/命令可按場覆蓋（工具鉗制 "
        "2-100）",
        "Max turns per handover (each user message counts): auto-finish at the cap with a one-line note in the main "
        "session; tools/commands may override (tool clamps to 2-100)",
        "セッション譲渡の最大ターン数（ユーザーメッセージごとに 1）：上限で自動終了しメインセッションに 1 行注記。"
        "ツール/コマンドで個別上書き可（ツールは 2-100 に制限）",
        "Максимум ходов одной передачи (каждое сообщение пользователя — ход): по достижении завершается с заметкой в "
        "основной сессии; инструменты/команды могут переопределить (инструмент ограничивает 2–100)",
    )

    handover_idle_minutes = translations(
        "会话让渡空闲超时（分钟）：超过该时长没有新消息自动收场并在主会话留一行注记；0 "
        "关闭（仅靠轮数上限与手动结束收场）",
        "會話讓渡空閒逾時（分鐘）：超過該時長沒有新訊息自動收場並在主會話留一行注記；0 "
        "關閉（僅靠輪數上限與手動結束收場）",
        "Handover idle timeout in minutes: finish automatically after this long without new messages and leave a note "
        "in the main session; 0 = off (only turn cap/manual end)",
        "セッション譲渡のアイドルタイムアウト（分）：この時間新規メッセージが無ければ自動終了しメインセッションに 1 "
        "行注記。0 でオフ（ターン上限と手動終了のみ）",
        "Тайм-аут простоя передачи в минутах: автоматически завершить без новых сообщений и оставить заметку в "
        "основной сессии; 0 — выкл. (только лимит ходов/ручное завершение)",
    )

    handover_turn_timeout = translations(
        "让渡回合专属超时（秒）：卡死/流口水的让渡回合到点中止，远短于主回合的 turn_timeout（900s）"
        "——让渡占锁曾让整群假死一刻钟；0 跟随全局 turn_timeout",
        "讓渡回合專屬逾時（秒）：卡死/流口水的讓渡回合到點中止，遠短於主回合的 turn_timeout（900s）"
        "——讓渡占鎖曾讓整群假死一刻鐘；0 跟隨全域 turn_timeout",
        "Handover turn timeout in seconds: abort stuck handover turns sooner than the main turn_timeout (900s) — a "
        "locked handover once froze the whole group for 15 minutes; 0 follows the global turn_timeout",
        "譲渡ターン専用タイムアウト（秒）：停止/延々と続く譲渡ターンを打ち切る。メインの turn_timeout（900s）"
        "よりずっと短く——過去にロックでグループ全体が 15 分停止した事例あり。0 はグローバル turn_timeout に従う",
        "Тайм-аут хода передачи (сек): прерывать зависший ход раньше основного turn_timeout (900 с) — блокировка "
        "передачи однажды заморозила группу на 15 минут; 0 — следовать глобальному turn_timeout",
    )

    handover_think_cap = translations(
        "让渡单轮思考流字符上限：推理模型对着收场守则反复纠结（思考无限复读）时，单轮思考超过该量直接中止并收场，"
        "防止整群假死；0 关闭",
        "讓渡單輪思考流字元上限：推理模型對著收場守則反覆糾結（思考無限複讀）時，單輪思考超過該量直接中止並收場，"
        "防止整群假死；0 關閉",
        "Max thinking characters per handover turn: abort and finish when a reasoning model loops over closing rules "
        "beyond this cap, preventing group freezes; 0 = off",
        "譲渡 1 ターンの思考文字数上限：推論モデルが終了ルールを延々反復する場合、"
        "この上限を超えたら中断して収束しグループ停止を防ぐ。0=オフ",
        "Лимит символов размышлений на ход передачи: при зацикливании reasoning-модели на правилах завершения ход "
        "прерывается и завершается, чтобы группа не зависла; 0 — выкл.",
    )
