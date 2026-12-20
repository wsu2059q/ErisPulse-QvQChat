# QvQChat 架构文档

技术架构与模块职责说明。使用与配置说明见 [README](README.md)。

## 包结构

单一发行包 `ErisPulse-QvQChat`，`core` 为 Harness，其余为同一发行包内的子包。

```
QvQChat/
├── Main.py                  # 组合根/入口：装配各 mixin、声明配置类与翻译类、注册控制台入口
├── core/                    # Harness：Run、管线、权限、事件、扩展契约（不依赖业务子包）
├── shared/                  # utils / constants / net / version 与 texts/（无业务依赖）
│   └── texts/               # 界面文案：按使用它的子包拆分，__init__ 合并为 STRINGS 并提供 t()
├── runtime/                 # 运行时服务
│   ├── config/              # 配置：按领域拆分的字段类与五语言说明类，__init__ 聚合为 QvQConfig
│   ├── i18n.py              # QvQI18n：聚合 runtime/config 各领域的翻译键
│   ├── lifecycle.py         # 加载、健康探针、配置热更新、子智能体监听
│   ├── services.py          # run_prompt / dashboard chat / task / handover / speak
│   ├── admin.py             # 管理员判定、工具权限、审计
│   ├── authorization.py     # 框架主人与管理员名单解析
│   ├── host.py              # runtime mixin 的宿主类型契约
│   ├── scheduler.py         # 定时任务与 Cron 托管
│   ├── triggers.py          # 命令/消息触发器
│   ├── migrations.py        # 启动数据迁移
│   ├── skills.py            # 技能管理
│   ├── state.py             # 进程内瞬态状态
│   └── live.py              # 会话级 Live 流与 SSE 订阅
├── extensions/              # 内置工具作为第一方扩展的装载与注册表
├── agent/                   # AgentRunner、工具注册表、人格、提示词
├── engine/                  # 模型池、分派、OpenAI 适配、供应商预设
├── conversation/            # prepare/finalize、上下文、压缩、记忆、知识库、投递
├── chat/
│   ├── host.py              # 聊天侧 mixin 的宿主契约（纯类型声明，不含运行逻辑）
│   ├── inbox.py             # InboxMixin 组合
│   ├── inbox_parts/         # media / context / routing / turn / handover
│   ├── commands/            # /qvq 命令树：声明、路由、权限、处理器
│   ├── card_ui/             # 聊天卡片：模型、渲染器、发送通道
│   ├── cli.py               # CliMixin 组合
│   └── cli_parts/           # policy / ops / common
├── dashboard/
│   ├── host.py              # 控制台 mixin 的宿主契约（纯类型声明，不含运行逻辑）
│   ├── manager.py           # REST/SSE 路由、鉴权、视图与分享
│   ├── api_config.py        # ConfigApiMixin 组合
│   ├── config_api/          # models / personas / translate / tools / skills / data / config
│   ├── api_sessions.py      # SessionsApiMixin 组合
│   ├── sessions_api/        # accounts / messages / memory / shares / settings / todo
│   ├── api_ops.py           # OpsApiMixin 组合 + StorageApiMixin
│   ├── ops_api/             # usage / tasks / knowledge / audit / organize
│   ├── api_harness.py / api_triggers.py / trash.py
│   └── static/              # 控制台前端构建产物
├── tools_builtin/           # 内置工具（每个文件 register(registry, main)）
├── bridge/                  # 生态桥、文档检索、MCP
└── participation/           # 群聊参与决策
```

根目录下的 `Config.py`、`I18n.py`、`utils.py`、`texts.py`、`constants.py`、`version.py`、`scheduler.py`、`triggers.py`、`migrations.py`、`skills.py`、`runtime_state.py`、`prompts.py`、`providers.py` 是兼容出口，分别转发到 `runtime.*`、`shared.*`、`agent.prompts` 或 `engine.presets`。新代码使用新路径。

依赖方向：`core` 不依赖业务子包；`shared` 只依赖标准库与自身；业务子包不得导入 `dashboard`；`dashboard` 只经服务/API 调用业务。`tests/test_import_layers.py` 固化这些边界。

`frontend/` 为控制台源码（Vue 3 + Vite + TypeScript，包管理器 pnpm）：`pnpm build` 输出到 `QvQChat/dashboard/static`；`demo/mock_backend.py` 是带演示数据的本地预览后端。

## 数据流

### 消息对话

```
适配器事件
  → message.on_message(priority=50)
      命令前缀放行 → 会话路由 → 触发判定
        （接管会话 ＞ 私聊 ＞ 群聊@/唤醒前缀 ＞ 成员白名单）
  → event.done() 认领 → 限流 → 短窗口合批
  → _process（按 chat_key 串行，占线时排队/打断）：
      prepare：按需压缩 → persona 解析 → system 组装
        （人格+时间+场景+早期摘要+技能/知识库注入）→ 记忆召回
      上下文（空则从 event.history 回填）→ AgentRunner.run
        工具循环：pool.chat → tool_calls 并发执行 → 回填 → 循环
      回复 → Delivery 投递（转发/直发标记、分段、复述抑制）
```

### 合成上下文（定时任务 / 主动开口 / Dashboard 对话 / RPC）

```
run_prompt(chat_key, prompt, origin)
  → 同一套 persona/system 组装与工具循环（persist=False 不落上下文）
  → 按需经 delivery.send_segments 发送到目标会话
```

定时任务到点由 scheduler 轮询触发；装有 ErisPulse-Cron 时注册到 Cron 托管（callback_data 携带任务 id，on_trigger 回调分发），Cron 卸载后自动回落到内置轮询。

### 工具的三个来源

| 来源 | 前缀 | 注册时机 |
|---|---|---|
| builtin | 无 | on_load，内置工具扩展清单 |
| eco | `eco_` | 启动时 `sdk.module.services()` 全量枚举；监听 `module.load`/`module.unload` 防抖热更新；以 `qvq.eco` 扩展发布 |
| mcp | `mcp_` | 启动连接各 MCP 服务器，`tools/list` 发现；以 `qvq.mcp` 扩展发布 |

工具名冲突时自动追加序号；`disabled_tools` 支持前缀通配过滤。

### 扩展规范（外部模块即扩展）

扩展就是普通 ErisPulse 模块。第一层：`meta.services` 声明的服务自动映射为工具。第二层：模块可选实现两个约定服务，生态桥在每次刷新时经 `sdk.module.call` 逐个探测（未实现即跳过）：

| 约定服务 | 采集结果 |
|---|---|
| `qvq_schemas()` → `dict[服务名, JSON Schema]` | 覆盖签名推断的工具参数定义 |
| `qvq_personas()` → `list[{"id","name","system","opening"?,"tools"?}]` | 注册为 `ext.<模块>.<id>` 人格预设，模块卸载自动清理 |
| `qvq_triggers()` → `list[触发定义]` | 注册为生态触发器；模块刷新/卸载时按声明同步，控制台只读 |

模块无需声明这两个服务本身——它们是 QvQChat 侧的探测约定，不进入工具列表。

## 运行身份与实时观测

`extensions.host.ExtensionHost` 装配内核 RunManager、RunEventLog、HookDispatcher 与 InteractionBroker，`runtime.execution.ExecutionRuntime` 对接业务入口、持久化记录和 SDK。平台回合、`run_prompt`、Dashboard 对话、子智能体、让渡分支以及 AI 整理、翻译、分享续聊、模型探针和健康探测等辅助调用共用运行身份；同一入口内的 AgentRunner 复用当前运行。

`Pipeline` 的 `agent` 阶段包裹业务操作，`stages.agent` 表示整体耗时。模型尝试和工具调用各有独立 span，投递记录发送层的实际结果；阶段耗时不等于模型耗时，运行成功也不等于消息送达。

- `id` 标识一次运行，`root_id` 标识关联链；`parent_id` 表示派发，`cause_id` 表示子任务回报引起的新运行，均不使用会话键代替。
- `QvQChat:runs:index` 保存摘要，`QvQChat:runs:{id}` 保存摘要和有界事件。重启后的非终态运行标为 interrupted，不自动重放工具或平台操作。
- 模型观测包含尝试顺序、密钥 id、首段文本耗时、已报告用量与配置价格估算；没有报告的用量和价格保留未知。上下文观测包含实际注入部件的文本 token 估算、来源键和检索条目，不保存正文增量或推理流。
- `GET /api/qvq/events` 通过 Bearer 鉴权的 fetch SSE 返回 snapshot/change；重连和队列溢出重新同步快照。全局流不承载逐 token 输出。
- 运行详情、取消与确认回答分别经 `/api/qvq/runs/detail`、`/runs/cancel`、`/runs/answer`；确认必须携带当前 interaction id。取消仅作用于指定运行。

## 上下文与低 token 策略

会话策略继续使用 `QvQChat:chatcfg:{chat_key}`。ContextPolicy 控制独立、个人连续性和显式来源三种模式，分别约束账户共享、私聊资料进入群聊和长期记忆写入。外部来源仅临时注入系统部件，不写成当前会话的历史消息；权限过滤在语义检索前执行。

BudgetPolicy 合并全局、会话覆盖和超限自动降级，返回生效来源、预设及行为清单。历史裁剪保留完整回合，输出限制同时约束模型重试和流式续写。只读提示词预览不压缩、不写入、不调用外部模型或嵌入服务。

提供商的 `api_keys` 保存带 id、备注和启用状态的凭据列表；省略该字段保留原值，已存 id 的空密钥保留原密钥，明确提交的列表决定保留项。旧 `api_key` 接口仍可设置首个密钥。启用密钥轮换，认证失败停用至密钥或地址改变，429 至少等待上游 Retry-After；模型故障与密钥故障分开记录。控制台和模型管理工具只返回脱敏值。

## 聊天命令

`/qvq` 是唯一根命令，命令树声明在 `chat/commands/registry.py`，按 `session`、`agent`、`automation`、`system` 四组组织。`router.py` 负责最长路径匹配、成员/管理员/主人权限检查、未知命令建议与帮助；`handlers.py` 只实现叶子行为。

- `/qvq` 打开命令中心；`/qvq help <分组|命令>` 查看帮助
- 权限在路由层统一判断，处理器不再重复做管理员校验
- 命令输出统一走 `chat/card_ui`：数据模型、渲染器与 Takumi 图片通道；未装 Takumi 时回退同一卡片的纯文本
- 卡片视觉采用 Miuix / HyperOS 分组语言：标题在卡片外、分组内容卡、12px 外边距与 16px 内边距、连续圆角；亮/暗主题令牌在 `card_ui/theme.py`
- 旧扁平子命令已移除，不再保留兼容别名

## 安全模型

- **路径**：`work_dirs` 白名单（空则仅当前工作目录），permissive 级解除
- **命令**：内置黑名单正则 + `blocked_patterns` 追加，命中即拒；standard 级危险命令走 `event.wait_reply` 聊天内确认，确认提示带出将执行的命令全文或代码（非聊天来源拒绝执行）
- **信任**：`trust_agent` 开启后跳过全部确认（仍审计）
- **权限**：`admins` 非空时，电脑操作/写文件/会话接管限管理员；dashboard 与 RPC 来源视为本机可信
- **审计**：computer/code 类工具全部落 `QvQChat:audit`（上限 500 条），Dashboard 审计页可查
- **出站**：`web_fetch` 仅接受 http(s)，拒绝带凭据的 URL 以及解析到私网、回环、链路本地或云元数据地址的目标；重定向逐跳校验
- **执行**：`run_command` 走 shell 并有超时强杀；`run_python` 在独立临时目录执行后清理；`run_python_sdk` 在宿主进程执行，仅管理员在 standard 级确认后可用，strict 级禁用，不提供文件或网络隔离
- **Web 鉴权**：全部 API 路由经统一 guard——装有 Dashboard 时复用其 `verify_request`（Bearer 请求头），未装时校验自有令牌（`view_token` 配置或首次启动生成并打印日志）；`/QvQChat/view` 返回页面外壳，数据接口全部要求令牌

## 存储布局（sdk.storage KV，键全部用冒号避免点分嵌套）

| 键 | 内容 |
|---|---|
| `QvQChat:providers` | 模型池（Provider 及其模型；旧版 `QvQChat:models` 自动迁移） |
| `QvQChat:modelsdev` | models.dev 模型目录缓存（拉取远端模型列表用） |
| `QvQChat:personas` | 自定义人格 |
| `QvQChat:default_persona` | 默认人格 id |
| `QvQChat:binding:{chat_key}` | 会话人格绑定 |
| `QvQChat:conv:{chat_key}` | 对话上下文、persona 指针、早期摘要、置顶/归档标记、成员白名单 |
| `QvQChat:conv_meta:{chat_key}` | 会话列表元数据（updated/标记/名称/turns/末条预览），与会话 blob 同一保存路径写；会话列表与计数零 blob 读取 |
| `QvQChat:conv_index` | 会话键索引（首访对账自愈；会话 blob 删除后随删） |
| `QvQChat:event_inbox:index` | 事件收件箱账户索引（{账户: 未读数}；收件箱列表不再全表扫描） |
| `QvQChat:routes` | 跨会话路由（来源会话 → 目标会话） |
| `QvQChat:mem:{chat_key}` | 长期记忆（`global` 为全局作用域） |
| `QvQChat:kb` | 知识库条目 |
| `QvQChat:skills` | 用户自定义技能 |
| `QvQChat:tasks` | 定时任务 |
| `QvQChat:task_runs` | 定时任务运行记录（保留最近 50 条） |
| `QvQChat:usage:{date}` | 当日 token / 调用用量 |
| `QvQChat:nick:{platform}:{group_id}` | 群名片缓存 |
| `QvQChat:audit` | 操作审计 |
| `QvQChat:mcp_servers` | MCP 服务器配置 |
| `QvQChat:triggers` | 触发器定义（控制台 / 生态 / 智能体） |
| `QvQChat:trigger_runs` | 触发器运行记录（保留最近 50 条） |
| `QvQChat:shares` | 会话分享记录 |
| `QvQChat:ui_defaults` | Dashboard 会话 UI 默认值 |
| `QvQChat:auth_token` | 独立访问令牌（`view_token` 未配置时生成） |
| `QvQChat:migrations:report` | 最近一次数据迁移报告（逐步骤状态与变更数） |
| `QvQChat:migrations:state` | 逐步骤最近一次的迁移结果 |

近期对话历史不重复存储：冷启动从框架会话收件箱（`event.history`）回填，之后由对话上下文承载。

### 数据迁移

`migrations.py` 的 `LegacyMigrator` 在 `on_load` 初始化完成后自动执行一次，归一化 4.x 遗留的存储形态：旧模型表（`QvQChat:models` → 提供商池）、人格镜像（会话状态回填为 KV 绑定的权威值）、旧版会话预算默认（显式 0 删键）、会话上下文清洗（历史回填标注/空文本条目/缺失字段）、会话索引对账、会话列表元数据回填、MCP 服务器 transport 补全、面板默认值类型收敛。迁移幂等且不删除旧键，单步失败不阻断其余步骤；报告经 `GET /api/qvq/migrations` 查询、`POST /api/qvq/migrations/run` 手动重跑（存储与备份页可见）。

## Dashboard

独立路由与侧边栏视窗同一页面：`manager.py` 经 `sdk.router` 注册 REST 路由与 `GET /QvQChat/view`（外壳读取 `dashboard/static/index.html`），`register_view` 以 `iframe_url=/QvQChat/view` 挂进 Dashboard 侧边栏。前端源码在 `frontend/`（Vue 3 + Vite + TypeScript，base `/QvQChat/static/`），`pnpm build` 输出到 `dashboard/static/`；`src/i18n/locales` 内置 zh-CN / zh-TW / en / ja / ru 五语言词条。导航分「对话 / 智能体 / 知识 / 观测 / 数据 / 设置」六个大区，页面切换在各区顶部的标签栏；定时任务与触发器归入智能体。对话为默认首屏，设置页按 12 个规则类别集中管理配置；主动发言的提供与配置由生态插件自行管理，控制台不展示提供者。

鉴权：每个 API 路由包一层 guard——有 Dashboard 用它的 `verify_request`，没有则校验自有令牌（Bearer 头或 `?token=`，与 `localStorage.__ep_tk__` / `qvq_token` 对应）；令牌无效返回 401，前端弹出登录浮层。`/QvQChat/view` 外壳本身不拦，数据接口全部要求令牌。对话页直接调用 `run_prompt`。

## 运行时五语言

全部面向用户的运行时文案集中在 `texts.py`，on_load 时经 `i18n.register` 注册到框架（domain=QvQChat，卸载自动清理），覆盖 zh-CN / zh-TW / en / ja / ru；`t(key, **kw)` 按框架当前语言取词。工具层的终端输出（异常详情、进程输出等）保持英文中性文本，由模型在回复中自然转译。
