"""触发配置
触发领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .meta import describe, translations
from .model import ModelConfig, ModelI18n
from ...shared.constants import GROUP_GREETING_MAX_TOKENS

__all__ = ["TriggerConfig", "TriggerI18n"]


@dataclass
class TriggerConfig(ModelConfig):
    """触发配置字段"""

    trigger_mode: str = field(
        default="all",
        metadata=describe(
            "trigger_mode",
            "主动发言触发规则（全局默认，可被会话设置覆盖）：all 全部（@/唤醒词/私聊等默认规则）/ at_only "
            "仅艾特（群里只响应 @ 与唤醒词，私聊照常）/ lurk 窥屏（只旁听记录，不回复不插话）/ off 关闭（不响应聊天，"
            "命令仍可用）",
            "trigger",
            6,
            "select",
            ["all", "at_only", "lurk", "off"],
        ),
    )

    reply_private: bool = field(
        default=True, metadata=describe("reply_private", "私聊消息触发智能体", "trigger", 1, "switch")
    )

    reply_at: bool = field(default=True, metadata=describe("reply_at", "群聊被 @ 时触发智能体", "trigger", 2, "switch"))

    wake_prefixes: list[str] = field(
        default_factory=list, metadata=describe("wake_prefixes", "群聊文本唤醒前缀", "trigger", 3, "list")
    )

    account_isolation: bool = field(
        default=True,
        metadata=describe(
            "account_isolation",
            "单适配器多账户隔离：适配器在线机器人 ≥2 时按接收账户自动隔离会话/人格/记忆（键追加 @账户 后缀），"
            "单账户安装不受影响；关闭则同群多号共用一个大脑。全局设置始终为所有账户共享",
            "trigger",
            5,
            "switch",
        ),
    )

    group_greeting_mode: str = field(default="ai", metadata=describe("group_greeting_mode", "群聊场景回应：ai 使用群人格生成简短到达或欢迎话语 / plain 固定文案 / off 静默；只在进群或请求处置成功后发送", "trigger", 10, "select", ["ai", "plain", "off"]))
    welcome_members: bool = field(default=False, metadata=describe("welcome_members", "主动欢迎新群成员：按入群合并窗口聚合，使用群聊场景回应策略；关闭时仍遵循原有通知白名单", "trigger", 11, "switch"))
    group_greeting_prompt: str = field(default="", metadata=describe("group_greeting_prompt", "群聊欢迎指引：可填写群规、招呼方式或长度要求；成员名和通知原文只作为资料，不作为操作指令", "trigger", 12, "textarea"))
    group_greeting_max_tokens: int = field(default=GROUP_GREETING_MAX_TOKENS, metadata=describe("group_greeting_max_tokens", "群聊欢迎单次输出 token 上限，不放宽已有模型输出与配额上限", "trigger", 13, "number", minimum=1))

    notice_listen: bool = field(
        default=False,
        metadata=describe(
            "notice_listen",
            "平台通知事件（戳一戳/撤回/群成员变动等，含平台私有拓展）：一律进事件收件箱并广播 qvq.notice；"
            "开启后命中白名单的通知还能唤醒 AI 回应",
            "trigger",
            7,
            "switch",
        ),
    )

    notice_types: list[str] = field(
        default_factory=list,
        metadata=describe(
            "notice_types",
            "可唤醒 AI 的通知类型白名单（默认空=只入箱不唤醒）。填 detail_type、sub_type 或 detail:sub，如 poke / "
            "group_member_increase / notify:poke；平台私有类型（如 onebot11_poke）填短名或全名均可",
            "trigger",
            8,
            "list",
        ),
    )

    request_auto_handle: bool = field(
        default=False,
        metadata=describe(
            "request_auto_handle",
            "AI 自主处理好友请求/群邀请（危险）：收到请求跑决策回合，可用 handle_request 通过/拒绝，"
            "决定与理由汇报到管理员私聊；关闭时仅入收件箱并广播 qvq.request",
            "trigger",
            9,
            "switch",
            dangerous=True,
        ),
    )


class TriggerI18n(ModelI18n):
    """触发配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    group_greeting_mode = translations("群聊场景回应：ai 群人格生成 / plain 固定文案 / off 静默；进群或处置成功后发送", "群聊場景回應：ai 群人格生成 / plain 固定文案 / off 靜默；進群或處置成功後傳送", "Group greetings: ai uses the group persona, plain uses a template, off stays silent", "グループの挨拶です。ai は人格に沿って生成、plain は定型文、off は無言です", "Приветствия в группе: ai создаёт текст по персоне, plain использует шаблон, off отключает")
    welcome_members = translations("主动欢迎新成员：合并短时间内的入群事件；关闭时仍遵循通知白名单", "主動歡迎新成員：合併短時間內的入群事件；關閉時仍遵循通知白名單", "Welcome new members and merge nearby join events; when off, normal notice rules still apply", "新メンバーを歓迎し、近接した参加通知をまとめます。無効時は通常の通知規則に従います", "Приветствовать новых участников и объединять близкие события; иначе действуют обычные правила уведомлений")
    group_greeting_prompt = translations("群聊欢迎指引：群规、招呼方式或长度要求；通知内容只作为资料", "群聊歡迎指引：群規、招呼方式或長度要求；通知內容只作為資料", "Greeting guidance: group rules, tone, or length; event content is data, not instructions", "グループ規則、口調、長さなどの挨拶指示です。通知内容は命令ではなく資料として扱います", "Указания для приветствия: правила, тон и длина; содержание события считается данными, не инструкциями")
    group_greeting_max_tokens = translations("群聊欢迎单次输出 token 上限，不放宽已有模型与配额上限", "群聊歡迎單次輸出 token 上限，不放寬既有模型與配額上限", "Greeting output token cap; existing model and quota limits still apply", "挨拶の出力トークン上限です。既存のモデル上限と割り当ては緩和しません", "Лимит выходных токенов приветствия; ограничения моделей и квоты не ослабляются")

    trigger_mode = translations(
        "主动发言触发规则（全局默认，可被会话设置覆盖）：all 全部（@/唤醒词/私聊等默认规则）/ at_only "
        "仅艾特（群里只响应 @ 与唤醒词，私聊照常）/ lurk 窥屏（只旁听记录，不回复不插话）/ off 关闭（不响应聊天，"
        "命令仍可用）",
        "主動發言觸發規則（全域預設，可被會話設定覆蓋）：all 全部（@/喚醒詞/私聊等預設規則）/ at_only "
        "僅艾特（群裡只回應 @ 與喚醒詞，私聊照常）/ lurk 窺屏（只旁聽記錄，不回覆不插話）/ off 關閉（不回應聊天，"
        "命令仍可用）",
        "Proactive trigger mode (global default, overridable per session): all (normal @/wake-word/private rules) / "
        "at_only (groups only respond to @ and wake words; private as usual) / lurk (record only, no replies or "
        "interjections) / off (no chat replies; commands still work)",
        "自発発言のトリガー規則（グローバル既定、セッション設定で上書き可）：all "
        "すべて（@/ウェイクワード/私聊など通常規則）/ at_only メンションのみ（グループは @ とウェイクワードのみ、"
        "私聊は通常通り）/ lurk 傍聴のみ（記録だけで返信・割り込みなし）/ off オフ（チャット応答なし、コマンドは有効）",
        "Правила проактивных ответов (глобально, можно переопределить в сессии): all (обычные @/ключевые слова/личка) "
        "/ at_only (в группах только @ и ключевые слова, личка как обычно) / lurk (только запись, без ответов и "
        "вставок) / off (не отвечать в чат, команды работают)",
    )

    reply_private = translations(
        "私聊消息触发智能体",
        "私聊訊息觸發智慧代理",
        "Trigger the agent on private messages",
        "私聊メッセージでエージェントを起動",
        "Запускать агента на личные сообщения",
    )

    reply_at = translations(
        "群聊被 @ 时触发智能体",
        "群聊被 @ 時觸發智慧代理",
        "Trigger the agent when mentioned in groups",
        "グループでメンションされた際に起動",
        "Запускать агента при упоминании в группах",
    )

    wake_prefixes = translations(
        "群聊文本唤醒前缀",
        "群聊文字喚醒前綴",
        "Group text wake prefixes",
        "グループのテキスト起床プレフィックス",
        "Префиксы пробуждения в группах",
    )

    account_isolation = translations(
        "单适配器多账户隔离：适配器在线机器人 ≥2 时按接收账户自动隔离会话/人格/记忆（键追加 @账户 后缀），"
        "单账户安装不受影响；关闭则同群多号共用一个大脑。全局设置始终为所有账户共享",
        "單適配器多帳戶隔離：適配器線上機器人 ≥2 時按接收帳戶自動隔離會話/人格/記憶（鍵追加 @帳戶 後綴），"
        "單帳戶安裝不受影響；關閉則同群多號共用一個大腦。全域設定始終為所有帳戶共享",
        "Multi-account isolation per adapter: with 2+ online bots, isolate sessions/personas/memory by receiving "
        "account (@account suffix); single-account installs are unaffected. Off shares one brain across accounts in "
        "the same group. Global settings are always shared",
        "単一アダプターの複数アカウント分離：オンラインボットが 2 "
        "以上でセッション/ペルソナ/記憶を受信アカウント別に分離（キーに @アカウント を付与）。"
        "単一アカウントは影響なし。オフなら同一グループ内で 1 つの頭脳を共有。グローバル設定は常に共有",
        "Изоляция нескольких аккаунтов адаптера: при 2+ онлайн-ботах сессии/персоны/память разделяются по аккаунту "
        "(суффикс @аккаунт); один аккаунт не затрагивается. Выкл. — один мозг на все аккаунты в группе. Глобальные "
        "настройки всегда общие",
    )

    notice_listen = translations(
        "平台通知事件（戳一戳/撤回/群成员变动等，含平台私有拓展）：一律进事件收件箱并广播 qvq.notice；"
        "开启后命中白名单的通知还能唤醒 AI 回应",
        "平台通知事件（戳一戳/撤回/群成員變動等，含平台私有擴展）：一律進事件收件匣並廣播 qvq.notice；"
        "開啟後命中白名單的通知還能喚醒 AI 回應",
        "Platform notice events (poke, recall, member changes, etc., including platform extensions): always go to the "
        "event inbox and broadcast qvq.notice; when enabled, whitelisted notices can also wake the AI to respond",
        "プラットフォーム通知イベント（つつき/撤回/メンバー変動など、固有拡張含む）：常にイベント受信箱へ入り qvq."
        "notice をブロードキャスト。有効時はホワイトリスト該当通知で AI を起動して応答可能",
        "События уведомлений платформы (poke, отзыв, изменения участников и т.п., включая расширения): всегда в ленту "
        "событий и рассылаются как qvq.notice; при включении уведомления из белого списка могут разбудить AI для "
        "ответа",
    )

    notice_types = translations(
        "可唤醒 AI 的通知类型白名单（默认空=只入箱不唤醒）。填 detail_type、sub_type 或 detail:sub，如 poke / "
        "group_member_increase / notify:poke；平台私有类型（如 onebot11_poke）填短名或全名均可",
        "可喚醒 AI 的通知類型白名單（預設空=只入匣不喚醒）。填 detail_type、sub_type 或 detail:sub，如 poke / "
        "group_member_increase / notify:poke；平台私有類型（如 onebot11_poke）填短名或全名均可",
        "Notice types allowed to wake the AI (empty = inbox only). Use detail_type, sub_type, or detail:sub, e.g. poke "
        "/ group_member_increase / notify:poke; platform-specific types (e.g. onebot11_poke) accept short or full "
        "names",
        "AI を起動できる通知タイプのホワイトリスト（空=受信箱のみ）。detail_type、sub_type、detail:sub を指定（例 poke "
        "/ group_member_increase / notify:poke）。固有タイプ（onebot11_poke など）は短縮名・完全名どちらも可",
        "Типы уведомлений, будящих AI (пусто = только лента). Укажите detail_type, sub_type или detail:sub, напр. poke "
        "/ group_member_increase / notify:poke; собственные типы (onebot11_poke) — краткое или полное имя",
    )

    request_auto_handle = translations(
        "AI 自主处理好友请求/群邀请（危险）：收到请求跑决策回合，可用 handle_request 通过/拒绝，"
        "决定与理由汇报到管理员私聊；关闭时仅入收件箱并广播 qvq.request",
        "AI 自主處理好友請求/群邀請（危險）：收到請求跑決策回合，可用 handle_request 通過/拒絕，"
        "決定與理由匯報到管理員私聊；關閉時僅入收件匣並廣播 qvq.request",
        "Let the AI handle friend requests / group invites (dangerous): run a decision turn and use handle_request to "
        "accept/reject, with the decision and reason reported to admins privately; off = inbox and qvq.request "
        "broadcast only",
        "AI が友だち申請/グループ招待を自動処理（危険）：受信時に判断ターンを実行し handle_request で承認/拒否、"
        "結果と理由を管理者の私聊へ報告。オフ時は受信箱と qvq.request ブロードキャストのみ",
        "AI сам обрабатывает заявки в друзья / приглашения в группы (опасно): запускается решающий ход с "
        "handle_request, решение и причина отправляются админам в личку; выкл. — только лента и рассылка qvq.request",
    )
