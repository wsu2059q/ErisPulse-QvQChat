# 扩展 QvQChat：约定服务与生命周期事件（开发者指南）

ErisPulse 模块通过 `get_meta(services=[...])` 声明服务，生态桥采集工具和软资源，在模块卸载时回收；采集到的工具以第一方扩展 `qvq.eco` 发布，与应用扩展共用清单、权限与停用回收。Harness 扩展清单、贡献项与权限通过扩展注册表装配，内置工具也使用相同接入路径。

**影响面速查表**（实现哪个接口 → 用户/AI/面板会看到什么）：

| 接口 | 开发者提供 | AI 会怎样 | 用户会看到 |
|---|---|---|---|
| 工具 service | 任意 service + `qvq_schemas` 参数说明 | 自动注册为新工具（`eco_` 前缀豁免工具剪枝） | bot 直接获得新能力 |
| `qvq_access` | `{service: "safe"/"admin"}` | 工具访问级别自声明 | 谁能触发由你决定 |
| `qvq_extensions.prompts` | `[{text, priority?}]` | 使用建议注入系统提示 | AI 更懂何时用你的模块 |
| `qvq_extensions.skills` | `[{name, description, body}]` | 技能清单出现，AI 按 `load_skill` 加载 | 人格页/技能页出现条目 |
| `qvq_extensions.knowledge` | `[{title, content, triggers?}]` | 知识检索与 Lorebook 触发 | 知识页出现（只读） |
| `qvq_extensions.memory` | `[{content, importance?, category?, ts?}]` | 记忆召回合并外部条目 | 记忆页可见（只读，不落库） |
| `qvq_extensions.panel` | `{cards: [{title, text?, icon?}], actions: [{label, kind: "url"/"page", target}]}` | — | 概览页生态卡区 + Ctrl+K 快捷动作（只读，卸载即消失） |
| `qvq_personas` | 人格字段全量 | 人格可被绑定/切换 | 人格页出现（卸载即删） |
| `qvq_settings` | `{title}` | — | 设置页插件分区归属标记 |
| lifecycle 事件 | `sdk.lifecycle.register` | — | 消息/回复/任务事件流可订阅 |

---

## 一、最小示例：贡献一个工具

```python
class MyModule(BaseModule):
    @staticmethod
    def get_meta():
        return dict(
            name="MyModule",
            services=[
                {"name": "get_weather", "description": "查城市天气",
                 "signature": "(city: str) -> dict"},
                {"name": "qvq_schemas", "description": "参数级说明",
                 "signature": "() -> dict"},
            ],
        )

    async def get_weather(self, city: str) -> dict:
        return {"city": city, "temp": 25, "sunny": True}

    async def qvq_schemas(self, **_) -> dict:
        return {"get_weather": {"city": "城市名，如 北京"}}

    def on_load(self, event) -> bool:
        return True
```

装上后 bot 立刻能用 `eco_get_weather` 工具——**AI 自动获得新能力，用户无感知**。

## 二、qvq_extensions：一站式贡献软资源

一个服务提交全部软资源（prompts/skills/knowledge/memory），只读、随模块卸载消失：

```python
async def qvq_extensions(self, **_) -> dict:
    return {
        "prompts": [{"text": "用户问起服务器监控时优先用本模块的工具", "priority": 5}],
        "skills": [{"name": "check-server", "description": "检查服务器健康",
                    "body": "1. eco_get_status 查状态\n2. eco_restart 按需重启"}],
        "knowledge": [{"title": "我们的服务器", "content": "主服务器 ip 1.2.3.4 ...",
                       "triggers": ["服务器", "宕机"]}],
        "memory": [{"content": "主人偏好用 Markdown 收报告", "importance": 4}],
        "panel": {"cards": [{"title": "服务器状态", "text": "3 台在线 · 最近巡检通过"}],
                  "actions": [{"label": "打开监控面板", "kind": "url", "target": "https://..."}]},
    }
```

各字段的影响：

- **prompts**：注入系统提示（`eco_prompt` 部件），AI 自行判断时机。用户可在首启引导面板排除某模块的注入（`eco_prompt_exclude`）。
- **skills**：进入技能清单（`<skills>` 块），AI 命中任务时 `load_skill` 加载正文。同名内置技能优先。
- **knowledge**：参与被动检索（`kb_auto_inject`）与 Lorebook 触发（`triggers` 命中最近 5 条消息时自动注入）。只读：不落库、冷却不回写。
- **memory**：**每回合召回时与内置记忆合并打分**（同 `-天数*0.05` 时间惩罚）。只读：不落库、不衰减、用户 forget 不可删外部条目。
- **panel**：面板展示层——`cards` 渲染在概览页「生态模块」卡区，`actions` 进入 Ctrl+K 快速跳转的动作组（`kind: "url"` 外开链接 / `kind: "page"` 跳面板页面，target 为页面 id）。只读展示，不改变 AI 行为。

## 三、qvq_personas：贡献人格

```python
async def qvq_personas(self, **_) -> dict:
    return {"personas": [{"id": "server_admin", "name": "运维管家",
                          "system": "你是运维管家...", "owner_title": "MyModule"}]}
```

人格页出现（id 为 `ext.<module>.<base_id>`），用户可绑定到任意会话；**模块卸载即删**。

## 四、生命周期事件：订阅任务状态

`sdk.lifecycle.register(event, handler)` 订阅——**事件总线是唯一通知通道**，生态模块据此自建任务面板/通知链：

| 事件 | 载荷 | 时机 |
|---|---|---|
| `qvq.message` | chat_key/platform/sender_id/text/is_group/merged | 每条进入 AI 管线的消息 |
| `qvq.replied` | chat_key/reply/tools | bot 完成一轮回复 |
| `qvq.subagent_started` | sub_key/parent_chat_key/task/tools | 后台子智能体启动 |
| `qvq.subagent_progress` | sub_key/parent_chat_key/task/steps | 后台任务里程碑（`subagent_progress_on` 开启时） |
| `qvq.subagent_done` | sub_key/parent_chat_key/task/answer/status/error/ms | 后台任务终态（done/error/cancelled） |

```python
def on_load(self, event) -> bool:
    self.sdk.lifecycle.register("qvq.subagent_done", self._on_task_done)
    return True

async def _on_task_done(self, data: dict) -> None:
    if data.get("status") == "done":
        # 自建通知链：推送到你的渠道 / 更新你的面板
        ...
```

## 五、qvq_access 与 qvq_settings

- `qvq_access`：返回 `{"get_weather": "safe"}`——声明哪些服务对普通群友开放（未声明默认 admin，仅管理员触发）。
- `qvq_settings`：返回 `{"title": "服务器管理"}`——设置页插件分区的归属标记（模块的 qvq_schemas 项会归到你的分区）。

## 六、运行与数据边界

- `run_prompt(chat_key, prompt, ...)` 仍返回文本；`cause_run_id`、`root_run_id`、`allowed_tools` 与 `request_scope` 是可选参数。会话键为 `platform:group:target` 或 `platform:private:target`，账户后缀为 `@account`。
- `qvq.subagent_done` 保留 `sub_key`、`parent_chat_key`、`task`、`answer`、`status`、`error`、`ms`，附加 `run_id`、`root_run_id`、`parent_run_id`。派发与回报是不同的关系；回报产生新的父会话运行。
- 后台主动发言使用 `speak` 的预算准入；`structured=True` 返回 `{"ok": bool, "reply": str}`，用于区分拒绝、空回复与实际生成，省略时仍返回字符串。发送层的 sent、queued、failed、unavailable 应分别处理。
- 外部记忆可声明 `scope` 和 `source_chat_key`，并遵守宿主的来源、账户及私聊到群聊授权。没有来源信息不表示资料可公开；插件自有图库、状态和检索仍需实现自身的数据边界。
- `qvq_media` 的 send 模式接收目标和 `account`；服务应绑定该账户并返回真实 `ok` 回执。接收参数但忽略账户会导致错误目标账户。
- `/api/qvq/events` 是控制台的 Bearer fetch SSE；不替换 SDK 的 `qvq.*` 生命周期事件。重连以快照同步，不保证历史增量重放。
- skills、knowledge、memory 软资源不写入宿主存储，随模块卸载回收；同名技能以内置项优先。收集失败按模块隔离。

更多专题：[联网与站点解析扩展](ecosystem-web.md)（站点专有解析由生态模块实现的分工示例）。
