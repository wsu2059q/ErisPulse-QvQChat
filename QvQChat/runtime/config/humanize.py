"""拟人化配置
拟人化领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .access import AccessConfig, AccessI18n
from .meta import describe, translations

__all__ = ["HumanizeConfig", "HumanizeI18n"]


@dataclass
class HumanizeConfig(AccessConfig):
    """拟人化配置字段"""

    debounce_mention_seconds: float = field(
        default=1.0,
        metadata=describe(
            "debounce_mention_seconds",
            "被 @/前缀命中触发时的防抖窗口（秒）：窗口内后续消息并入本次请求；0 使用群聊窗口",
            "humanize",
            1,
            "number",
        ),
    )

    debounce_group_seconds: float = field(
        default=2.0,
        metadata=describe(
            "debounce_group_seconds", "普通群消息的聚合窗口（秒）；0 使用 aggregate_window", "humanize", 2, "number"
        ),
    )

    humanize_echo_filter: bool = field(
        default=True,
        metadata=describe(
            "humanize_echo_filter",
            "丢弃适配器回投的自身出站消息（防回声在防抖窗口内触发二次决策）",
            "humanize",
            3,
            "switch",
        ),
    )

    humanize_filter_enabled: bool = field(
        default=False,
        metadata=describe(
            "humanize_filter_enabled",
            "输出过滤器：复述对方上条时重答一次；句数超限按句号截断；结尾硬造反问去掉（失败不阻塞发送）",
            "humanize",
            4,
            "switch",
        ),
    )

    meta_strip: bool = field(
        default=True,
        metadata=describe(
            "meta_strip",
            "元文本剥离：回复首段是思考/策略/分析过程（如「回复策略：…」）而后面还有正文时自动剥掉首段再发送（默认开；"
            "失败不阻塞发送）",
            "humanize",
            5,
            "switch",
        ),
    )

    humanize_filter_max_sentences: int = field(
        default=3,
        metadata=describe(
            "humanize_filter_max_sentences",
            "输出过滤器：单次回复句数上限，超出按句号边界截断（0 关闭句数与复述检测）",
            "humanize",
            5,
            "number",
        ),
    )

    humanize_recall_interval_hours: int = field(
        default=72,
        metadata=describe(
            "humanize_recall_interval_hours",
            "「记得你」记忆回捞提示的最小间隔（小时/用户，0 关闭该提示；相关记忆本身仍正常注入）",
            "humanize",
            6,
            "number",
        ),
    )

    humanize_recall_on_cold_only: bool = field(
        default=True,
        metadata=describe(
            "humanize_recall_on_cold_only",
            "回捞提示仅在对方先发起对话的回合出现，任务/定时触发的回合不提旧事",
            "humanize",
            7,
            "switch",
        ),
    )

    humanize_budget_seconds: float = field(
        default=7.0,
        metadata=describe(
            "humanize_budget_seconds",
            "单次回复总响应预算（秒，防抖+生成+打字延迟）：超时按 延迟减半→归零→多条合并为一条 降级，"
            "话一定说完只是放弃节奏；0 关闭",
            "humanize",
            8,
            "number",
            minimum=0,
            maximum=60,
        ),
    )

    humanize_interrupt: bool = field(
        default=True,
        metadata=describe(
            "humanize_interrupt",
            "硬打断：上一轮回复还没发完时，收到强信号立即丢弃未发短句，新消息优先处理（已发出的句子不撤）",
            "humanize",
            9,
            "switch",
        ),
    )

    humanize_interrupt_signals: list[str] = field(
        default_factory=lambda: ["mention", "reply", "burst", "urge"],
        metadata=describe(
            "humanize_interrupt_signals",
            "硬打断信号：mention=被@ reply=引用回复 burst=同一人10秒内连发 urge=催促词",
            "humanize",
            10,
            "checks",
            options=["mention", "reply", "burst", "urge"],
            items="interrupt_signals",
        ),
    )

    humanize_recall_message: bool = field(
        default=True,
        metadata=describe(
            "humanize_recall_message",
            "打断信号含纠错词（撤回/说错/发错）时，主动撤回机器人上一条消息（平台需支持 delete_msg，失败静默）",
            "humanize",
            11,
            "switch",
        ),
    )


class HumanizeI18n(AccessI18n):
    """拟人化配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    debounce_mention_seconds = translations(
        "被 @/前缀命中触发时的防抖窗口（秒）：窗口内后续消息并入本次请求；0 使用群聊窗口",
        "被 @/前缀命中觸發时的防抖窗口（秒）：窗口内后续訊息并入本次请求；0 使用群聊窗口",
        "Debounce window in seconds when @-mentioned or prefix-triggered; 0 = use group window",
        "@/前方一致でトリガーされたときのデバウンス窓（秒）：窓内の後続メッセージは今回のリクエストへ統合。"
        "0 でグループ窓を使用",
        "Окно дебаунса (сек) при срабатывании через @/префикс: последующие сообщения в окне присоединяются к текущему "
        "запросу; 0 — использовать групповое окно",
    )

    debounce_group_seconds = translations(
        "普通群消息的聚合窗口（秒）；0 使用 aggregate_window",
        "普通群訊息的聚合窗口（秒）；0 使用 aggregate_window",
        "Aggregation window in seconds for normal group messages; 0 = use aggregate_window",
        "通常グループメッセージの集約窓（秒）。0 で aggregate_window を使用",
        "Окно агрегации обычных групповых сообщений (сек); 0 — использовать aggregate_window",
    )

    humanize_echo_filter = translations(
        "丢弃适配器回投的自身出站消息（防回声在防抖窗口内触发二次决策）",
        "丢弃適配器回投的自身出站訊息（防回聲在防抖窗口内觸發二次决策）",
        "Drop the adapter echoing back our own outbound messages (prevents self-triggering)",
        "アダプターがエコーバックする自身の送信メッセージを破棄（デバウンス窓内のエコーで二次判定が起きるのを防ぐ）",
        "Отбрасывать эхо собственных исходящих сообщений от адаптера (чтобы эхо в окне дебаунса не запускало "
        "повторное решение)",
    )

    humanize_filter_enabled = translations(
        "输出过滤器：复述对方上条时重答一次；句数超限按句号截断；结尾硬造反问去掉（失败不阻塞发送）",
        "輸出過濾器：复述对方上条时重答一次；句数超限按句号截断；结尾硬造反问去掉（失敗不阻塞发送）",
        "Reply filter: re-answer once when restating the user, trim long replies, strip forced trailing questions",
        "出力フィルタ：相手の直前発言を復唱していたら一度だけ再回答、文数超過は句点で切り詰め、"
        "文末の無理な反問は除去（失敗しても送信はブロックしない）",
        "Фильтр ответов: один раз переспросить при пересказе реплики пользователя, обрезать слишком длинные ответы, "
        "убирать натужные встречные вопросы в конце (сбой не блокирует отправку)",
    )

    meta_strip = translations(
        "元文本剥离：回复首段是思考/策略/分析过程（如「回复策略：…」）而后面还有正文时自动剥掉首段再发送（默认开；"
        "失败不阻塞发送）",
        "元文本剝離：回覆首段是思考/策略/分析過程（如「回覆策略：…」）而後面還有正文時自動剝掉首段再發送（預設開；"
        "失敗不阻塞發送）",
        'Meta-text stripping: remove a leading thinking/strategy/analysis paragraph (e.g. "Reply strategy: ...") when '
        "real content follows (on by default; failures never block sending)",
        "メタテキスト除去：返信の先頭が思考/戦略/分析（例「返信戦略：…」）で本文が続く場合、"
        "先頭段落を除去して送信（既定オン、失敗しても送信は継続）",
        "Удаление метатекста: если ответ начинается с рассуждения/стратегии/анализа (напр. «Стратегия ответа: …»), а "
        "далее есть текст, первый абзац удаляется (вкл. по умолчанию; ошибка не блокирует отправку)",
    )

    humanize_filter_max_sentences = translations(
        "输出过滤器：单次回复句数上限，超出按句号边界截断（0 关闭句数与复述检测）",
        "輸出過濾器：單次回覆句数上限，超出按句号边界截断（0 关闭句数与复述检测）",
        "Max sentences per reply in the filter (0 disables sentence and parrot checks)",
        "出力フィルタ：1 回の返信の文数上限、超過は句点境界で切り詰め（0 で文数と復唱検出を無効）",
        "Фильтр ответов: предел предложений на один ответ, лишнее обрезается по границам предложений (0 — отключить "
        "проверки предложений и пересказа)",
    )

    humanize_recall_interval_hours = translations(
        "「记得你」记忆回捞提示的最小间隔（小时/用户，0 关闭该提示；相关记忆本身仍正常注入）",
        "「记得你」记忆回捞提示的最小间隔（小时/用户，0 关闭该提示；相关记忆本身仍正常注入）",
        "Minimum hours between memory callbacks per user (0 disables the hint)",
        "「覚えてるよ」記憶リマインドの最小間隔（時間/ユーザー、0 でこのヒントを無効化。"
        "関連記憶自体は通常どおり注入される）",
        "Минимальный интервал подсказок «помню тебя» (часов на пользователя, 0 — отключить подсказку; сами "
        "релевантные воспоминания по-прежнему внедряются)",
    )

    humanize_recall_on_cold_only = translations(
        "回捞提示仅在对方先发起对话的回合出现，任务/定时触发的回合不提旧事",
        "回捞提示仅在对方先发起对话的回合出现，任务/定时觸發的回合不提旧事",
        "Recall hints only on user-initiated turns — never on tasks or scheduled runs",
        "リマインドは相手から会話を仕掛けたターンにのみ出る。タスク/定時トリガーのターンでは昔話をしない",
        "Подсказка появляется только в ходах, начатых собеседником; в ходах задач/расписания о прошлом не вспоминаем",
    )

    humanize_budget_seconds = translations(
        "单次回复总响应预算（秒，防抖+生成+打字延迟）：超时按 延迟减半→归零→多条合并为一条 降级，"
        "话一定说完只是放弃节奏；0 关闭",
        "單次回覆总响应預算（秒，防抖+生成+打字延遲）：逾時按 延遲减半→归零→多条合并为一条 降级，"
        "话一定说完只是放弃节奏；0 关闭",
        "Total response budget per reply in seconds; on overrun degrade typing delay then merge segments; 0 disables",
        "1 回の返信の総応答予算（秒、デバウンス+生成+タイピング遅延）：超過時は 遅延半減→ゼロ→複数セグメントを "
        "1 つに統合 の順に降級。内容は最後まで話しきり、リズムだけを諦める。0 で無効",
        "Общий бюджет ответа (сек, дебаунс+генерация+задержка набора): при превышении деградация по цепочке "
        "задержка вдвое→ноль→слияние сегментов; текст будет сказан целиком, теряется только ритм; 0 — выкл.",
    )

    humanize_interrupt = translations(
        "硬打断：上一轮回复还没发完时，收到强信号立即丢弃未发短句，新消息优先处理（已发出的句子不撤）",
        "硬打断：上一轮回覆还没发完时，收到强信号立即丢弃未发短句，新訊息优先处理（已发出的句子不撤）",
        "Hard interrupt: when strong signals arrive while the previous reply is still sending, unsent segments are "
        "dropped immediately and the new message is handled first (already-sent segments are not recalled)",
        "ハード割込み：前回の返信の送信中に強い信号が来たら未送信セグメントを即破棄し、新メッセージを優先処理"
        "（送信済みの文は取り消さない）",
        "Жёсткое прерывание: если сильный сигнал приходит, пока прошлый ответ ещё отправляется, неотправленные "
        "сегменты немедленно отбрасываются и новое сообщение обрабатывается первым (уже отправленное не отзывается)",
    )

    humanize_interrupt_signals = translations(
        "硬打断信号：mention=被@ reply=引用回复 burst=同一人10秒内连发 urge=催促词",
        "硬打断信号：mention=被@ reply=引用回覆 burst=同一人10秒内连发 urge=催促词",
        "Hard-interrupt signals: mention = being @-ed / reply = reply to the bot / burst = same user sending "
        "repeatedly within 10 seconds / urge = urgency words",
        "ハード割込みの信号：mention=@された reply=引用返信 burst=同一人物が 10 秒以内に連投 urge=催促ワード",
        "Сигналы жёсткого прерывания: mention = упомянули @ / reply = ответ-цитата / burst = один и тот же человек "
        "шлёт подряд в течение 10 секунд / urge = слова-подгон",
    )

    humanize_recall_message = translations(
        "打断信号含纠错词（撤回/说错/发错）时，主动撤回机器人上一条消息（平台需支持 delete_msg，失败静默）",
        "打断信号含纠错词（撤回/说错/发错）时，主动撤回机器人上一条訊息（平台需支持 delete_msg，失敗静默）",
        "Correction words (recall/typo/wrong) also delete the bot's previous message when supported",
        "割込み信号に訂正ワード（撤回/言い間違い/送信ミス）が含まれるとき、ボットの直前メッセージを自主的に取り消す"
        "（プラットフォームは delete_msg 対応が必要、失敗時は無通知）",
        "Если сигнал прерывания содержит слова-исправления (отозвать/оговорился/не то отправил), бот сам отзывает "
        "своё предыдущее сообщение (платформа должна поддерживать delete_msg; при сбое молча)",
    )
