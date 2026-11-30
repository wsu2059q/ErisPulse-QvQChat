from __future__ import annotations

from dataclasses import dataclass, field, fields as dc_fields

from ErisPulse.Core.Bases import BaseConfig

from . import texts

# 设置分组注册表：组 id → 展示顺序（替代"组内首字段 order 当组序"的错误语义）。
# 前端组标签键约定：group_{id}（core.js i18n）。
GROUP_META: dict[str, dict] = {
    "model": {"order": 1},
    "trigger": {"order": 2},
    "chat": {"order": 3},
    "tools": {"order": 4},
    "mcp": {"order": 5},
    "eco": {"order": 6},
    "memory": {"order": 7},
    "kb": {"order": 8},
    "skills": {"order": 9},
    "task": {"order": 10},
    "usage": {"order": 11},
    "security": {"order": 12},
    "participation": {"order": 13},
    "access": {"order": 14},
    "humanize": {"order": 15},
}


def _desc(
    key: str,
    text: str,
    group: str,
    order: int,
    widget: str = "text",
    options: list | None = None,
    minimum: float | None = None,
    maximum: float | None = None,
    step: float | None = None,
    placeholder: str = "",
    secret: bool = False,
    dangerous: bool = False,
    items: str = "",
) -> dict:
    ui: dict = {"widget": widget, "group": group, "order": order}
    if options is not None:
        ui["options"] = options
    if minimum is not None:
        ui["min"] = minimum
    if maximum is not None:
        ui["max"] = maximum
    if step is not None:
        ui["step"] = step
    if placeholder:
        ui["placeholder"] = placeholder
    if secret:
        ui["secret"] = True
    if dangerous:
        ui["dangerous"] = True
    if items:
# list 字段的已知枚举来源（"tools" / "skills"）：前端渲染 checkbox 多选
        ui["items"] = items
    return {"description": {"i18n": f"QvQChat.{key}", "default": text}, "ui": ui}


def annotation_kind(annotation) -> str:
    """把 dataclass 字段注解归为 bool/int/float/str/list/other 六类。

    `from __future__ import annotations` 下 f.type 是字符串，直接按文本判断。
    """
    text = str(annotation).strip().lower()
    if text.startswith("list") or text.startswith("tuple"):
        return "list"
    if "bool" in text:
        return "bool"
    if "float" in text:
        return "float"
    if "int" in text:
        return "int"
    if "str" in text:
        return "str"
    if "dict" in text:
        return "dict"
    return "other"


@dataclass
class QvQConfig(BaseConfig):

    default_model: str = field(default="", metadata=_desc("default_model", "默认模型（模型池 id），留空使用池中第一个", "model", 1, placeholder="provider:model"))
    temperature: float = field(default=0.7, metadata=_desc("temperature", "默认采样温度", "model", 2, "slider", minimum=0, maximum=2, step=0.1))
    max_tokens: int = field(default=0, metadata=_desc("max_tokens", "单次回复的最大生成 token 数，0 = 不限制（跟随模型上限）。长任务建议保持 0，截断会导致规划文本泄漏。", "model", 3, "number"))
    model_failover: bool = field(default=True, metadata=_desc("model_failover", "模型调用失败时按池顺序切换备用模型", "model", 4, "switch"))
    token_estimator: str = field(default="", metadata=_desc("token_estimator", "token 估算器：留空用启发式（中文≈1字1token、其余≈4字符1token）；tiktoken 按精确编码计数（需自行安装 tiktoken 依赖，未安装自动回退启发式）", "model", 5, "select", ["", "tiktoken"]))
    task_models: dict = field(default_factory=dict, metadata=_desc("task_models", "任务分派：给指定类别的任务固定用某个模型。值为池内模型 id（provider:model）。可选类别：chat 主对话 / chat_group 群聊对话（优先于 chat）/ chat_private 私聊对话（优先于 chat）/ compact 上下文压缩 / title 会话标题 / vision 视觉描述 / toolselect 工具筛选 / announce 定时播报。示例：{\"vision\": \"provider:glm-4v\", \"compact\": \"provider:cheap-model\"}。留空 {} 则按能力过滤与成本自动选择", "model", 6, "json"))
    routing_enabled: bool = field(default=False, metadata=_desc("routing_enabled", "难度感知模型路由（实验性，默认关闭）：按本轮首条用户消息的难度自动选择便宜/均衡/高质量模型（寒暄短句走便宜、含代码或长分析走高质量）；仅对未显式指定模型/偏好/能力过滤的对话生效", "model", 7, "switch"))
    routing_ttl: int = field(default=300, metadata=_desc("routing_ttl", "难度分级结果的会话内缓存秒数：同会话短时间连续消息复用上次分级（0 表示不缓存，每条独立分级）", "model", 8, "number"))
    reasoning_effort: str = field(default="", metadata=_desc("reasoning_effort", "全局思考强度：留空不干预（跟随模型默认与 effort_smalltalk 自动降思考）/ off 尝试关闭思考（Qwen/GLM 系 extra_body，非思考模型自动忽略）/ low · medium · high 推理档位（OpenAI o 系等）；对所有模型请求统一生效", "model", 9, "select", ["", "off", "low", "medium", "high"]))
    aux_model: str = field(default="", metadata=_desc("aux_model", "辅助调用统一模型（池内 id：provider:model）：中止判定/排队播报/上下文压缩/标题/工具筛选等后台调用统一用它，留空按成本自动选最便宜。防止辅助调用被自动路由到不想用的便宜模型池（用量统计会区分记录）", "model", 10, "text", placeholder="provider:model"))
    handover_model: str = field(default="", metadata=_desc("handover_model", "会话让渡默认模型（池内 id：provider:model）：主智能体把对话窗口让渡给新智能体（扮演/临时人格等）后，由它使用该模型继续对话；留空跟随主会话/池默认。工具与 handover_start 服务可按次覆盖", "model", 11, "text", placeholder="provider:model"))

    trigger_mode: str = field(default="all", metadata=_desc("trigger_mode", "主动发言触发规则（全局默认，可被会话设置覆盖）：all 全部（@/唤醒词/私聊等默认规则）/ at_only 仅艾特（群里只响应 @ 与唤醒词，私聊照常）/ lurk 窥屏（只旁听记录，不回复不插话）/ off 关闭（不响应聊天，命令仍可用）", "trigger", 6, "select", ["all", "at_only", "lurk", "off"]))
    reply_private: bool = field(default=True, metadata=_desc("reply_private", "私聊消息触发智能体", "trigger", 1, "switch"))
    reply_at: bool = field(default=True, metadata=_desc("reply_at", "群聊被 @ 时触发智能体", "trigger", 2, "switch"))
    wake_prefixes: list[str] = field(default_factory=list, metadata=_desc("wake_prefixes", "群聊文本唤醒前缀", "trigger", 3, "list"))
    command_prefixes: list[str] = field(default_factory=lambda: ["#", "/"], metadata=_desc("command_prefixes", "命令消息前缀（命中即放行不处理）", "trigger", 4, "list"))
    account_isolation: bool = field(default=True, metadata=_desc("account_isolation", "单适配器多账户隔离：适配器在线机器人 ≥2 时按接收账户自动隔离会话/人格/记忆（键追加 @账户 后缀），单账户安装不受影响；关闭则同群多号共用一个大脑。全局设置始终为所有账户共享", "trigger", 5, "switch"))
    notice_listen: bool = field(default=False, metadata=_desc("notice_listen", "平台通知事件（戳一戳/撤回/群成员变动等，含平台私有拓展）：一律进事件收件箱并广播 qvq.notice；开启后命中白名单的通知还能唤醒 AI 回应", "trigger", 7, "switch"))
    notice_types: list[str] = field(default_factory=list, metadata=_desc("notice_types", "可唤醒 AI 的通知类型白名单（默认空=只入箱不唤醒）。填 detail_type、sub_type 或 detail:sub，如 poke / group_member_increase / notify:poke；平台私有类型（如 onebot11_poke）填短名或全名均可", "trigger", 8, "list"))
    request_auto_handle: bool = field(default=False, metadata=_desc("request_auto_handle", "AI 自主处理好友请求/群邀请（危险）：收到请求跑决策回合，可用 handle_request 通过/拒绝，决定与理由汇报到管理员私聊；关闭时仅入收件箱并广播 qvq.request", "trigger", 9, "switch", dangerous=True))

    admins: list[str] = field(default_factory=list, metadata=_desc("admins", "管理员用户 id 列表；为空时聊天侧无人拥有管理员权限（Dashboard/本地来源除外）", "security", 1, "list", dangerous=True))
    notify_admins: list[str] = field(default_factory=list, metadata=_desc("notify_admins", "决策管理员：请求上报/求助通知只发给这些人（按配置顺序，全部都会收到）；留空回落 admins 第一个。普通挂名管理员不收上报、也不会在权限提示里暴露", "security", 2, "list", dangerous=True))
    admin_tools: list[str] = field(default_factory=list, metadata=_desc("admin_tools", "强制仅管理员的工具覆盖名单（支持 eco_*/mcp_* 前缀通配）：写在这里的工具即便本身标记为 safe 也仅限管理员", "security", 2, "list", items="tools"))
    safe_tools: list[str] = field(default_factory=list, metadata=_desc("safe_tools", "在基础安全集之外追加给所有人的工具（支持前缀通配，如让所有人可用生图扩展）", "security", 3, "list", items="tools"))
    safe_commands: list[str] = field(default_factory=lambda: ["ping *"], metadata=_desc("safe_commands", "非管理员也允许执行的简单命令（通配匹配，如 ping *）", "security", 4, "list"))
    security_level: str = field(default="standard", metadata=_desc("security_level", "电脑操作安全级别：strict 只读+确认 / standard 白名单+危险确认 / permissive 放开但审计", "security", 5, "select", ["strict", "standard", "permissive"], dangerous=True))
    trust_agent: bool = field(default=False, metadata=_desc("trust_agent", "完全信任智能体：跳过所有危险操作确认（仍审计）", "security", 6, "switch", dangerous=True))
    work_dirs: list[str] = field(default_factory=list, metadata=_desc("work_dirs", "文件访问白名单目录，留空仅允许当前工作目录", "security", 7, "list", dangerous=True))
    command_timeout: int = field(default=60, metadata=_desc("command_timeout", "单条命令执行超时（秒）", "security", 8, "number"))
    blocked_patterns: list[str] = field(default_factory=list, metadata=_desc("blocked_patterns", "追加的命令黑名单正则", "security", 9, "list"))
    confirm_timeout: int = field(default=60, metadata=_desc("confirm_timeout", "危险操作聊天内确认超时（秒）", "security", 10, "number"))
    sensitive_paths: list[str] = field(default_factory=lambda: ["config", ".env", "*.key", "*.pem", "*.db", "*.sqlite*"], metadata=_desc("sensitive_paths", "敏感文件/目录匹配（非管理员不可读，支持通配）", "security", 11, "list", dangerous=True))
    self_config: bool = field(default=True, metadata=_desc("self_config", "允许智能体自我配置：注册 manage_models / manage_mcp / manage_config 工具（仅管理员可用），配套内置技能教它怎么用；关闭即全部下线", "security", 12, "switch", dangerous=True))

# chat 组 31 字段，order 1..31 无重复（语义分块见前端 settings 小节标题；24-31 为 A2 交接的上下文工程/事实键）
    context_limit: int = field(default=30, metadata=_desc("context_limit", "每会话携带对话上下文条数上限", "chat", 1, "number"))
    turn_input_token_limit: int = field(default=0, metadata=_desc("turn_input_token_limit", "单回合输入 token 上限（0 不限）：system+历史+本条消息合计估超后拒绝回答并提示；会话可单独覆盖（policy.turn_input_limit），管理员豁免", "chat", 101, "number"))
    max_output_tokens: int = field(default=0, metadata=_desc("max_output_tokens", "单次回复输出上限（0 跟随人格/模型配置）：对所有请求强制钳制，人格或模型配了更大的值也以这里为准", "chat", 102, "number"))
    history_seed: int = field(default=20, metadata=_desc("history_seed", "冷启动时从会话收件箱回填的历史条数", "chat", 2, "number"))
    context_strategy: str = field(default="auto", metadata=_desc("context_strategy", "上下文压缩策略：auto 超限旧轮摘要为要点 / truncate 直接丢弃旧轮 / off 只做工具输出瘦身不压缩历史", "chat", 3, "select", ["auto", "truncate", "off"]))
    keep_ratio: float = field(default=0.25, metadata=_desc("keep_ratio", "压缩时保留最近对话的比例（0.1-0.5），其余轮次被摘要或丢弃", "chat", 4, "slider", minimum=0.1, maximum=0.5, step=0.05))
    compact_every_turns: int = field(default=10, metadata=_desc("compact_every_turns", "预防性压缩：每 N 轮对话主动压缩一次（0 关闭，仅超阈值时才压缩）", "chat", 5, "number"))
    compact_model: str = field(default="", metadata=_desc("compact_model", "压缩摘要使用的模型（模型池 id），留空用当前默认模型", "chat", 6, "text", placeholder="provider:model"))
    max_context_turns: int = field(default=0, metadata=_desc("max_context_turns", "每请求最多携带最近 N 轮对话（发送级裁剪，不修改存储历史），0 不限", "chat", 7, "number"))
    tool_output_keep: int = field(default=300, metadata=_desc("tool_output_keep", "历史中旧工具输出的保留字符数，超出截断瘦身（0 关闭）", "chat", 8, "number"))
    context_compress_tokens: int = field(default=0, metadata=_desc("context_compress_tokens", "上下文压缩阈值（估算 token）。0 = 自动：按当前模型 context_length × context_reserve × 0.5 推导（未上报则按 32000）；填正数则用固定阈值；填 -1 关闭阈值压缩（仍保留轮次压缩）。想要更早压缩把它调小，并配合 compact_every_turns", "chat", 9, "number"))
    group_style_learn: bool = field(default=True, metadata=_desc("group_style_learn", "群语气学习：从最近群聊提取本群的说话风格（称呼/口头禅/玩梗习惯，1-2 句）注入系统提示，让 bot 在不同群里说不同的话", "chat", 56, "switch"))
    group_style_first_turns: int = field(default=30, metadata=_desc("group_style_first_turns", "群语气首学轮数：群聊累计 N 轮后第一次提取风格画像（尽快让 bot 入乡随俗；0 关闭学习）", "chat", 57, "number"))
    group_style_refresh_turns: int = field(default=120, metadata=_desc("group_style_refresh_turns", "群语气刷新间隔（轮）：首学之后每隔 N 轮后台刷新一次——群风格基本固定，不用频繁同步（0 = 只学一次不再刷新）", "chat", 58, "number"))
    forward_platforms: list[str] = field(default_factory=lambda: ["*"], metadata=_desc("forward_platforms", "允许合并转发的平台（支持通配 * 与前缀，如 onebot*）；* 表示全部", "chat", 19, "list"))
    no_forward_platforms: list[str] = field(default_factory=list, metadata=_desc("no_forward_platforms", "禁止合并转发的平台黑名单（命中即使支持也不合并，优先级高于白名单）", "chat", 20, "list"))
    forward_min_messages: int = field(default=3, metadata=_desc("forward_min_messages", "合并转发的最小 AI 发言段数：本次运行中 AI 的回复达到该段数才打包合并卡（0 关闭自动合并，仍可用 [[转发]] 强制）", "chat", 21, "number"))
    forward_threshold: int = field(default=600, metadata=_desc("forward_threshold", "send_message 工具发送的文本超过该字符数自动打包合并转发（0 关闭）；回复是否打包不看长度，看 AI 发言段数", "chat", 22, "number"))
    forward_reply_chars: int = field(default=0, metadata=_desc("forward_reply_chars", "主回复长度打包阈值（字符）：AI 最终回复达到该长度时整条打包为合并转发卡（0 关闭）。独立于 forward_threshold（仅约束 send_message 工具发送）；触发时无视 forward_min_messages 与 forward_structure_aware，结论保留在卡内、不按 forward_external_reply 直发卡外", "chat", 86, "number"))
    reply_split: str = field(default="paragraph", metadata=_desc("reply_split", "纯对话分段回复：paragraph 按空行/段落切段连发模拟真人节奏 / off 单条发送；工具任务始终合并转发不分段", "chat", 31, "select", ["paragraph", "off"]))
    split_min_length: int = field(default=120, metadata=_desc("split_min_length", "分段回复的最小触发长度（字符），低于此值单条发送", "chat", 32, "number"))
    split_delay: float = field(default=1.2, metadata=_desc("split_delay", "分段回复每段之间的间隔秒数", "chat", 33, "number"))
    tool_notice_mode: str = field(default="brief", metadata=_desc("tool_notice_mode", "平台侧长任务播报（对话风格）：off 静默 / first_last 首尾（只发开场一句与最终结论，中间阶段发言静默）/ brief 发送全部开场与阶段性发言（默认，不发工具明细）/ all 另加每轮工具明细", "chat", 43, "select", ["off", "first_last", "brief", "all"]))
    interrupt_mode: str = field(default="auto", metadata=_desc("interrupt_mode", "任务运行中来新消息的处理：auto 由 AI 三选——中止（新消息纠正/取消任务）· 并行（旧任务原地继续，新消息立即另起一条回复）· 排队（失败回退排队）/ queue 一律排队 / interrupt 一律中止", "chat", 44, "select", ["auto", "queue", "interrupt"]))
    interrupt_say_mode: str = field(default="persona", metadata=_desc("interrupt_say_mode", "任务让路时的用户回执：persona 用人格口吻说一句（判定模型顺手生成，如\"先回你这个，那个任务排着\"）/ plain 直白模板（不额外调用模型）/ off 静默处理不播报；排队消息只在第一条时回执一次", "chat", 45, "select", ["persona", "plain", "off"]))
    aggregate_window: float = field(default=5.0, metadata=_desc("aggregate_window", "消息聚合窗口（秒）：窗口内的多条消息合并为一次请求，0 关闭", "chat", 28, "number"))
    reply_merge_window: float = field(default=8.0, metadata=_desc("reply_merge_window", "回复合并窗口（秒）：刚回复过的会话先不开新回合，窗口内陆续到达的消息合并为一次后续回复，防短时多条逐条轰炸；0 关闭", "chat", 29, "number"))
    extra_prompts: list[str] = field(default_factory=list, metadata=_desc("extra_prompts", "自定义注入提示词（每行一条，追加到系统提示词末尾）", "chat", 69, "lines"))
    owner_only: bool = field(default=False, metadata=_desc("owner_only", "仅框架主人可用：开启后非管理员用户的消息不触发智能体（Dashboard 不受限制）", "chat", 59, "switch"))
    user_rate_limit: int = field(default=0, metadata=_desc("user_rate_limit", "群聊每用户每分钟触发上限（滑动窗口，0 不限，管理员豁免），超限静默丢弃并至多提示一次", "chat", 60, "number"))
    user_daily_budget: int = field(default=0, metadata=_desc("user_daily_budget", "用户级每日 token 配额（0 不限，管理员豁免）：按消息发送者累计，超限拒绝并至多提示一次", "chat", 61, "number"))
    group_isolation: bool = field(default=False, metadata=_desc("group_isolation", "群聊按成员隔离会话：每个成员独立上下文/人格/记忆，默认关闭", "chat", 66, "switch"))
    context_budget_mode: str = field(default="off", metadata=_desc("context_budget_mode", "上下文预算装填：auto 按选中模型的 context_length 装填 / tokens 按下方默认长度装填 / off 关闭（默认，功能灰度中）", "chat", 10, "select", ["auto", "tokens", "off"]))
    default_context_length: int = field(default=0, metadata=_desc("default_context_length", "预算模式=tokens 时的默认上下文长度（模型未上报 context_length 时兜底），0 不启用兜底", "chat", 11, "number"))
    context_reserve: float = field(default=0.85, metadata=_desc("context_reserve", "上下文预算保留比例：可用预算 = context_length × 该比例（预留给输出与安全边际）", "chat", 12, "number", minimum=0.5, maximum=0.95))
    summary_cap: int = field(default=1500, metadata=_desc("summary_cap", "每会话历史摘要的字符总量上限，超过时触发合并压缩", "chat", 13, "number"))
    compact_transcript_chars: int = field(default=400, metadata=_desc("compact_transcript_chars", "压缩时每条历史消息进入转写的最大字符数（0 不截断）", "chat", 14, "number"))
    compact_input_chars: int = field(default=12000, metadata=_desc("compact_input_chars", "压缩请求送入模型的转写最大字符数（0 不截断）", "chat", 15, "number"))
    facts_extract: bool = field(default=True, metadata=_desc("facts_extract", "对话中自动抽取长期事实要点（用户偏好/约定等），注入后续会话", "chat", 17, "switch"))
    facts_max: int = field(default=100, metadata=_desc("facts_max", "每会话保留的事实要点条数上限（超限保最新）", "chat", 18, "number"))

# 投递拟人化（rhythm.py / delivery.py）
    sentence_split: bool = field(default=False, metadata=_desc("sentence_split", "段内超长时按句切分（拟人节奏，关闭则仅按段落切分）", "chat", 34, "switch"))
    sentence_max: int = field(default=80, metadata=_desc("sentence_max", "句级切分时每段打包的字数上限", "chat", 35, "number"))
    typing_speed: int = field(default=25, metadata=_desc("typing_speed", "拟人打字速度（字/秒），决定段间延迟时长", "chat", 36, "number"))
    split_jitter: float = field(default=0.35, metadata=_desc("split_jitter", "段间延迟随机抖动幅度（0-1，模拟输入停顿）", "chat", 37, "number", minimum=0, maximum=1))
    min_delay: float = field(default=0.5, metadata=_desc("min_delay", "单段发送延迟下限（秒）", "chat", 38, "number"))
    max_delay: float = field(default=6.0, metadata=_desc("max_delay", "单段发送延迟上限（秒）", "chat", 39, "number"))
    total_delay_cap: int = field(default=20, metadata=_desc("total_delay_cap", "整条回复分段总延迟上限（秒），超出按比例压缩", "chat", 40, "number"))
    max_parts: int = field(default=6, metadata=_desc("max_parts", "分段发送条数上限（超出的段落合并）", "chat", 41, "number"))
    delivery_profiles: dict = field(default_factory=dict, metadata=_desc("delivery_profiles", "按平台覆盖投递参数（如 {\"onebot11\": {\"max_parts\": 3}}，支持前缀通配）", "chat", 80, "json"))
    forward_structure_aware: bool = field(default=False, metadata=_desc("forward_structure_aware", "结构感知合并转发：代码块/表格/列表占比达标的回复才打包转发，纯寒暄多段直发", "chat", 23, "switch"))
    send_retry: int = field(default=1, metadata=_desc("send_retry", "发送失败（超时/网络类错误）重试次数", "chat", 77, "number"))
    retry_delay: float = field(default=1.5, metadata=_desc("retry_delay", "重试退避基数（秒），指数递增", "chat", 78, "number"))
    pending_send_max: int = field(default=10, metadata=_desc("pending_send_max", "发送失败待重发队列每会话上限（FIFO 淘汰）", "chat", 79, "number"))
# 人化节奏：偶尔停顿在想 / 短句连发 / 轻量回复提速（关闭则严格按分段延迟公式）
    rhythm_humanize: bool = field(default=True, metadata=_desc("rhythm_humanize", "人化打字节奏：偶尔中途停顿（在想）、短句偶尔连发、轻量回复整体提速", "chat", 42, "switch"))
# 多人/高负载平台：并发上限与插话降载
    max_concurrent_requests: int = field(default=0, metadata=_desc("max_concurrent_requests", "全局同时在飞的模型请求数上限（0 不限流）。多人高负载平台建议 2~4：满载时直接提问优先排队，插话/后台任务让位", "chat", 47, "number"))
    interject_stale_seconds: int = field(default=90, metadata=_desc("interject_stale_seconds", "插话（参与决策触发）从入队到实际处理超过该秒数直接丢弃，不追过期话题（0 不丢弃；用户直接提问不受影响）", "chat", 48, "number"))

# 人格开场白
    opening_enabled: bool = field(default=True, metadata=_desc("opening_enabled", "新会话首次接触时自动发送人格开场白（随机一条；Dashboard 平台不触发）", "chat", 52, "switch"))
    opening_on_seed: bool = field(default=False, metadata=_desc("opening_on_seed", "冷启动历史回填发生时也发送开场白（默认关闭：回填说明已有过对话，不再打招呼）", "chat", 53, "switch"))
    opening_on_reset: bool = field(default=False, metadata=_desc("opening_on_reset", "/qvq reset 重置会话时同时清除开场白已发标记，下次对话重新发送开场白", "chat", 54, "switch"))
    opening_max_len: int = field(default=200, metadata=_desc("opening_max_len", "开场白单条最大字符数（超出截断）", "chat", 55, "number"))
    persona_roster_enabled: bool = field(default=True, metadata=_desc("persona_roster_enabled", "人格名册感知：把已定义人格（名字/别名）注入系统提示词，Bot 能认出被提到的其他人格并自然地以熟人口吻谈起（不冒充不扮演）", "chat", 75, "switch"))
    notify_on_passive_failure: bool = field(default=False, metadata=_desc("notify_on_passive_failure", "被动触发的任务（如插件插话）失败时也在群里回复错误详情；默认关闭只记日志，避免错误刷屏", "chat", 76, "switch"))
    forward_exclude_trace: bool = field(default=False, metadata=_desc("forward_exclude_trace", "合并转发卡不生成「执行过程」工具节点（纯结论卡片，过程仍可在网页端查看）", "chat", 27, "switch"))
    chat_output_rules: bool = field(default=True, metadata=_desc("chat_output_rules", "闲聊输出规则：禁复述对方上条、禁结尾硬造反问、没把握可只回「？」、群聊短段输出（任务/工具场景不受限）", "chat", 70, "switch"))
    identity_note_other_agents: bool = field(default=True, metadata=_desc("identity_note_other_agents", "系统提示注入「群内其他智能体不是你」认知条款，防止认领别人的发言", "chat", 68, "switch"))
    bot_cross_talk: bool = field(default=True, metadata=_desc("bot_cross_talk", "bot 互聊（拟人化）：同后端其它 bot 账户在群里发言/点名时允许参与对话；连续超过 3 轮自动收口等真人发言。关闭则兄弟 bot 的消息只旁听不响应", "chat", 67, "switch"))
    scene_platform_prefix: bool = field(default=True, metadata=_desc("scene_platform_prefix", "会话场景说明附带平台名（如 平台：onebot11）", "chat", 72, "switch"))
    forward_external_reply: bool = field(default=True, metadata=_desc("forward_external_reply", "转发卡外直发结论：合并转发只装执行过程与中间发言，最终结论性回复以普通消息直发到卡外（结论不进卡，避免重复）；关闭则回到旧行为（结论只在卡内）", "chat", 24, "switch"))
    forward_args_chars: int = field(default=140, metadata=_desc("forward_args_chars", "转发卡「执行过程」节点参数摘要的截断字符数（0 恢复默认 140；调大可减少显示不全）", "chat", 25, "number"))
    forward_output_chars: int = field(default=500, metadata=_desc("forward_output_chars", "转发卡「执行过程」节点输出摘要的截断字符数（默认 500，旧值 180 常显示不全；0 恢复默认）", "chat", 26, "number"))
    reply_quote: str = field(default="auto", metadata=_desc("reply_quote", "引用回复：auto=自适应（私聊不引用——对方就是在和你说；群聊 @/唤醒词引用——多人环境明确指向；插话不引用——没人问它）/ on 全部引用 / off 全部不引用。分段发送仅首段引用；平台不支持引用时自动跳过", "chat", 71, "select", ["auto", "on", "off"]))

# 实例重启恢复（chat/recovery.py）
    recovery_enabled: bool = field(default=True, metadata=_desc("recovery_enabled", "实例重启后自动恢复被中断的回复", "chat", 49, "switch"))
    recovery_min_age: int = field(default=90, metadata=_desc("recovery_min_age", "标记距今超过该秒数才恢复（防误判正常在跑）", "chat", 50, "number"))
    replay_on_boot: bool = field(default=True, metadata=_desc("replay_on_boot", "启动时重放发送失败队列", "chat", 51, "switch"))

# 拟人化（humanize 组：防抖分级/回声过滤，H2）
    debounce_mention_seconds: float = field(default=1.0, metadata=_desc("debounce_mention_seconds", "被 @/前缀命中触发时的防抖窗口（秒）：窗口内后续消息并入本次请求；0 使用群聊窗口", "humanize", 1, "number"))
    debounce_group_seconds: float = field(default=2.0, metadata=_desc("debounce_group_seconds", "普通群消息的聚合窗口（秒）；0 使用 aggregate_window", "humanize", 2, "number"))
    humanize_echo_filter: bool = field(default=True, metadata=_desc("humanize_echo_filter", "丢弃适配器回投的自身出站消息（防回声在防抖窗口内触发二次决策）", "humanize", 3, "switch"))
    humanize_filter_enabled: bool = field(default=False, metadata=_desc("humanize_filter_enabled", "输出过滤器：复述对方上条时重答一次；句数超限按句号截断；结尾硬造反问去掉（失败不阻塞发送）", "humanize", 4, "switch"))
    meta_strip: bool = field(default=True, metadata=_desc("meta_strip", "元文本剥离：回复首段是思考/策略/分析过程（如「回复策略：…」）而后面还有正文时自动剥掉首段再发送（默认开；失败不阻塞发送）", "humanize", 5, "switch"))
    humanize_filter_max_sentences: int = field(default=3, metadata=_desc("humanize_filter_max_sentences", "输出过滤器：单次回复句数上限，超出按句号边界截断（0 关闭句数与复述检测）", "humanize", 5, "number"))
    humanize_recall_interval_hours: int = field(default=72, metadata=_desc("humanize_recall_interval_hours", "「记得你」记忆回捞提示的最小间隔（小时/用户，0 关闭该提示；相关记忆本身仍正常注入）", "humanize", 6, "number"))
    scene_roster_enabled: bool = field(default=True, metadata=_desc("scene_roster_enabled", "群聊场景注入成员名册（最近发言者，供模型认出群友）", "chat", 98, "switch"))
    scene_roster_max: int = field(default=20, metadata=_desc("scene_roster_max", "成员名册最多注入人数（0 关闭）", "chat", 99, "number"))
    scene_reunion_hours: float = field(default=12.0, metadata=_desc("scene_reunion_hours", "重逢感知：距上次对话超过该小时数时在场景注记告知模型（0 关闭）", "chat", 100, "number"))
    humanize_recall_on_cold_only: bool = field(default=True, metadata=_desc("humanize_recall_on_cold_only", "回捞提示仅在对方先发起对话的回合出现，任务/定时触发的回合不提旧事", "humanize", 7, "switch"))
    humanize_budget_seconds: float = field(default=7.0, metadata=_desc("humanize_budget_seconds", "单次回复总响应预算（秒，防抖+生成+打字延迟）：超时按 延迟减半→归零→多条合并为一条 降级，话一定说完只是放弃节奏；0 关闭", "humanize", 8, "number", minimum=0, maximum=60))
    humanize_interrupt: bool = field(default=True, metadata=_desc("humanize_interrupt", "硬打断：上一轮回复还没发完时，收到强信号立即丢弃未发短句，新消息优先处理（已发出的句子不撤）", "humanize", 9, "switch"))
    humanize_interrupt_signals: list[str] = field(default_factory=lambda: ["mention", "reply", "burst", "urge"], metadata=_desc("humanize_interrupt_signals", "硬打断信号：mention=被@ reply=引用回复 burst=同一人10秒内连发 urge=催促词", "humanize", 10, "checks", options=["mention", "reply", "burst", "urge"], items="interrupt_signals"))
    humanize_recall_message: bool = field(default=True, metadata=_desc("humanize_recall_message", "打断信号含纠错词（撤回/说错/发错）时，主动撤回机器人上一条消息（平台需支持 delete_msg，失败静默）", "humanize", 11, "switch"))

    memory_max: int = field(default=200, metadata=_desc("memory_max", "每会话长期记忆条数上限", "memory", 1, "number"))
    memory_recall: int = field(default=6, metadata=_desc("memory_recall", "每次对话注入的相关记忆条数上限", "memory", 2, "number"))
    memory_forget: bool = field(default=True, metadata=_desc("memory_forget", "记忆遗忘曲线：自动记忆（上下文压缩抽出的）按重要度分级淡出（1-2 级 14 天 / 3 级 60 天 / 4 级 180 天 / 5 级与人工记忆永不过期），跨天懒清理", "memory", 3, "switch"))
    compact_to_memory: bool = field(default=True, metadata=_desc("compact_to_memory", "压缩沉淀：上下文压缩时抽出的关键事实同步写入长期记忆（source=auto，随遗忘曲线淡出），跨天仍可被回忆检索", "chat", 16, "switch"))

# 跨会话用户画像（conversation/profile.py：固化循环 + 注入）
    profile_enabled: bool = field(default=True, metadata=_desc("profile_enabled", "跨会话用户画像：定时聚合该用户各会话 facts/长期记忆，提炼为 traits/preferences 并注入系统提示", "memory", 4, "switch"))
    profile_consolidate_hours: int = field(default=6, metadata=_desc("profile_consolidate_hours", "画像固化定时任务间隔（小时），0 关闭定时固化", "memory", 5, "number"))
    profile_inject: int = field(default=8, metadata=_desc("profile_inject", "注入系统提示的画像条数上限", "memory", 6, "number"))
    profile_max: int = field(default=20, metadata=_desc("profile_max", "画像每类（特点/偏好/事实）条数上限，超限保最新", "memory", 7, "number"))
    profile_decay_days: int = field(default=30, metadata=_desc("profile_decay_days", "画像特点衰减天数：超过该天数未被任何会话新事实强化的条目淘汰（0 关闭衰减）", "memory", 8, "number"))

    tool_timeout: int = field(default=120, metadata=_desc("tool_timeout", "单次工具调用超时（秒）", "tools", 1, "number"))
    max_tool_rounds: int = field(default=50, metadata=_desc("max_tool_rounds", "工具循环最大轮数（硬上限；剩 3 轮时自动提醒模型收敛，不会中途强制收尾）", "tools", 2, "number"))
    max_tool_calls: int = field(default=150, metadata=_desc("max_tool_calls", "单次对话工具调用总次数上限", "tools", 3, "number"))
    disabled_tools: list[str] = field(default_factory=list, metadata=_desc("disabled_tools", "禁用的工具名列表（支持 eco_/mcp_/插件名. 前缀通配）", "tools", 4, "list", items="tools"))
    tools_fallback: str = field(default="strip", metadata=_desc("tools_fallback", "池中无支持工具调用的模型时的降级：strip 去掉工具并在提示词中说明（默认，保证必答）/ strict 直接报错 / off 照常携带工具", "tools", 5, "select", ["strip", "strict", "off"]))
    tool_self_heal: bool = field(default=True, metadata=_desc("tool_self_heal", "工具自愈：同一工具连续两次调用失败时向模型注入一条修正提示（含错误摘要），让它自行调整参数重试；调用成功即重置计数", "tools", 6, "switch"))
    skill_induct: bool = field(default=True, metadata=_desc("skill_induct", "技能自动习得：注册 save_skill 工具并在系统提示中说明——用户要求\"记住这个做法\"时把多步任务的做法保存为可复用技能", "tools", 7, "switch"))
    tool_select: str = field(default="auto", metadata=_desc("tool_select", "动态工具注入：auto 可见工具数超过阈值时先用廉价模型挑子集 / on 总是挑 / off 关闭（全量注入）。选择失败或超时自动回退全量", "tools", 8, "select", ["auto", "on", "off"]))
    tool_select_threshold: int = field(default=50, metadata=_desc("tool_select_threshold", "工具数超过该值才启用动态注入（auto 模式）；默认 50——更少的工具全量注入更稳（筛选有选漏与首回合延迟成本），50 个约 10k+ token 时筛选才开始划算", "tools", 9, "number"))
    tool_select_top_k: int = field(default=16, metadata=_desc("tool_select_top_k", "动态注入最多保留的工具数（send_message 等核心工具与联网/文档工具始终保留）", "tools", 10, "number"))
    tool_select_model: str = field(default="", metadata=_desc("tool_select_model", "工具选择用的模型（模型池 id），留空跟随 task_models.toolselect 或池内最便宜模型", "tools", 11, "text", placeholder="provider:model"))
    tool_select_ttl: int = field(default=180, metadata=_desc("tool_select_ttl", "工具选择结果的会话级缓存秒数（同一话题连续回合跳过小模型调用，0 不缓存）", "tools", 12, "number"))
    tool_select_timeout: float = field(default=3.0, metadata=_desc("tool_select_timeout", "工具选择调用超时（秒），超时回退全量注入", "tools", 13, "number"))

# 内置联网（搜索 + 网页阅读；站点专有解析交给生态模块，见 docs/ecosystem-web.md）
    web_tools_enabled: bool = field(default=True, metadata=_desc("web_tools_enabled", "内置联网工具：注册 web_search（聚合搜索）与 web_fetch（网页转文本）", "tools", 14, "switch"))
    web_timeout: int = field(default=20, metadata=_desc("web_timeout", "联网请求超时（秒）", "tools", 15, "number"))
    web_search_engine: str = field(default="bing", metadata=_desc("web_search_engine", "web_search 搜索源：bing（默认，国内直连）/ baidu / sogou / so360 / duckduckgo；首选失败或无结果时自动按 bing→baidu→sogou→duckduckgo 兜底", "tools", 16, "text"))
    web_search_results: int = field(default=5, metadata=_desc("web_search_results", "web_search 返回结果条数", "tools", 17, "number"))
    web_fetch_chars: int = field(default=6000, metadata=_desc("web_fetch_chars", "web_fetch 返回正文最大字符数", "tools", 18, "number"))

    eco_exclude: list[str] = field(default_factory=lambda: ["QvQChat"], metadata=_desc("eco_exclude", "不桥接服务目录的模块名单", "eco", 1, "list"))
    eco_include: list[str] = field(default_factory=list, metadata=_desc("eco_include", "仅桥接这些模块的服务，留空表示全部", "eco", 2, "list"))
    eco_prompt_exclude: list[str] = field(default_factory=list, metadata=_desc("eco_prompt_exclude", "使用建议不注入系统提示的模块名单（首启引导面板写这里；工具照常桥接，AI 仍可经工具列表发现能力）", "eco", 3, "list"))
    eco_safe: list[str] = field(
        default_factory=list,
        metadata=_desc("eco_safe", "运营方覆盖：强制对所有人开放的服务（「模块:服务」，支持通配）。默认留空——正常由模块经 qvq_access 约定服务自声明；此配置用于抬高未声明服务的权限", "eco", 4, "list", items="tools", dangerous=True),
    )
    eco_admin: list[str] = field(
        default_factory=list,
        metadata=_desc("eco_admin", "运营方覆盖：强制仅管理员可用的服务（「模块:服务」，支持通配）。优先级最高——用于否决模块的 safe 自声明", "eco", 5, "list", items="tools", dangerous=True),
    )
    eco_default_access: str = field(
        default="safe",
        metadata=_desc("eco_default_access", "未自声明服务的默认访问档：safe 全员可用（默认——TTS/表情包等表达型工具不再对普通成员隐藏）/ admin 仅管理员。改 admin 会把未声明的生态工具整体藏起来，普通用户会话将无法发语音/表情", "eco", 6, "select", ["safe", "admin"]),
    )
    eco_call_timeout: int = field(default=90, metadata=_desc("eco_call_timeout", "生态服务调用超时（秒，0 不限）：超时向模型如实报错，不挂起回合", "eco", 7, "number"))

    mcp_timeout: int = field(default=30, metadata=_desc("mcp_timeout", "MCP 请求超时（秒）", "mcp", 1, "number"))
    mcp_access: str = field(default="admin", metadata=_desc("mcp_access", "MCP 工具默认可见级别：admin 仅管理员 / safe 所有人（含普通群友）", "mcp", 2, "select", ["admin", "safe"]))

# 内置 ErisPulse 文档（不经 MCP：按已安装框架版本自动同步框架仓库 docs/ 并本地检索）
    docs_builtin: bool = field(default=True, metadata=_desc("docs_builtin", "内置 ErisPulse 文档检索：注册 search_erispulse_docs 等工具，AI 写模块/查 API 时先查证文档", "mcp", 2, "switch"))
    docs_auto_sync: bool = field(default=True, metadata=_desc("docs_auto_sync", "文档自动同步：启动时与每日检查，本地文档缺失或版本变化时自动下载文档包（优先 docs-generated 分支包，网络失败保留旧版，不阻塞）", "mcp", 3, "switch"))
    docs_lang: str = field(default="zh-CN", metadata=_desc("docs_lang", "文档语言目录（框架仓库 docs/ 下的语言目录，如 zh-CN / en / ja）", "mcp", 4, "select", ["zh-CN", "zh-TW", "en", "ja", "ru"]))
    docs_dir: str = field(default="data/QvQChat/docs", metadata=_desc("docs_dir", "文档缓存目录（按 版本/语言 存放）", "mcp", 5))
    docs_source: str = field(default="", metadata=_desc("docs_source", "文档来源覆盖：本地 docs 目录（开发环境可指向框架仓库 docs/，零网络）或自定义 zip URL；留空优先 docs-generated 分支包，tag 包兜底", "mcp", 6))
    docs_timeout: int = field(default=300, metadata=_desc("docs_timeout", "文档下载超时（秒）：默认走 docs-generated 分支包（几百 KB，弱网数十秒内）；tag 兜底包大，弱网建议 ≥300", "mcp", 7, "number"))

    task_check_interval: int = field(default=20, metadata=_desc("task_check_interval", "任务轮询间隔（秒）", "task", 1, "number"))
    task_use_cron_module: bool = field(default=True, metadata=_desc("task_use_cron_module", "装有 ErisPulse-Cron 时把 cron 任务交给它托管", "task", 2, "switch"))

    view_token: str = field(default="", metadata=_desc("view_token", "独立访问令牌，留空首次启动自动生成", "access", 1, secret=True))

    daily_token_limit: int = field(default=0, metadata=_desc("daily_token_limit", "单日模型 token 总量限额（0 不限），超出后非管理员对话被暂停，次日重置", "usage", 1, "number"))
    session_budget_default: int = field(default=0, metadata=_desc("session_budget_default", "全局默认会话日限额（0 不限）：每个会话默认遵守；会话单独设置过 session_budget 则用其自己的（显式 0 = 该会话不限）", "usage", 2, "number"))
    usage_retention_days: int = field(default=14, metadata=_desc("usage_retention_days", "用量统计数据保留天数", "usage", 2, "number"))
    audit_limit: int = field(default=5000, metadata=_desc("audit_limit", "工具审计记录保留条数（面板按需分页加载，0 不限制）", "usage", 3, "number"))
    usage_flow_limit: int = field(default=500, metadata=_desc("usage_flow_limit", "单日逐条调用流水保留条数（超出丢最早；0 关闭流水），用量页明细数据源", "usage", 4, "number"))

    kb_auto_inject: bool = field(default=True, metadata=_desc("kb_auto_inject", "对话时自动检索知识库相关片段注入系统提示", "kb", 1, "switch"))
    kb_top_k: int = field(default=2, metadata=_desc("kb_top_k", "自动注入的知识库片段数上限", "kb", 2, "number"))
    kb_chunk_size: int = field(default=400, metadata=_desc("kb_chunk_size", "知识库条目检索分块的目标字符数", "kb", 3, "number"))
    kb_chunk_overlap: int = field(default=50, metadata=_desc("kb_chunk_overlap", "知识库相邻分块的重叠字符数", "kb", 4, "number"))
# Lorebook 世界书（触发式注入）+ 语义检索（KB 侧向量层）
    kb_triggers_enabled: bool = field(default=True, metadata=_desc("kb_triggers_enabled", "世界书触发注入：条目配置 triggers 关键词后，最近对话命中即注入该条目（SillyTavern World Info 模式，与检索注入并存）", "kb", 5, "switch"))
    kb_trigger_window: int = field(default=5, metadata=_desc("kb_trigger_window", "世界书触发扫描的最近消息条数（含本次消息）", "kb", 6, "number"))
    kb_cooldown_min: int = field(default=30, metadata=_desc("kb_cooldown_min", "世界书条目新添加时的默认触发冷却分钟数（冷却期内不再注入，条目级 cooldown_min 可覆盖；0 不冷却）", "kb", 7, "number"))
    embedding_enabled: bool = field(default=False, metadata=_desc("embedding_enabled", "知识库语义检索：向量层可用时按余弦相似度检索（任何环节不可用自动回退词面打分，零配置行为不变）", "kb", 8, "switch"))
    embedding_model: str = field(default="", metadata=_desc("embedding_model", "向量模型名字符串（配合 embedding_provider，如 text-embedding-3-small；留空用 provider 内 model）", "kb", 9, "text"))
    embedding_provider: dict = field(default_factory=dict, metadata=_desc("embedding_provider", "embedding 服务提供者（JSON：{\"base_url\": \"https://…/v1\", \"api_key\": \"sk-…\", \"model\": \"text-embedding-3-small\"}，OpenAI 兼容 /v1/embeddings；api_key 为敏感信息）", "kb", 10, "json", secret=True))
    skills_dir: str = field(default="data/QvQChat/skills", metadata=_desc("skills_dir", "技能目录（每个 .md 文件一个技能，frontmatter 含 name/description）", "skills", 1))
    skills_disabled: list[str] = field(default_factory=list, metadata=_desc("skills_disabled", "禁用的技能名列表", "skills", 2, "list", items="skills"))
    skill_dev: bool = field(default=True, metadata=_desc("skill_dev", "模块开发能力：启用内置 erispulse-dev 技能（开发流程/约定）与 reload_module 热加载工具（仅管理员）", "skills", 3, "switch"))
    multi_agent: bool = field(default=True, metadata=_desc("multi_agent", "多智能体：注册 spawn_agent 工具并在提示词中教模型把耗时的抓取/检索/长内容任务派给子智能体，自己先回复用户进度", "tools", 18, "switch"))
    subjob_timeout: int = field(default=900, metadata=_desc("subjob_timeout", "后台子智能体单任务超时秒数（超时按失败回报发起会话；0 不限时）", "tools", 19, "number"))
    subagent_report_forward: bool = field(default=False, metadata=_desc("subagent_report_forward", "后台任务回报打包转发卡：关闭时完成/失败通知以普通消息直发（带〔后台任务〕来源行，推荐）；开启时消化轮恢复合并转发卡（卡内首节点含来源行）", "tools", 19, "switch"))
    subagent_progress_on: bool = field(default=False, metadata=_desc("subagent_progress_on", "后台任务里程碑播报：运行中每个工具轮次向发起会话发一句轻量进度（同任务 5 分钟至多一条，默认关——过程可在编排页/子会话页拉取）", "tools", 19, "switch"))
    subagent_label_on: bool = field(default=True, metadata=_desc("subagent_label_on", "子智能体直发身份头：子智能体直接向用户发消息时首行加「以下为子智能体的进度更新」，让用户知道来源", "tools", 19, "switch"))
# 文件工作区沙箱：读/写/列/删/下载/打包对所有人开放但框死在沙箱内；沙箱外一律拒绝
    file_tools_enabled: bool = field(default=True, metadata=_desc("file_tools_enabled", "文件工作区沙箱工具（list/read/write/delete/download/zip + send_message file_path）：所有文件活动框死在本会话工作区内，敏感名（*.env/*.db/config*）拒绝读取，全部走审计", "tools", 19, "switch"))
    file_workdir: str = field(default="data/QvQChat/work", metadata=_desc("file_workdir", "文件工作区根目录（每会话一个子目录）", "tools", 20, "text"))
    file_max_read_chars: int = field(default=20000, metadata=_desc("file_max_read_chars", "read_file 单次返回最大字符数", "tools", 21, "number"))
    file_max_write_chars: int = field(default=200000, metadata=_desc("file_max_write_chars", "write_file 单次写入最大字符数", "tools", 22, "number"))
    file_max_download_mb: int = field(default=20, metadata=_desc("file_max_download_mb", "download_file 单文件大小上限（MB）", "tools", 23, "number"))
    file_extra_dirs: list[str] = field(default_factory=lambda: ["data"], metadata=_desc("file_extra_dirs", "可发送的额外目录白名单（沙箱外的只读发送来源；默认放行整个 data 树——TTS/表情包等生态模块的产物文件可直接经 send_message 发出）。写入/删除仍严格限会话沙箱", "tools", 24, "list"))
# 多提供商负载分流
    provider_load_steering: bool = field(default=True, metadata=_desc("provider_load_steering", "负载分流：首选提供商在飞请求数达到阈值时，新请求直接导向池内更闲的提供商（并发时转移，不用等报错）", "model", 20, "switch"))
    provider_steer_active: int = field(default=2, metadata=_desc("provider_steer_active", "触发分流的单提供商在飞请求数阈值", "model", 21, "number"))
    provider_steer_keep: list = field(default_factory=list, metadata=_desc("provider_steer_keep", "质量绑定名单（约束分流转出与熔断回退）：名单内提供商满载也继续用、不把请求转移到别家；其模型熔断时也只允许同提供商的其它模型顶上——宁可报错触发告警，也不静默换弱模型回答。填 provider id，支持通配", "model", 22, "list"))
    log_debug: bool = field(default=False, metadata=_desc("log_debug", "调试日志：并发闸门等待/负载分流/后台任务跳过/引用决策等关键路径输出 debug 日志", "chat", 85, "switch"))
    persist_thinking: bool = field(default=True, metadata=_desc("persist_thinking", "历史消息保留思考块（前端显示为可展开的「已思考」，流式期间为「思考中…」）；关闭可省存储", "chat", 73, "switch"))
    effort_smalltalk: str = field(default="", metadata=_desc("effort_smalltalk", "简单场景自动降思考：难度路由（routing_enabled）判为 cheap 的消息注入此思考档位——off 尝试关闭思考（Qwen/GLM 系 extra_body），low/medium/high 为 reasoning_effort 档位（OpenAI o 系等），留空不干预。需同时开启难度路由", "chat", 74, "select", ["", "off", "low", "medium", "high"]))
    usage_warn_at: int = field(default=80, metadata=_desc("usage_warn_at", "今日用量达到 daily_token_limit 的该百分比时提示一次（100% 再提示一次）；0 关闭。仅设了 daily_token_limit 时生效", "chat", 84, "number"))
    storage_auto_maintain: bool = field(default=True, metadata=_desc("storage_auto_maintain", "每日自动存储维护：rounds/trace 双写去重、回收站与文件工作区过期清理", "chat", 81, "switch"))
    storage_maintain_hours: int = field(default=24, metadata=_desc("storage_maintain_hours", "存储自动维护间隔（小时），0 关闭定时维护", "chat", 96, "number"))
    think_prefill_text: str = field(default="", metadata=_desc("think_prefill_text", "思考前置词：内联思考模型（Qwen3/GLM 系）回复前注入 <think> 并接续此文本，思考流开头即人设口吻（如\"我的宝宝在\"）；原生 reasoning 模型（DeepSeek 系）经系统提示尽力引导；留空关闭", "chat", 97, "text"))
    trash_retention_days: int = field(default=14, metadata=_desc("trash_retention_days", "回收站保留天数（过期自动清理；撤销按钮在此期限内有效）", "chat", 82, "number"))
    work_retention_days: int = field(default=30, metadata=_desc("work_retention_days", "文件工作区会话目录保留天数（按最后修改时间；0 不清理）", "chat", 83, "number"))
    turn_timeout: float = field(default=900.0, metadata=_desc("turn_timeout", "单回合执行超时（秒）：回合超过该时长（任务卡死/模型无响应）自动收束并放行后续消息，部分输出照常入库；0 关闭", "chat", 46, "number"))
    chat_listen_mode: str = field(default="all", metadata=_desc("chat_listen_mode", "会话监听模式：all 全部响应 / whitelist 仅响应 chat_whitelist 名单内的会话；配合会话面板的屏蔽开关可静音指定会话", "chat", 64, "select", ["all", "whitelist"]))
    chat_whitelist: list[str] = field(default_factory=list, metadata=_desc("chat_whitelist", "白名单会话列表（chat_listen_mode=whitelist 时生效），填 chat_key（如 onebot11:group:123456），支持前缀匹配平台段", "chat", 65, "lines"))
    user_mute_ai: bool = field(default=True, metadata=_desc("user_mute_ai", "AI 可自主屏蔽用户：开启后 user_mute 工具对普通触发的回合可用，AI 骚扰防护自己决策（被持续辱骂等场景直接屏蔽，而不是继续对话）", "chat", 87, "switch"))
    user_mute_max_hours: int = field(default=72, metadata=_desc("user_mute_max_hours", "AI 屏蔽时长上限（小时）：AI 添加的屏蔽到期自动解封，超上限自动收敛到上限；0 = 关闭 AI 屏蔽（仅管理员触发时可用，可永久）", "chat", 88, "number"))
    media_markers: bool = field(default=True, metadata=_desc("media_markers", "内联媒体标记：AI 可直接在回复正文里写 [表情:关键词]/[语音:文本]，投递层换成真实表情包/语音（需要已装表情包、TTS 等供方模块；供方缺失时自动降级，不把标记发给用户）", "chat", 89, "switch"))
    media_marker_max: int = field(default=3, metadata=_desc("media_marker_max", "单条回复最多转换的内联媒体标记数：超出部分连同内容丢弃（防刷屏），建议 1-3", "chat", 90, "number", minimum=1, maximum=10, step=1))
    budget_mode: bool = field(default=False, metadata=_desc("budget_mode", "低token模式（全局）：chat 回合按实际成本升序优先便宜模型，任务冲突判定跳过 AI 直接入队，记忆语义检索降级为词面匹配，系统提示词轻量瘦身（kb/技能清单跳过，人格保留）——不改变发言风格，省单价也省调用量", "chat", 62, "switch"))
    budget_auto_on_limit: bool = field(default=False, metadata=_desc("budget_auto_on_limit", "超限自动低token：全局日上限（daily_token_limit）或会话日限额触发后，该会话自动进入低token模式直到次日（只影响之后的回合，不改写会话策略存储；默认关闭）", "chat", 63, "switch"))
    join_agg_window: float = field(default=0.0, metadata=_desc("join_agg_window", "入群欢迎合并窗口（秒）：窗口内多人先后进群合并为一次欢迎回合，0 按消息聚合窗口（aggregate_window）取值；负数或显式 0.5-60 之间可覆盖", "chat", 30, "number"))
    handover_enabled: bool = field(default=True, metadata=_desc("handover_enabled", "会话让渡：允许主智能体把对话窗口让渡给一个全新上下文的智能体（扮演病人/临时人格/剧本主持等场景），让渡期间用户消息由它直接回复，主会话上下文完全不动；关闭即下线 handover_session 工具与 /qvq handover 命令", "chat", 91, "switch"))
    handover_max_turns: int = field(default=30, metadata=_desc("handover_max_turns", "会话让渡单场最大轮数（每次用户消息计一轮）：到顶自动收场并在主会话留一行注记；工具/命令可按场覆盖（工具钳制 2-100）", "chat", 92, "number", minimum=2, maximum=200))
    handover_idle_minutes: float = field(default=15.0, metadata=_desc("handover_idle_minutes", "会话让渡空闲超时（分钟）：超过该时长没有新消息自动收场并在主会话留一行注记；0 关闭（仅靠轮数上限与手动结束收场）", "chat", 93, "number"))
    handover_turn_timeout: float = field(default=180.0, metadata=_desc("handover_turn_timeout", "让渡回合专属超时（秒）：卡死/流口水的让渡回合到点中止，远短于主回合的 turn_timeout（900s）——让渡占锁曾让整群假死一刻钟；0 跟随全局 turn_timeout", "chat", 94, "number"))
    handover_think_cap: int = field(default=24000, metadata=_desc("handover_think_cap", "让渡单轮思考流字符上限：推理模型对着收场守则反复纠结（思考无限复读）时，单轮思考超过该量直接中止并收场，防止整群假死；0 关闭", "chat", 95, "number"))

# 群聊参与决策（插件化扩展点；默认关闭：装插件≠放行）
    participation_enabled: bool = field(default=False, metadata=_desc("participation_enabled", "群聊参与决策：未被 @/前缀命中时问询生态插件的 qvq_decision 服务判断是否插话（默认关闭，需自行开启）", "participation", 1, "switch", dangerous=True))
    participation_groups: list[str] = field(default_factory=list, metadata=_desc("participation_groups", "参与决策生效的群白名单（群号或 platform:group:gid，支持通配），留空表示全部群", "participation", 2, "list"))
    participation_groups_exclude: list[str] = field(default_factory=list, metadata=_desc("participation_groups_exclude", "参与决策排除的群黑名单，优先级高于白名单", "participation", 3, "list"))
    participation_hourly_limit: int = field(default=8, metadata=_desc("participation_hourly_limit", "每群每小时机器人主动发言上限（插话+主动开口，0 不限），超出后本小时静默", "participation", 4, "number"))
    participation_cooldown_seconds: int = field(default=300, metadata=_desc("participation_cooldown_seconds", "同群两次发言的最小间隔秒数（0 不限），冷却期内不再插话", "participation", 5, "number"))
    participation_proactive_daily_limit: int = field(default=3, metadata=_desc("participation_proactive_daily_limit", "全局每日主动发言（speak 服务）上限（0 不限），插话不计入", "participation", 6, "number"))
    participation_quiet_hours: str = field(default="", metadata=_desc("participation_quiet_hours", "夜间静默窗（如 23:00-07:00，跨零点可用）：窗口内参与决策与主动发言直接静默（用户 @ 或命令不受影响）。留空关闭", "participation", 7, "text", placeholder="23:00-07:00"))

# ===== 类型校验 seam：三个写入方（dashboard config_set / AI 工具 manage_config / 导入回灌）共用 =====

    @classmethod
    def field_map(cls) -> dict:
        cached = cls.__dict__.get("_FIELD_MAP")
        if cached is None:
            cached = {f.name: f for f in dc_fields(cls)}
            cls._FIELD_MAP = cached
        return cached

    @classmethod
    def type_of(cls, key: str) -> str:
        f = cls.field_map().get(key)
        return annotation_kind(f.type) if f is not None else "other"

    @classmethod
    def groups(cls) -> list[dict]:
        """设置分组表（含兜底：字段声明了 GROUP_META 外的组时按 order=99 追加）。"""
        known = {g: meta.get("order", 99) for g, meta in GROUP_META.items()}
        for f in dc_fields(cls):
            g = str(((f.metadata or {}).get("ui") or {}).get("group") or "other")
            known.setdefault(g, 99)
        return [{"id": g, "order": o} for g, o in sorted(known.items(), key=lambda kv: (kv[1], kv[0]))]

    @classmethod
    def coerce(cls, key: str, value):
        """按字段注解抝合并校验一个配置值。

        返回 ``(ok, coerced, err)``：ok=False 时 err 为可直接回显的原因，值不会被写入。
        规则：bool 仅收 bool；数字收数字与数字字符串（空串报错）；int 拒绝非整数值；
        list 收列表/元组（逐项转 str 去空）或多行字符串（按行拆分）；select 校验成员；
        声明了 min/max 的数字字段做区间校验。
        """
        f = cls.field_map().get(key)
        if f is None:
            return False, None, texts.t("config_err_unknown_key", name=key)
        ui = (f.metadata or {}).get("ui") or {}
        kind = annotation_kind(f.type)

        if kind == "bool":
            if isinstance(value, bool):
                return True, value, None
            return False, None, texts.t("config_err_bool", name=key)

        if kind in ("int", "float"):
            if isinstance(value, bool) or value is None:
                return False, None, texts.t("config_err_number", name=key)
            if isinstance(value, str):
                text = value.strip()
                if not text:
# 数字字段清空时回退默认值（运行时 int("") 会崩溃）
                    return False, None, texts.t("config_err_number", name=key)
                try:
                    value = float(text)
                except ValueError:
                    return False, None, texts.t("config_err_number", name=key)
            if not isinstance(value, (int, float)):
                return False, None, texts.t("config_err_number", name=key)
            if kind == "int":
                if isinstance(value, float) and not value.is_integer():
                    return False, None, texts.t("config_err_int", name=key)
                coerced = int(value)
            else:
                coerced = float(value)
            lo, hi = ui.get("min"), ui.get("max")
            if (lo is not None and coerced < lo) or (hi is not None and coerced > hi):
                return False, None, texts.t("config_err_range", name=key, min=lo, max=hi)
            return True, coerced, None

        if kind == "list":
            if value is None:
                return True, [], None
            if isinstance(value, str):
                raw_items = value.split("\n")
            elif isinstance(value, (list, tuple)):
                raw_items = list(value)
            else:
                return False, None, texts.t("config_err_list", name=key)
            coerced = []
            for item in raw_items:
                text = str(item).strip()
                if text:
                    coerced.append(text)
            return True, coerced, None

        if kind == "dict":
            if isinstance(value, dict):
                return True, value, None
            if value is None or (isinstance(value, str) and not value.strip()):
                return True, {}, None
            if isinstance(value, str):
                import json as _json

                try:
                    parsed = _json.loads(value)
                except ValueError:
                    return False, None, texts.t("config_err_dict", name=key)
                if isinstance(parsed, dict):
                    return True, parsed, None
            return False, None, texts.t("config_err_dict", name=key)

# str（含 select：校验成员）
        if value is None:
            value = ""
        if not isinstance(value, str):
            value = str(value)
        value = value.strip()
        options = ui.get("options")
        if options and value not in options:
            return False, None, texts.t("config_err_option", name=key, options=", ".join(str(o) for o in options))
        return True, value, None
