<div align="center">

[简体中文](README.md) | [繁體中文](README.zh-TW.md) | [English](README.en.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="120" alt="ErisPulse" />

# ErisPulse-QvQChat

ErisPulse 的智能体模块：对话、扩展工具、记忆、后台任务与运行观测。

[![PyPI](https://img.shields.io/pypi/v/ErisPulse-QvQChat)](https://pypi.org/project/ErisPulse-QvQChat/) [![Python](https://img.shields.io/badge/Python-3.11%2B-FFD43B)](pyproject.toml) [![CI](https://img.shields.io/github/actions/workflow/status/wsu2059q/ErisPulse-QvQChat/ci.yml)](https://github.com/wsu2059q/ErisPulse-QvQChat/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

</div>

## 工作原理

消息经触发与权限检查后，模型结合会话上下文选择工具；工具由 ErisPulse 模块和扩展提供。通知与请求按配置入箱或触发处理，回复和记忆由同一套运行服务管理。

长任务可派发给独立会话的子智能体，结果回报原会话。控制台提供运行关系、执行时间线、用量、审计和数据备份；上下文共享与低 token 行为可以单独配置。

```text
消息 / 请求 -> 触发与权限 -> 上下文 -> 模型与工具 -> 回复与记忆
                                      |
                                      +-> 子任务 -> 回报原会话
```

## 安装

需要 Python 3.11+、ErisPulse 2.12.1+，以及一个平台适配器和 OpenAI 兼容模型。

```bash
epsdk install ErisPulse-QvQChat
# 或
pip install ErisPulse-QvQChat
```

## 使用

1. 从 Dashboard 进入 QvQChat，或访问 `/QvQChat/view`；独立运行时访问令牌由启动日志提供。
2. 在模型池添加提供商、API Key 和模型，配置人格与工具权限。
3. 配置聊天侧管理员：

```toml
[QvQChat]
admins = ["123456"]
```

4. 私聊机器人或在群里 @ 它；`/qvq` 查看命令，控制台管理任务和会话。

私聊资料默认不进入群聊回复。共享来源、账户边界和长期记忆写入可在会话设置中调整；低 token 页面显示实际启用的行为，而不只提供总开关。

## 界面

[在线演示（模拟数据）](https://qvqdemo.erisdev.com)

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/chat-zh-CN.png" width="860" alt="对话" />

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/overview-zh-CN.png" width="860" alt="概览" />

## 扩展与资料

ErisPulse 模块可声明服务、人格、知识或技能贡献，按权限接入智能体；MCP 服务器也可提供工具。

- [安装说明](INSTALL.md)
- [架构](ARCHITECTURE.md) · [扩展开发](docs/extensions.md) · [变更记录](CHANGELOG.md)
- 配套模块：[QvQStalker](https://github.com/wsu2059q/ErisPulse-QvQStalker) · [QvQMemes](https://github.com/wsu2059q/ErisPulse-QvQMemes) · [QvQComputer](https://github.com/wsu2059q/ErisPulse-QvQComputer)

[MIT](LICENSE)
