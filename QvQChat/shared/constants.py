"""模块级行为参数。超时、上限与阈值集中定义于此；内核行为参数见 QvQChat.core.constants。"""

from __future__ import annotations

from typing import Final

# conversation/policy.py、prepare、模型分派与召回：预设定义省 token 行为，调整会改变自动降级范围。
BUDGET_PRESETS: Final[dict[str, tuple[str, ...]]] = {
    "balanced": ("cheap_models", "queue_conflicts", "keyword_memory"),
    "economy": ("cheap_models", "queue_conflicts", "keyword_memory", "trim_history", "skip_profile", "skip_kb", "skip_skill_list", "skip_linked_context", "limit_output"),
    "continuous": ("cheap_models", "queue_conflicts", "limit_output"),
    "custom": (),
}
BUDGET_BEHAVIORS: Final[tuple[str, ...]] = ("cheap_models", "queue_conflicts", "keyword_memory", "trim_history", "skip_profile", "skip_kb", "skip_skill_list", "skip_linked_context", "limit_output", "skip_proactive", "skip_planning")
BUDGET_HISTORY_TURNS: Final[int] = 8
BUDGET_HISTORY_TOKENS: Final[int] = 2000
BUDGET_OUTPUT_TOKENS: Final[int] = 800

# engine/catalog.py、dispatch.py：限制密钥数量与限流后的最短冷却，调整会改变配置容量和请求间隔。
PROVIDER_KEYS_MAX: Final[int] = 16
PROVIDER_KEY_COOLDOWN_SECS: Final[float] = 60.0

# engine/openai.py：重试输出扩展与续写次数上限，调整会改变长输出调用量；仍受显式输出预算约束。
MODEL_OUTPUT_DEFAULT_TOKENS: Final[int] = 2048
MODEL_OUTPUT_RETRY_FACTOR: Final[int] = 4
MODEL_OUTPUT_RETRY_MAX_TOKENS: Final[int] = 65536
MODEL_OUTPUT_CONTINUATIONS_MAX: Final[int] = 2

# chat/events.py 的群聊场景回应：限制单次生成输出，调整会改变欢迎消息长度与调用消耗。
GROUP_GREETING_MAX_TOKENS: Final[int] = 160
GROUP_GREETING_CONTEXT_MESSAGES: Final[int] = 6
GROUP_GREETING_CONTEXT_CHARS: Final[int] = 800
GROUP_GREETING_TIMEOUT_SECS: Final[float] = 20.0

# conversation/policy.py 与 service.py：限制跨会话来源、引用消息和文本预算；增大会增加读取与输入 token。
CONTEXT_SOURCES_MAX: Final[int] = 10
CONTEXT_MESSAGES_MAX: Final[int] = 6
CONTEXT_HISTORY_TOKENS: Final[int] = 2000
CONTEXT_REPLY_CHARS: Final[int] = 800

# 会话压缩

# 压缩摘要模型调用的超时（秒，运行时行为）。
# 使用位置: conversation/compactor.py -> Compactor._summarize_turns() / summarize_text()
# 修改影响: 超时按无摘要降级——移除的旧轮不生成摘要直接丢弃，保留的最近轮次照常写回；
#           调大会延长手动压缩请求的等待时间，前端请求超时为 25 秒（api/client.ts 的 API_TIMEOUT_MS）。
COMPACT_SUMMARY_TIMEOUT_SECS: Final[float] = 20.0

# 会话压缩策略的合法取值（运行时行为）。
# 使用位置: conversation/compactor.py -> Compactor.compact()；dashboard/api_sessions.py -> session_compact
# 修改影响: auto/summarize 生成摘要后移除旧轮；truncate 直接丢弃；off 跳过低 token 阈值压缩（只做工具输出瘦身）。
#           接口层拒绝列表外的取值；内核收到列表外取值时按 auto 处理。
COMPACT_STRATEGY_CHOICES: Final[tuple[str, ...]] = ("auto", "summarize", "truncate", "off")

# 文档正文提取

# 单个 OOXML 文档内部 XML 部件的解压大小上限（字节，运行时行为）。
# 使用位置: chat/documents.py -> DocumentText._zip()
# 修改影响: 超过上限的文档部件按损坏/异常文档拒绝，防止压缩炸弹占满内存。
DOC_MAX_XML_BYTES: Final[int] = 64 * 1024 * 1024

# PDF 正文提取的最大页数（运行时行为）。
# 使用位置: chat/documents.py -> DocumentText._pdf()
# 修改影响: 超出页数不再读取，输出尾页省略提示；调大会增加超大 PDF 的读取耗时。
DOC_MAX_PDF_PAGES: Final[int] = 300

# TODO 负责人字段的最大长度（运行时行为）。
# 使用位置: conversation/todo.py -> TodoItem.create() / TodoStore.update()
# 修改影响: 超长负责人名称截断存储；需与前端展示宽度一起评估。
TODO_ASSIGNEE_MAX: Final[int] = 64

# 新增模型时的并发探测档位（运行时行为）。
# 使用位置: dashboard/api_config.py -> models_probe
# 修改影响: 逐档并发发送 ping，全部成功才继续下一档；档位越多请求越多，
#           探测耗时与费用越高，但自动转移门槛更接近真实上限。
MODEL_PROBE_LEVELS: Final[tuple[int, ...]] = (1, 2, 4, 8)

# 并发探测单次 ping 的最大输出 token 数（运行时行为）。
# 使用位置: dashboard/api_config.py -> models_probe
# 修改影响: 过小可能被推理模型全部消耗在思考上导致空正文；只作为探测请求成本上限。
MODEL_PROBE_MAX_TOKENS: Final[int] = 32

# 并发探测单档超时（秒，运行时行为）。
# 使用位置: dashboard/api_config.py -> models_probe
# 修改影响: 超时按该档失败处理，自动转移门槛停在上一成功档位。
MODEL_PROBE_LEVEL_TIMEOUT_SECS: Final[float] = 45.0

# 界面文本翻译

# 翻译模型调用超时（秒，运行时行为）。
# 使用位置: dashboard/api_config.py -> ConfigApiMixin._translate_batch()
# 修改影响: 超时按原文回退，界面照常显示；调大延长工具页首次翻译等待。
TRANSLATE_TIMEOUT_SECS: Final[float] = 20.0

# 单次翻译请求的最大条目数与单条文本字符数（运行时行为）。
# 使用位置: dashboard/api_config.py -> translate_items() / _translate_batch()
TRANSLATE_ITEMS_MAX: Final[int] = 60
TRANSLATE_TEXT_MAX_CHARS: Final[int] = 600

# 每种语言的翻译缓存条目上限（运行时行为），超出后丢弃最早条目。
# 使用位置: dashboard/api_config.py -> translate_items()
TRANSLATE_CACHE_MAX: Final[int] = 800
TRANSLATE_MAX_OUTPUT_TOKENS: Final[int] = 3000

# 触发器编排

# 触发器数量上限与运行记录保留条数（运行时行为）。
# 使用位置: triggers.py -> TriggerManager.save() / _record_run()
TRIGGER_MAX_COUNT: Final[int] = 100
TRIGGER_RUNS_KEEP: Final[int] = 50

# 触发器文本字段与匹配词上限（运行时行为）。
# 使用位置: triggers.py -> TriggerManager._normalize()
TRIGGER_PROMPT_MAX_CHARS: Final[int] = 4000
TRIGGER_CONTEXT_MAX_CHARS: Final[int] = 8000
TRIGGER_KEYWORDS_MAX: Final[int] = 20
TRIGGER_ALIASES_MAX: Final[int] = 5
TRIGGER_COOLDOWN_MAX_SECS: Final[int] = 86400

# TODO 自动清理：已完成条目保留 7 天（小时，运行时行为）。
# 使用位置: conversation/todo.py -> TodoStore._load()
# 修改影响: 过期已完成条目在下一次读取时移除；pending/in_progress 不受影响。
TODO_COMPLETED_TTL_HOURS: Final[float] = 168.0

# 单会话工作区容量上限（字节，运行时行为）。
# 使用位置: tools_builtin/files.py -> _ensure_quota()；runtime/scheduler.py 维护任务
# 修改影响: 写入/下载/解压超过上限被拒绝；调大增加单会话磁盘占用。
WORK_SESSION_MAX_BYTES: Final[int] = 100 * 1024 * 1024

# 联网工具

# 单次网页/搜索响应读取上限（字节，运行时行为）。
# 使用位置: tools_builtin/web.py -> _blocking_get()
# 修改影响: 超限按读取失败处理，防止超大响应耗尽内存；调大可读取更大的页面。
WEB_FETCH_MAX_BYTES: Final[int] = 4 * 1024 * 1024

# 单会话 TODO 条目上限（运行时行为）。
# 使用位置: conversation/todo.py -> TodoStore._save()
# 修改影响: 超出时截断到前 TODO_MAX 条；调大增加存储与渲染长度。
TODO_MAX: Final[int] = 100

# 面板 UI 默认值的存储键（存储契约）。
UI_DEFAULTS_KEY: Final[str] = "QvQChat:ui_defaults"

# 模块装载

# 本模块在框架装载顺序中的优先级（运行时行为）。
# 使用位置: Main.py -> Main.get_load_strategy()
# 修改影响: 数值越小越早装载；本模块装载时探测已注册模块的服务，调大会晚于更多模块装载，
#           装载时即可见的生态服务随之变化。
MODULE_LOAD_PRIORITY: Final[int] = 50

# 控制台注册重试的等待间隔与最多尝试次数（秒、次，运行时行为）。
# 使用位置: Main.py -> Main._retry_dashboard_register()
# 修改影响: Dashboard 模块晚于本模块就绪时，最多等待 间隔 × 次数 秒；超出后需重载本模块才会注册控制台。
DASHBOARD_REGISTER_RETRY_INTERVAL_SECS: Final[float] = 10.0
DASHBOARD_REGISTER_RETRY_ATTEMPTS: Final[int] = 12

# 内置定时任务

# 决定画像固化与存储维护两个内置任务开关或周期的配置项（配置契约）。
# 使用位置: runtime/lifecycle.py -> LifecycleMixin.on_config_update()
# 修改影响: 新增影响这两个任务的配置项时须同步加入，否则该项热更新后任务要到下次重载才对齐。
BUILTIN_TASK_CONFIG_KEYS: Final[tuple[str, ...]] = (
    "profile_enabled",
    "profile_consolidate_hours",
    "storage_auto_maintain",
    "storage_maintain_hours",
)

# 定时任务

# schedule 无法计算的任务的告警冷却期（秒，运行时行为）。
# 使用位置: runtime/scheduler.py -> Scheduler._warn_invalid_schedule()
# 修改影响: 调大降低重复告警频率，调小更早再次提醒；任务在冷却期内保持保留、不触发。
TASK_INVALID_SCHEDULE_WARN_COOLDOWN_SECS: Final[float] = 600.0

# 数据导出任务

# 导出成品保留时长与保留的已结束任务数上限（秒、个，运行时行为）。
# 使用位置: dashboard/config_api/data.py -> DataApiMixin._exports()（构造 ExportJobs）
# 修改影响: 调大延长"就绪后可下载"的窗口并占用更多内存（成品常驻进程内存）；
#           超出上限或保留期的任务连同成品被丢弃。
EXPORT_JOB_TTL_SECS: Final[float] = 600.0
EXPORT_JOB_MAX_KEEP: Final[int] = 3
EXPORT_MEASURED_ETA_PROGRESS: Final[float] = 0.2

# 导出耗时预估参数：固定开销、存储键读取速率与文件打包速率（秒、键/秒、字节/秒，运行时行为）。
# 使用位置: dashboard/config_api/data.py -> DataApiMixin._export_job_work()
# 修改影响: 只影响任务面板显示的"预计可下载时间"；进度达到两成后改按实测进度推算。
EXPORT_ESTIMATE_BASE_SECS: Final[float] = 1.5
EXPORT_ESTIMATE_KEYS_PER_SEC: Final[float] = 1500.0
EXPORT_ESTIMATE_PACK_BYTES_PER_SEC: Final[float] = 30 * 1024 * 1024

# 导出时分批读取存储键的批大小（个，运行时行为）。
# 使用位置: dashboard/config_api/data.py -> DataApiMixin._collect_export()
# 修改影响: 调大减少读取次数、单批更久且进度更新更稀疏；调小反之。
EXPORT_READ_CHUNK: Final[int] = 200

# runtime/execution.py、agent/runner.py 与 Dashboard 运行观测：上限控制持久化历史及事件体积，增大会增加存储与读取量。
EXECUTION_HISTORY_MAX: Final[int] = 200
EXECUTION_API_PAGE_MAX: Final[int] = 200
EXECUTION_API_PAGE_DEFAULT: Final[int] = 50
EXECUTION_EVENTS_MAX: Final[int] = 512
EXECUTION_PREVIEW_CHARS: Final[int] = 160
EXECUTION_EVENT_HEARTBEAT_SECS: Final[float] = 15.0
EXECUTION_SHUTDOWN_SECS: Final[float] = 10.0
EXECUTION_INDEX_KEY: Final[str] = "QvQChat:runs:index"
EXECUTION_RECORD_PREFIX: Final[str] = "QvQChat:runs:"

# 控制台性能

# 会话元数据键前缀（存储契约）。每个会话一条轻量元数据 `QvQChat:conv_meta:<chat_key>`，
# 供会话计数与列表在零会话 blob 读取下取数；与会话 blob 在同一次保存路径中写。
# 使用位置: conversation/repository.py -> SessionRepository._persist_meta()/SessionIndex；
#           conversation/service.py -> list_sessions()/session_count()；dashboard/sessions_api/accounts.py
# 修改影响: 字段增减需同步迁移步骤 conv_meta 的回填逻辑；删除该前缀的键后列表回退逐会话读 blob。
CONV_META_PREFIX: Final[str] = "QvQChat:conv_meta:"

# 会话列表预览文本的最大宽度（字符，运行时行为）。
# 使用位置: conversation/repository.py -> SessionRepository.build_meta()（经 utils.truncate 截断）
# 修改影响: 取值 60 保持既有 list_sessions 行为；改变会改变会话列表 preview 字段的字节形态。
SESSION_META_PREVIEW_CHARS: Final[int] = 60

# 会话元数据批量读取的分片大小（条，运行时行为）。
# 使用位置: conversation/repository.py -> SessionIndex._ensure()（aget_multi 分片）
# 修改影响: 调大减少批量读取次数、增大单次查询体积；调小增加查询次数。
SESSION_META_MULTI_CHUNK: Final[int] = 128

# 事件收件箱账户索引键（存储契约）。形如 {"accounts": {账户: 未读数}}；
# 面板收件箱列表经它取账户集合，不再全表扫描。
# 使用位置: chat/events.py -> InboxIndex；dashboard/sessions_api/accounts.py -> _inbox_entries()/inbox_get()
# 修改影响: 键名变更需同步排除逻辑（该键自身不作为收件箱账户读取）。
EVENT_INBOX_INDEX_KEY: Final[str] = "QvQChat:event_inbox:index"

# 收件箱索引批量读取的分片大小（条，运行时行为）。
# 使用位置: chat/events.py -> InboxIndex._ensure()（aget_multi 分片）
# 修改影响: 调大减少批量读取次数、增大单次查询体积；调小增加查询次数。
INBOX_INDEX_MULTI_CHUNK: Final[int] = 64

# 执行记录页单次请求最多读取的会话 blob 数（条，运行时行为）。
# 使用位置: dashboard/ops_api/usage.py -> usage_records_get()
# 修改影响: 调大可能读更多会话 blob（每条含全部上下文），接口变慢；调小在条目稀疏时可能提前截断。
USAGE_RECORDS_MAX_BLOBS: Final[int] = 20

# 成本估算取最近用量历史的天数（运行时行为）。
# 使用位置: dashboard/ops_api/usage.py -> costs_get()（经 chat/usage.py -> _usage_history 批量读取）
# 修改影响: 调大覆盖更长周期、单次批量读取更多日期键；调小缩短统计窗口。
COSTS_HISTORY_DAYS: Final[int] = 14

# 存储维护会话瘦身的一次性完成标记（存储契约）。首维护轮清理"rounds+trace 双写"遗留后写入；
# 后续维护轮读到该标记即跳过会话扫描，不再批量读会话 blob。
# 使用位置: runtime/scheduler.py -> Scheduler._fire_storage_maintain()
# 修改影响: 删除标记后下一轮维护会再做一次全量会话扫描；手动瘦身（storage_slim）不受影响。
STORAGE_MAINTAIN_SLIM_DONE_KEY: Final[str] = "QvQChat:storage_maintain:slim_done"
