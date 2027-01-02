# QvQChat 智能体开发事项

本仓库是 ErisPulse 的通用智能体模块。以下规则与 SDK 仓库 `AGENTS.md` 一致，冲突时以 SDK 规则为准。

你必须遵守以下规则：

## 代码修改
- 1. 修改源代码时必须确认上下游正常：SDK（`ErisPulse>=2.12.1`）、伴侣插件（QvQStalker / QvQMemes）、Dashboard
- 2. docstring 与注释遵循 SDK `docs/zh-CN/styleguide/docstring.md`：模块 docstring 写模块名与功能；公共类与方法写 `:param:` / `:return:` / `:raises:`；内部成员标注 `{!--< internal-use >!--}`
- 3. 注释只写客观事实（代码做什么、契约与外部约束是什么）。不写设计缘由、背景故事、决策过程、改动动机，不写"我们 / 本脚本"式叙述，不引用历史事故、工单号与迭代过程。既有解释性注释随触碰到的文件一并清理；混合注释只保留事实部分
- 4. 行为参数（超时、重试、冷却、上限、阈值）定义在 `QvQChat/core/constants.py`（内核）或 `QvQChat/constants.py`（模块其余部分），注明使用位置与修改影响；实现文件不写裸数字
- 5. 模块顶部不允许直接定义自由函数：单个类使用的能力收进类的私有方法或闭包；跨类复用的能力才是模块级函数，并进入 `__all__`
- 6. 新增或修改公共 API 时同步对应模块的 `__all__`
- 7. 新增异常挂在 `QvQChat.core.errors.QvQChatError` 层级下（它继承 `ErisPulseError`），并进入 `__all__`
- 8. 遇到问题必须定位根因、从架构层面修复，不叠加补丁绕过

## 架构与目录
- 9. `QvQChat/core/` 是 Harness 内核：Run 状态机、分阶段管线、扩展注册表、权限、事件流、交互中转。内核只依赖标准库与异常基类，不引用 SDK 单例；与 ErisPulse 的对接代码放在 `QvQChat/extensions/`
- 9.1 项目只发布一个 `ErisPulse-QvQChat` 发行包。`core` 是 Harness；`shared` 放无业务依赖的通用工具/常量/文案/版本；`runtime` 放进程运行时服务（生命周期配置、调度、触发器、迁移、状态、Live 流）；业务能力按 `agent`、`engine`、`conversation`、`chat`、`dashboard`、`tools_builtin`、`bridge`、`participation` 划分，均为同一发行包内的子包。
- 9.2 依赖方向：`core` 不依赖任何业务子包；`shared` 只依赖标准库与自身；业务子包不得导入 `dashboard`；`dashboard` 只通过服务/API 调用业务，不直接写存储。`Main.py` 是组合根，允许装配 `dashboard`。
- 9.3 旧路径保留兼容出口（如 `QvQChat/utils.py`、`QvQChat/scheduler.py`），新代码必须使用新路径（`QvQChat.shared.*`、`QvQChat.runtime.*`）。新增兼容出口必须标注迁移目标，且不得放业务实现。
- 9.4 `tests/test_import_layers.py` 固定上述边界；新增跨层导入前先调整设计，不得直接放宽测试。
- 10. 能力一律以扩展形式接入：内置工具、生态桥、MCP 与第三方模块走同一套清单、贡献项与权限；核心代码不为内置扩展开后门
- 11. 对外表面保持兼容：模块 services、REST 路由、`qvq.*` 事件、`qvq_*` 约定服务、配置键、存储键。变更必须记入 `CHANGELOG.md` 并给出迁移方式
- 12. 内核公共契约（清单字段、钩子点、钩子载荷与返回结构）按 `HARNESS_API_MAJOR` 做版本约束：破坏性变更递增主版本，新增可选字段不递增

## 测试与检查
- 13. 修改完毕后必须通过三项检查（与 CI 门禁一致）：`uv run pytest tests/ -q`、`uvx ruff check QvQChat tests`、`uv run basedpyright`。basedpyright 当前覆盖 `core`、`extensions`、`shared`、`runtime`；新增或迁移到这些目录的代码必须满足完整类型检查，其余目录按阶段扩围，不得把新错误加入已知基线。
- 14. 涉及内核（`core/`）、接入层（`extensions/`）、管线、存储、迁移的修改，必须补充或更新 pytest 用例
- 15. 重构既有行为前先补特征测试钉住现状，再改实现

## 文档与变更记录
- 16. 用户可感知的变更更新 `CHANGELOG.md` 当前开发版本条目：同一主题更新既有条目为最终形态，不追加过程记录
- 17. 开发者文档：扩展开发见 `docs/extensions.md`，架构见 `ARCHITECTURE.md`。两份文档描述当前形态，不记录迭代历史
- 18. `docs/optimization-*.md` 与 `docs/batches-*.md` 是历史过程记录：不作为依据，不新增同类文件

## 提交信息
- 19. 提交信息只说提交了什么：一行主题（conventional commits 前缀 + 中文概述），不写改动细节、动机与影响面；主题不挂括号罗列要点
