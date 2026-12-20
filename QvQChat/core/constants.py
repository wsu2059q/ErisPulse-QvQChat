"""Harness 内核行为参数。内核各模块使用的超时、上限与固定标识集中定义于此。"""

from __future__ import annotations

import re
from typing import Final

# 扩展 API 版本与标识

# 内核实现的扩展 API 主版本（运行时行为）。
# 使用位置: core/manifest.py -> ExtensionManifest.check_api_support()
# 修改影响: 任一钩子点的载荷字段被删除或改义、任一返回结构被删除或改义时递增；
#           递增后声明其它主版本的扩展被拒绝激活。新增可选字段不递增。
HARNESS_API_MAJOR: Final[int] = 2

# 运行树深度上限（运行时行为）：顶层运行深度为 0，后代运行最深到该值。
# 使用位置: core/run.py -> RunManager.create()（按父运行深度拒绝再创建子运行）
# 修改影响: 调大允许更深的子智能体嵌套，运行树与事件流随之变大。
SUBAGENT_MAX_DEPTH: Final[int] = 2

# 同一父运行下同时处于非终态的子运行数量上限（运行时行为）。
# 使用位置: core/run.py -> RunManager.children() / active_children() 的调用方做并发配额
# 修改影响: 调大允许父运行同时驱动更多子运行，模型与工具的并发压力随之上升。
SUBAGENT_CONCURRENCY: Final[int] = 3

# 扩展来源类别（运行时行为）。
# 使用位置: core/extension.py -> ExtensionSource 的 kind 字段与默认值；
#           core/registry.py -> ExtensionRegistry 的来源分类与激活排序
# 修改影响: 取值是扩展条目 kind 字段的对外词汇，变更需同步控制台与兼容出口。
KIND_BUILTIN: Final[str] = "builtin"
KIND_PROCESS: Final[str] = "process"
KIND_MODULE: Final[str] = "module"

# 模块目录同步的结果词汇（运行时行为）：ExtensionRegistry.sync_modules 返回值中的状态名。
# 使用位置: core/registry.py -> ExtensionRegistry.sync_modules()
# 修改影响: 取值被调用方按字符串比较，变更需同步扩展宿主。
SYNC_REMOVED: Final[str] = "removed"
SYNC_INVALID: Final[str] = "invalid"

# 第一方扩展 id 前缀（运行时行为）。
# 使用位置: core/manifest.py -> ExtensionManifest.from_dict()
# 修改影响: 以此前缀声明 id 的扩展被标记为第一方；非第一方来源声明该前缀时清单校验失败。
FIRST_PARTY_PREFIX: Final[str] = "qvq."

# 扩展 id 的合法形态（运行时行为）：小写字母开头，各段以 . _ - 分隔。
# 使用位置: core/manifest.py -> ExtensionManifest.from_dict()
EXTENSION_ID_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[a-z][a-z0-9]*(?:[._-][a-z0-9]+)*$")

# 扩展 id 与展示名的最大长度（运行时行为）。
# 使用位置: core/manifest.py -> ExtensionManifest.from_dict()
EXTENSION_ID_MAX_LENGTH: Final[int] = 64
EXTENSION_NAME_MAX_LENGTH: Final[int] = 64

# 扩展版本号的合法形态（运行时行为）：以点分隔的数字段，可带预发布或构建后缀。
# 使用位置: core/manifest.py -> ExtensionManifest.from_dict()
EXTENSION_VERSION_PATTERN: Final[re.Pattern[str]] = re.compile(r"^\d+(?:\.\d+){0,3}(?:[-+][0-9A-Za-z.-]+)?$")

# 权限拒绝规则的通配取值（运行时行为）：出现在某扩展的拒绝列表中时表示拒绝其全部已声明权限。
# 使用位置: core/permissions.py -> PermissionPolicy._parse_rule() / decide()
PERMISSION_WILDCARD: Final[str] = "*"

# 工具名的合法形态（运行时行为）：字母、数字、下划线与连字符，长度 1 到 64。
# 使用位置: core/contributions.py -> ToolSpec 的声明校验
# 修改影响: 模型接口对工具名的字符集与长度有限制，放宽前需确认所用模型接口接受。
TOOL_NAME_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

# 钩子分发
# 使用位置: core/hooks.py -> HookDispatcher.dispatch()

# 单个钩子处理器的默认调用超时（秒）。处理器未声明 timeout 时使用。
# 修改影响: 超时的处理器按失败记录，所在运行继续。调小会让慢扩展更早被跳过。
HOOK_TIMEOUT_SECS: Final[float] = 15.0

# 同一扩展在同一钩子点上重复失败的告警间隔（秒）。
# 修改影响: 首次失败记 warning，间隔内的后续失败记 debug，间隔到期后再次记 warning 并带上累计次数。
HOOK_FAILURE_LOG_COOLDOWN_SECS: Final[float] = 60.0

# 钩子返回值中终止后续处理器的控制键（运行时行为）。
# 使用位置: core/hooks.py -> HookDispatcher.dispatch()
HOOK_STOP_KEY: Final[str] = "stop"

# 扩展生命周期
# 使用位置: core/registry.py -> ExtensionRegistry.activate() / deactivate()

# 扩展 on_activate 回调的超时（秒）。超时的扩展进入 FAILED 状态，其贡献全部回收。
EXTENSION_ACTIVATE_TIMEOUT_SECS: Final[float] = 30.0

# 扩展 on_deactivate 回调的超时（秒）。超时不阻断回收流程。
EXTENSION_DEACTIVATE_TIMEOUT_SECS: Final[float] = 10.0

# 扩展存储

# 扩展存储键前缀模板（运行时行为）：{0} 为扩展 id，其后拼接扩展自定义键。
# 使用位置: core/storage.py -> ExtensionStorage.key()
EXTENSION_STORAGE_KEY_PREFIX: Final[str] = "QvQChat:ext:{0}:"

# 运行事件
# 使用位置: core/events.py -> RunEventLog

# 单次运行在内存中保留的事件条数上限（运行时行为）。超出后丢弃最早的事件。
RUN_EVENT_BUFFER_MAX: Final[int] = 500

# 运行摘要历史的保留条数上限（运行时行为）。超出后丢弃最早的运行。
RUN_HISTORY_MAX: Final[int] = 200

# 单个订阅者的事件队列容量（运行时行为）。队列满时丢弃最旧的事件，产生事件的运行不受影响。
EVENT_SUBSCRIPTION_QUEUE_MAX: Final[int] = 256

# 管线
# 使用位置: core/pipeline.py -> Pipeline.execute()

# 内核默认处理器在钩子链中的优先级分界（运行时行为）。
# 修改影响: priority 大于该值的钩子处理器在内核默认处理器之前执行，其余在其后执行。
KERNEL_HOOK_PRIORITY: Final[int] = 0

# 钩子补丁中提前结束运行的控制键（运行时行为）：值为结束原因，运行转入 SKIPPED。
PIPELINE_SKIP_KEY: Final[str] = "skip"

# 交互
# 使用位置: core/interaction.py -> InteractionBroker.ask() / InteractionRequest.accepts()

# 运行向人请求输入时的默认等待超时（秒）。
# 修改影响: 渠道未指定 timeout 时请求等待这么久，超时后运行继续执行且得不到回答。
INTERACTION_DEFAULT_TIMEOUT_SECS: Final[float] = 60.0

# 确认请求的肯定与否定回答词（运行时行为）：比较前去除首尾空白并转为小写。
# 使用位置: core/interaction.py -> InteractionRequest.accepts()；
#           chat/inbox.py -> _answers_pending_confirm()；chat/inbox.py -> _chat_confirmer()（仅否定词）
# 修改影响: 增删词条后，被判定为确认回答的文本随之变化。_chat_confirmer 的肯定词取 chat/inbox.py 的 CONFIRM_WORDS。
CONFIRM_YES_WORDS: Final[frozenset[str]] = frozenset(
    {
        "确认",
        "確認",
        "确定",
        "確定",
        "是",
        "好的",
        "好",
        "同意",
        "可以",
        "行",
        "嗯",
        "对",
        "沒問題",
        "没问题",
        "yes",
        "y",
        "ok",
        "okay",
        "confirm",
        "sure",
        "true",
    }
)
CONFIRM_NO_WORDS: Final[frozenset[str]] = frozenset(
    {
        "否",
        "不",
        "不是",
        "不要",
        "不用",
        "不行",
        "不对",
        "不對",
        "取消",
        "拒绝",
        "拒絕",
        "拒绝执行",
        "不执行",
        "no",
        "n",
        "cancel",
        "false",
        "deny",
    }
)

# 流程与角色（声明式工作流）
# 使用位置: core/flow.py -> RoleSpec.from_dict() / FlowNode.from_dict() / FlowSpec.from_dict()；
#           runtime/flows.py -> FlowRuntime.save_flow() / save_role() / _run_nodes()

# 角色单次指派的最大工具轮次上限与默认轮次（声明约束）。
# 修改影响: 调大允许角色声明更多工具轮次，单次指派耗时与 token 消耗随之上升。
ROLE_MAX_ROUNDS: Final[int] = 15
ROLE_DEFAULT_MAX_ROUNDS: Final[int] = 6

# 流程定义的结构与文本上限（声明约束）。
# 修改影响: 调大允许更大的图与更长的提示文本，校验与上下文体积随之增大。
FLOW_NODES_MAX: Final[int] = 40
FLOW_EDGES_MAX: Final[int] = 120
FLOW_CHOICES_MAX: Final[int] = 20
FLOW_PROMPT_MAX_CHARS: Final[int] = 8000
FLOW_SYSTEM_MAX_CHARS: Final[int] = 8000
FLOW_NAME_MAX_CHARS: Final[int] = 200
FLOW_DESCRIPTION_MAX_CHARS: Final[int] = 2000
FLOW_MODEL_MAX_CHARS: Final[int] = 200

# 已保存流程与角色定义的数量上限（运行时行为）。
# 修改影响: 调大允许保存更多定义，列表接口与存储值体积随之增大。
FLOW_DEFS_MAX: Final[int] = 100
ROLE_DEFS_MAX: Final[int] = 100

# 流程节点文本输出的截断长度与工具返回结果的截断长度（运行时行为）。
# 使用位置: runtime/flows.py -> FlowRuntime._run_nodes()；tools_builtin/flow.py -> flow_run()
# 修改影响: 调小限制后续节点经 {{steps.<id>.text}} 取到的上下文长度；调大占用更多上下文与模型输入。
FLOW_STEP_OUTPUT_MAX_CHARS: Final[int] = 16000
FLOW_TOOL_RESULT_MAX_CHARS: Final[int] = 8000
