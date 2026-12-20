"""投递配置
投递领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .chat_persona import ChatPersonaConfig, ChatPersonaI18n
from .meta import describe, translations

__all__ = ["ChatDeliveryConfig", "ChatDeliveryI18n"]


@dataclass
class ChatDeliveryConfig(ChatPersonaConfig):
    """投递配置字段（设置页分组 `chat`）"""

    forward_platforms: list[str] = field(
        default_factory=lambda: ["*"],
        metadata=describe(
            "forward_platforms", "允许合并转发的平台（支持通配 * 与前缀，如 onebot*）；* 表示全部", "chat", 19, "list"
        ),
    )

    no_forward_platforms: list[str] = field(
        default_factory=list,
        metadata=describe(
            "no_forward_platforms",
            "禁止合并转发的平台黑名单（命中即使支持也不合并，优先级高于白名单）",
            "chat",
            20,
            "list",
        ),
    )

    forward_min_messages: int = field(
        default=3,
        metadata=describe(
            "forward_min_messages",
            "合并转发的最小 AI 发言段数：本次运行中 AI 的回复达到该段数才打包合并卡（0 关闭自动合并，仍可用 [[转发]] "
            "强制）",
            "chat",
            21,
            "number",
        ),
    )

    forward_threshold: int = field(
        default=600,
        metadata=describe(
            "forward_threshold",
            "send_message 工具发送的文本超过该字符数自动打包合并转发（0 关闭）；回复是否打包不看长度，看 AI 发言段数",
            "chat",
            22,
            "number",
        ),
    )

    forward_reply_chars: int = field(
        default=0,
        metadata=describe(
            "forward_reply_chars",
            "主回复长度打包阈值（字符）：AI 最终回复达到该长度时整条打包为合并转发卡（0 关闭）。独立于 "
            "forward_threshold（仅约束 send_message 工具发送）；触发时无视 forward_min_messages 与 "
            "forward_structure_aware，结论保留在卡内、不按 forward_external_reply 直发卡外",
            "chat",
            86,
            "number",
        ),
    )

    reply_split: str = field(
        default="paragraph",
        metadata=describe(
            "reply_split",
            "纯对话分段回复：paragraph 按空行/段落切段连发模拟真人节奏 / off 单条发送；工具任务始终合并转发不分段",
            "chat",
            31,
            "select",
            ["paragraph", "off"],
        ),
    )

    split_min_length: int = field(
        default=120,
        metadata=describe("split_min_length", "分段回复的最小触发长度（字符），低于此值单条发送", "chat", 32, "number"),
    )

    split_delay: float = field(
        default=1.2, metadata=describe("split_delay", "分段回复每段之间的间隔秒数", "chat", 33, "number")
    )

    sentence_split: bool = field(
        default=False,
        metadata=describe("sentence_split", "段内超长时按句切分（拟人节奏，关闭则仅按段落切分）", "chat", 34, "switch"),
    )

    sentence_max: int = field(
        default=80, metadata=describe("sentence_max", "句级切分时每段打包的字数上限", "chat", 35, "number")
    )

    typing_speed: int = field(
        default=25, metadata=describe("typing_speed", "拟人打字速度（字/秒），决定段间延迟时长", "chat", 36, "number")
    )

    split_jitter: float = field(
        default=0.35,
        metadata=describe(
            "split_jitter", "段间延迟随机抖动幅度（0-1，模拟输入停顿）", "chat", 37, "number", minimum=0, maximum=1
        ),
    )

    min_delay: float = field(
        default=0.5, metadata=describe("min_delay", "单段发送延迟下限（秒）", "chat", 38, "number")
    )

    max_delay: float = field(
        default=6.0, metadata=describe("max_delay", "单段发送延迟上限（秒）", "chat", 39, "number")
    )

    total_delay_cap: int = field(
        default=20,
        metadata=describe("total_delay_cap", "整条回复分段总延迟上限（秒），超出按比例压缩", "chat", 40, "number"),
    )

    max_parts: int = field(
        default=6, metadata=describe("max_parts", "分段发送条数上限（超出的段落合并）", "chat", 41, "number")
    )

    delivery_profiles: dict = field(
        default_factory=dict,
        metadata=describe(
            "delivery_profiles",
            '按平台覆盖投递参数（如 {"onebot11": {"max_parts": 3}}，支持前缀通配）',
            "chat",
            80,
            "json",
        ),
    )

    forward_structure_aware: bool = field(
        default=False,
        metadata=describe(
            "forward_structure_aware",
            "结构感知合并转发：代码块/表格/列表占比达标的回复才打包转发，纯寒暄多段直发",
            "chat",
            23,
            "switch",
        ),
    )

    send_retry: int = field(
        default=1, metadata=describe("send_retry", "发送失败（超时/网络类错误）重试次数", "chat", 77, "number")
    )

    retry_delay: float = field(
        default=1.5, metadata=describe("retry_delay", "重试退避基数（秒），指数递增", "chat", 78, "number")
    )

    pending_send_max: int = field(
        default=10,
        metadata=describe("pending_send_max", "发送失败待重发队列每会话上限（FIFO 淘汰）", "chat", 79, "number"),
    )

    forward_exclude_trace: bool = field(
        default=False,
        metadata=describe(
            "forward_exclude_trace",
            "合并转发卡不生成「执行过程」工具节点（纯结论卡片，过程仍可在网页端查看）",
            "chat",
            27,
            "switch",
        ),
    )

    forward_external_reply: bool = field(
        default=True,
        metadata=describe(
            "forward_external_reply",
            "转发卡外直发结论：合并转发只装执行过程与中间发言，最终结论性回复以普通消息直发到卡外（结论不进卡，"
            "避免重复）；关闭则回到旧行为（结论只在卡内）",
            "chat",
            24,
            "switch",
        ),
    )

    forward_args_chars: int = field(
        default=140,
        metadata=describe(
            "forward_args_chars",
            "转发卡「执行过程」节点参数摘要的截断字符数（0 恢复默认 140；调大可减少显示不全）",
            "chat",
            25,
            "number",
        ),
    )

    forward_output_chars: int = field(
        default=500,
        metadata=describe(
            "forward_output_chars",
            "转发卡「执行过程」节点输出摘要的截断字符数（默认 500，旧值 180 常显示不全；0 恢复默认）",
            "chat",
            26,
            "number",
        ),
    )

    reply_quote: str = field(
        default="auto",
        metadata=describe(
            "reply_quote",
            "引用回复：auto=自适应（私聊不引用——对方就是在和你说；群聊 @/唤醒词引用——多人环境明确指向；"
            "插话不引用——没人问它）/ on 全部引用 / off 全部不引用。分段发送仅首段引用；平台不支持引用时自动跳过",
            "chat",
            71,
            "select",
            ["auto", "on", "off"],
        ),
    )

    media_markers: bool = field(
        default=True,
        metadata=describe(
            "media_markers",
            "内联媒体标记：AI 可直接在回复正文里写 [表情:关键词]/[语音:文本]，"
            "投递层换成真实表情包/语音（需要已装表情包、TTS 等供方模块；供方缺失时自动降级，不把标记发给用户）",
            "chat",
            89,
            "switch",
        ),
    )

    media_marker_max: int = field(
        default=3,
        metadata=describe(
            "media_marker_max",
            "单条回复最多转换的内联媒体标记数：超出部分连同内容丢弃（防刷屏），建议 1-3",
            "chat",
            90,
            "number",
            minimum=1,
            maximum=10,
            step=1,
        ),
    )


class ChatDeliveryI18n(ChatPersonaI18n):
    """投递配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    forward_platforms = translations(
        "允许合并转发的平台（支持通配 * 与前缀，如 onebot*）；* 表示全部",
        "允許合并转发的平台（支持通配 * 与前缀，如 onebot*）；* 表示全部",
        "Platforms allowed to merge-forward (wildcard * or prefix, e.g. onebot*); * = all",
        "マージ転送を許可するプラットフォーム（ワイルドカード * と前方一致に対応、例 onebot*）。* は全部",
        "Платформы, которым разрешена пересылка объединением (маска * и префикс, напр. onebot*); * — все",
    )

    no_forward_platforms = translations(
        "禁止合并转发的平台黑名单（命中即使支持也不合并，优先级高于白名单）",
        "禁止合并转发的平台黑名單（命中即使支持也不合并，优先级高于白名單）",
        "Platforms banned from merge-forward (overrides the whitelist)",
        "マージ転送を禁止するプラットフォームのブラックリスト（該当時は対応していても転送しない。"
        "ホワイトリストより優先）",
        "Чёрный список платформ, которым запрещена пересылка объединением (при совпадении не пересылается даже при "
        "поддержке; приоритетнее белого списка)",
    )

    forward_min_messages = translations(
        "合并转发的最小 AI 发言段数：本次运行中 AI 的回复达到该段数才打包合并卡（0 关闭自动合并，仍可用 [[转发]] 强制）"
        "",
        "合并转发的最小 AI 發言段数：本次运行中 AI 的回覆达到该段数才打包合并卡（0 关闭自動合并，仍可用 [[转发]] 强制）"
        "",
        "Minimum AI segments in a run before the reply is packed as a merged-forward card (0 disables auto-pack; "
        "[[转发]] still forces it)",
        "マージ転送の最小 AI 発言セグメント数：今回の実行で AI の返信がこのセグメント数に達したらマージカードへ梱包"
        "（0 で自動マージ無効、[[转发]] での強制は可能）",
        "Минимум сегментов ответа ИИ для упаковки в карточку пересылки (0 — отключить автоупаковку; "
        "[[转发]] по-прежнему принудительно)",
    )

    forward_threshold = translations(
        "任务类回复超过该字符数转为合并转发；纯对话需两倍长度（0 关闭）",
        "任務類回覆超過該字元數轉為合併轉發；純對話需兩倍長度（0 關閉）",
        "Task replies over this length become forward messages; plain chat needs double (0 disables)",
        "タスク系返信の変換閾値（会話は2倍、0 で無効）",
        "Порог для задач; обычный чат — вдвое больше (0 — выкл)",
    )

    forward_reply_chars = translations(
        "主回复长度打包阈值（字符）：AI 最终回复达到该长度时整条打包为合并转发卡（0 关闭）。独立于 "
        "forward_threshold（仅约束 send_message 工具发送）；触发时无视 forward_min_messages 与 "
        "forward_structure_aware，结论保留在卡内、不按 forward_external_reply 直发卡外",
        "主回覆長度打包閾值（字元）：AI 最終回覆達到該長度時整條打包為合併轉發卡（0 關閉）。獨立於 "
        "forward_threshold（僅約束 send_message 工具發送）；觸發時無視 forward_min_messages 與 "
        "forward_structure_aware，結論保留在卡內、不按 forward_external_reply 直發卡外",
        "Main reply packing threshold (chars): pack the whole final reply into a merged-forward card when it reaches "
        "this length (0 = off). Independent of forward_threshold (send_message only); bypasses forward_min_messages "
        "and forward_structure_aware, keeping the conclusion inside the card",
        "メイン返信のパッケージ閾値（文字）：最終返信がこの長さに達するとカード化してまとめて転送（0=オフ）。"
        "forward_threshold とは独立。forward_min_messages と forward_structure_aware を無視し結論はカード内に保持",
        "Порог упаковки основного ответа (символы): при достижении длины весь ответ уходит карточкой пересылки (0 — "
        "выкл.). Не зависит от forward_threshold; игнорирует forward_min_messages и forward_structure_aware, "
        "заключение остаётся в карточке",
    )

    reply_split = translations(
        "纯对话分段回复：paragraph 按空行/段落切段连发模拟真人节奏 / off 单条发送；工具任务始终合并转发不分段",
        "纯对话分段回覆：paragraph 按空行/段落切段连发模拟真人节奏 / off 单条发送；工具任务始终合并转发不分段",
        "Plain-chat splitting: paragraph = split by blank lines to mimic human rhythm / off = single message; tool "
        "tasks always merge-forward",
        "純会話の分割返信：paragraph は空行/段落で分割連送し人間のリズムを模倣 / off は 1 通で送信。"
        "ツールタスクは常にマージ転送で分割しない",
        "Разбивка ответов в обычном чате: paragraph — резать по пустым строкам/абзацам и слать подряд, имитируя живой "
        "ритм / off — одним сообщением; задачи с инструментами всегда пересылкой объединением без разбивки",
    )

    split_min_length = translations(
        "分段回复的最小触发长度（字符），低于此值单条发送",
        "分段回覆的最小觸發长度（字符），低于此值单条发送",
        "Minimum total length before splitting kicks in",
        "分割返信の最小トリガー長（文字）。未満なら 1 通で送信",
        "Минимальная длина для запуска разбивки (символы); ниже — одним сообщением",
    )

    split_delay = translations(
        "分段回复每段之间的间隔秒数",
        "分段回覆每段之间的间隔秒数",
        "Base delay between split segments (seconds)",
        "分割返信の各セグメント間の間隔秒数",
        "Пауза в секундах между сегментами разбитого ответа",
    )

    sentence_split = translations(
        "段内超长时按句切分（拟人节奏，关闭则仅按段落切分）",
        "段内超长时按句切分（拟人节奏，关闭则仅按段落切分）",
        "Split overlong paragraphs by sentence (human-like rhythm; off = paragraph-only splitting)",
        "段落内が超長いとき文単位で分割（擬人リズム。オフなら段落単位のみで分割）",
        "Резать сверхдлинные абзацы по предложениям (живой ритм; выкл. — разбивка только по абзацам)",
    )

    sentence_max = translations(
        "句级切分时每段打包的字数上限",
        "句级切分时每段打包的字数上限",
        "Max characters per sentence segment",
        "文単位分割時に 1 セグメントへ梱包する文字数上限",
        "Лимит символов на сегмент при разбивке по предложениям",
    )

    typing_speed = translations(
        "拟人打字速度（字/秒），决定段间延迟时长",
        "拟人打字速度（字/秒），决定段间延遲时长",
        "Human-like typing speed (chars/second), determines the inter-segment delay",
        "擬人タイピング速度（字/秒）。セグメント間の遅延時間を決める",
        "Скорость «человеческого» набора (знаков/сек), определяет задержку между сегментами",
    )

    split_jitter = translations(
        "段间延迟随机抖动幅度（0-1，模拟输入停顿）",
        "段间延遲随机抖动幅度（0-1，模拟輸入停顿）",
        "Random jitter ratio for split delays (0-1)",
        "セグメント間遅延のランダム振れ幅（0-1、入力の間を模倣）",
        "Разброс случайного джиттера межсегментных задержек (0-1, имитация пауз набора)",
    )

    min_delay = translations(
        "单段发送延迟下限（秒）",
        "单段发送延遲下限（秒）",
        "Minimum delay between segments (seconds)",
        "1 セグメント送信遅延の下限（秒）",
        "Нижняя граница задержки отправки сегмента (сек)",
    )

    max_delay = translations(
        "单段发送延迟上限（秒）",
        "单段发送延遲上限（秒）",
        "Maximum delay between segments (seconds)",
        "1 セグメント送信遅延の上限（秒）",
        "Верхняя граница задержки отправки сегмента (сек)",
    )

    total_delay_cap = translations(
        "整条回复分段总延迟上限（秒），超出按比例压缩",
        "整条回覆分段总延遲上限（秒），超出按比例壓縮",
        "Total delay cap across a reply's segments (seconds); when exceeded, delays shrink proportionally",
        "返信全体のセグメント総遅延上限（秒）。超過時は比例圧縮",
        "Предел суммарной задержки сегментов ответа (сек); при превышении задержки сжимаются пропорционально",
    )

    max_parts = translations(
        "分段发送条数上限（超出的段落合并）",
        "分段发送条数上限（超出的段落合并）",
        "Max segments per send (extra segments merged)",
        "分割送信のセグメント数上限（超過分はマージ）",
        "Лимит сегментов при отправке (лишние объединяются)",
    )

    delivery_profiles = translations(
        "按平台覆盖投递参数（如 {\\",
        "按平台覆盖投递参数（如 {\\",
        "Per-platform delivery overrides (e.g. {'onebot11': {'max_parts': 3}}; supports prefix wildcards)",
        "プラットフォーム別の配信パラメータ上書き（例 {'onebot11': {'max_parts': 3}}、前方一致ワイルドカード対応）",
        "Переопределение параметров доставки по платформам (напр. {'onebot11': {'max_parts': 3}}; поддерживаются "
        "префиксные маски)",
    )

    forward_structure_aware = translations(
        "结构感知合并转发：代码块/表格/列表占比达标的回复才打包转发，纯寒暄多段直发",
        "結構感知合并转发：代码塊/表格/列表占比达标的回覆才打包转发，纯寒暄多段直发",
        "Structure-aware merge-forward: only pack replies with enough code/tables/lists; plain chats are sent directly",
        "構造認識マージ転送：コードブロック/表/リストの比率が基準を満たす返信のみ梱包転送し、"
        "純雑談の複数セグメントは直接送信",
        "Пересылка с учётом структуры: упаковываются только ответы с достаточной долей кода/таблиц/списков; простые "
        "многосегментные беседы отправляются напрямую",
    )

    send_retry = translations(
        "发送失败（超时/网络类错误）重试次数",
        "发送失敗（逾時/网络类错误）重试次数",
        "Retries for failed sends (timeout/network errors)",
        "送信失敗（タイムアウト/ネットワーク系エラー）時の再試行回数",
        "Число повторов при неудаче отправки (тайм-аут/сетевые ошибки)",
    )

    retry_delay = translations(
        "重试退避基数（秒），指数递增",
        "重试退避基数（秒），指数递增",
        "Retry backoff base in seconds (exponential)",
        "再試行バックオフの基数秒（指数的に増加）",
        "База отсрочки повторов в секундах (экспоненциально)",
    )

    pending_send_max = translations(
        "发送失败待重发队列每会话上限（FIFO 淘汰）",
        "发送失敗待重发佇列每会话上限（FIFO 淘汰）",
        "Max entries per session in the failed-send queue (FIFO eviction)",
        "送信失敗の再送キューのセッションあたり上限（FIFO で追い出し）",
        "Лимит очереди неудачных отправок на сессию (вытеснение FIFO)",
    )

    forward_exclude_trace = translations(
        "合并转发卡不生成「执行过程」工具节点（纯结论卡片，过程仍可在网页端查看）",
        "合并转发卡不生成「执行过程」工具节点（纯结论卡片，过程仍可在网页端查看）",
        "Merged-forward cards skip the execution-trace node (conclusion-only cards; trace still on the web)",
        "マージ転送カードは「実行過程」ツールノードを生成しない（結論のみのカード。過程は Web 側で閲覧可）",
        "Карточки пересылки не создают узел инструментов с «процессом выполнения» (карточка только с выводом; процесс "
        "доступен на веб-панели)",
    )

    forward_external_reply = translations(
        "转发卡外直发结论：合并转发只装执行过程与中间发言，最终结论性回复以普通消息直发到卡外（结论不进卡，避免重复）；"
        "关闭则回到旧行为（结论只在卡内）",
        "轉發卡外直發結論：合併轉發只裝執行過程與中間發言，最終結論性回覆以普通訊息直發到卡外（結論不進卡，避免重複）；"
        "關閉則回到舊行為",
        "Send the final conclusion outside the forward card: the card carries only the process and mid-run messages. "
        "Off restores the old behavior (conclusion only inside the card).",
        "転送カードの外に最終結論を直送：カードには実行過程と途中発言のみ。オフで従来動作（結論はカード内のみ）。",
        "Отправлять финальный вывод вне карты пересылки: в карте только процесс и промежуточные реплики. Выкл. — "
        "прежнее поведение (вывод только в карте).",
    )

    forward_args_chars = translations(
        "转发卡「执行过程」节点参数摘要的截断字符数（0 恢复默认 140；调大可减少显示不全）",
        "轉發卡「執行過程」節點參數摘要的截斷字元數（0 恢復預設 140）",
        "Character limit for tool-argument summaries in the forward card's process nodes (0 = default 140)",
        "転送カードの実行過程ノードの引数要約の文字数上限（0 = 既定 140）",
        "Лимит символов для сводки аргументов в узлах процесса карты (0 = по умолчанию 140)",
    )

    forward_output_chars = translations(
        "转发卡「执行过程」节点输出摘要的截断字符数（默认 500，旧值 180 常显示不全；0 恢复默认）",
        "轉發卡「執行過程」節點輸出摘要的截斷字元數（預設 500；0 恢復預設）",
        "Character limit for tool-output summaries in the forward card's process nodes (default 500)",
        "転送カードの実行過程ノードの出力要約の文字数上限（既定 500）",
        "Лимит символов для сводки вывода инструментов в узлах процесса (по умолчанию 500)",
    )

    reply_quote = translations(
        "引用回复：常规回复引用触发消息（分段发送仅首段引用；平台不支持引用时自动跳过）。工具发送的引用由模型经 "
        "send_message 的 reply_to 显式指定",
        "引用回覆：常規回覆引用觸發訊息（分段僅首段引用；平台不支援時自動跳過）。工具發送的引用由模型經 send_message "
        "的 reply_to 指定",
        "Quote the triggering message on normal replies (only the first segment when splitting; skipped when "
        "unsupported). Tool sends quote via send_message's reply_to.",
        "通常の返信でトリガーメッセージを引用（分割時は最初のみ。非対応プラットフォームではスキップ）。"
        "ツール送信の引用は send_message の reply_to で指定。",
        "Цитировать сообщение-триггер в обычных ответах (при разбиении — только первый фрагмент; пропускается, если "
        "платформа не поддерживает). Для инструментов — reply_to в send_message.",
    )

    media_markers = translations(
        "内联媒体标记：AI 可直接在回复正文里写 [表情:关键词]/[语音:文本]，投递层换成真实表情包/语音（需要已装表情包、"
        "TTS 等供方模块；供方缺失时自动降级，不把标记发给用户）",
        "內聯媒體標記：AI 可直接在回覆正文裡寫 [表情:關鍵詞]/[語音:文本]，投遞層換成真實表情包/語音（需要已裝表情包、"
        "TTS 等供方模組；供方缺失時自動降級，不把標記發給使用者）",
        "Inline media markers: the AI may write [sticker:keyword]/[voice:text] in replies and delivery swaps them for "
        "real stickers/voice (requires sticker/TTS provider modules; if missing, degrade silently instead of leaking "
        "markers)",
        "インラインメディアマーカー：AI が返信本文に [スタンプ:キーワード]/[音声:テキスト] "
        "と書くと配信層が実際のスタンプ/音声に置換（スタンプ/TTS 提供モジュールが必要。"
        "無い場合は自動降級しマーカーを送らない）",
        "Встроенные медиа-маркеры: AI может писать в ответе [стикер:ключевое слово]/[голос:текст], слой доставки "
        "заменяет их на реальные стикеры/голос (нужны модули-поставщики; при отсутствии — плавная деградация без "
        "утечки маркеров)",
    )

    media_marker_max = translations(
        "单条回复最多转换的内联媒体标记数：超出部分连同内容丢弃（防刷屏），建议 1-3",
        "單條回覆最多轉換的內聯媒體標記數：超出部分連同內容丟棄（防刷屏），建議 1-3",
        "Max inline media markers converted per reply: extras are dropped with their content (anti-spam); 1-3 "
        "recommended",
        "1 返信で変換するインラインメディアマーカーの最大数：超過分は内容ごと破棄（連投防止）、1〜3 推奨",
        "Максимум медиа-маркеров на ответ: лишние отбрасываются вместе с содержимым (антиспам); рекомендуется 1–3",
    )
