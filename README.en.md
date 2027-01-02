<div align="center">

[简体中文](README.md) | [繁體中文](README.zh-TW.md) | English | [日本語](README.ja.md) | [Русский](README.ru.md)

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="120" alt="ErisPulse" />

# ErisPulse-QvQChat

An ErisPulse agent module for conversations, extension tools, memory, background tasks, and run observability.

[![PyPI](https://img.shields.io/pypi/v/ErisPulse-QvQChat)](https://pypi.org/project/ErisPulse-QvQChat/) [![Python](https://img.shields.io/badge/Python-3.11%2B-FFD43B)](pyproject.toml) [![CI](https://img.shields.io/github/actions/workflow/status/wsu2059q/ErisPulse-QvQChat/ci.yml)](https://github.com/wsu2059q/ErisPulse-QvQChat/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

</div>

## How it works

After trigger and permission checks, the model uses conversation context to select tools provided by ErisPulse modules and extensions. Notices and requests enter the inbox or trigger configured handling; the same runtime services manage replies and memory.

Long tasks can be delegated to sub-agents with separate conversations, which report back to the original conversation. The console provides run relationships, execution timelines, usage, auditing, and backups; context sharing and low-token behaviors are configurable.

```text
Message / request -> Trigger & permissions -> Context -> Model & tools -> Reply & memory
                                                          |
                                                          +-> Subtask -> Report back
```

## Installation

Requires Python 3.11+, ErisPulse 2.12.1+, a platform adapter, and an OpenAI-compatible model.

```bash
epsdk install ErisPulse-QvQChat
# or
pip install ErisPulse-QvQChat
```

## Usage

1. Open QvQChat from Dashboard or `/QvQChat/view`; standalone mode provides an access token in the startup log.
2. Add a provider, API key, and model, then configure personas and tool permissions.
3. Configure chat administrators:

```toml
[QvQChat]
admins = ["123456"]
```

4. Message the bot privately or mention it in a group. `/qvq` lists commands; manage tasks and conversations in the console.

Private data does not enter group replies by default. Conversation settings control sharing sources, account boundaries, and new long-term memories. Low-token settings show effective behaviors instead of only a master switch.

## Interface

[Online demo with mock data](https://qvqdemo.erisdev.com)

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/chat-en.png" width="860" alt="Conversation" />

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/overview-en.png" width="860" alt="Overview" />

## Extensions and documentation

ErisPulse modules can contribute services, personas, knowledge, and skills with permission checks; MCP servers can also provide tools.

- [Installation guide](INSTALL.md)
- [Architecture](ARCHITECTURE.md) · [Extension development](docs/extensions.md) · [Changelog](CHANGELOG.md)
- Companion modules: [QvQStalker](https://github.com/wsu2059q/ErisPulse-QvQStalker) · [QvQMemes](https://github.com/wsu2059q/ErisPulse-QvQMemes) · [QvQComputer](https://github.com/wsu2059q/ErisPulse-QvQComputer)

[MIT](LICENSE)
