<div align="center">

[简体中文](README.md) | 繁體中文 | [English](README.en.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="120" alt="ErisPulse" />

# ErisPulse-QvQChat

ErisPulse 的智能體模組：對話、擴充工具、記憶、背景任務與執行觀測。

[![PyPI](https://img.shields.io/pypi/v/ErisPulse-QvQChat)](https://pypi.org/project/ErisPulse-QvQChat/) [![Python](https://img.shields.io/badge/Python-3.11%2B-FFD43B)](pyproject.toml) [![CI](https://img.shields.io/github/actions/workflow/status/wsu2059q/ErisPulse-QvQChat/ci.yml)](https://github.com/wsu2059q/ErisPulse-QvQChat/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

</div>

## 工作原理

訊息經觸發與權限檢查後，模型結合會話上下文選擇工具；工具由 ErisPulse 模組和擴充提供。通知與請求依設定進入收件匣或觸發處理，回應和記憶由同一套執行服務管理。

長任務可派發給獨立會話的子智能體，結果回報原會話。控制台提供執行關係、時間線、用量、稽核與備份；上下文共享和低 token 行為可分別設定。

```text
訊息 / 請求 -> 觸發與權限 -> 上下文 -> 模型與工具 -> 回應與記憶
                                       |
                                       +-> 子任務 -> 回報原會話
```

## 安裝

需要 Python 3.11+、ErisPulse 2.12.1+、一個平台適配器及 OpenAI 相容模型。

```bash
epsdk install ErisPulse-QvQChat
# 或
pip install ErisPulse-QvQChat
```

## 使用

1. 從 Dashboard 進入 QvQChat，或存取 `/QvQChat/view`；獨立執行時存取權杖由啟動日誌提供。
2. 在模型池加入提供商、API Key 和模型，設定人格與工具權限。
3. 設定聊天側管理員：

```toml
[QvQChat]
admins = ["123456"]
```

4. 私訊機器人或在群裡 @ 它；`/qvq` 查看指令，控制台管理任務與會話。

私聊資料預設不進入群聊回應。共享來源、帳戶邊界和新增长期記憶可在會話設定中調整；低 token 頁面顯示實際啟用的行為，不只提供總開關。

## 介面

[線上演示（模擬資料）](https://qvqdemo.erisdev.com)

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/chat-zh-TW.png" width="860" alt="對話" />

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/overview-zh-TW.png" width="860" alt="概覽" />

## 擴充與資料

ErisPulse 模組可宣告服務、人格、知識或技能貢獻，依權限接入智能體；MCP 伺服器也可提供工具。

- [安裝說明](INSTALL.md)
- [架構](ARCHITECTURE.md) · [擴充開發](docs/extensions.md) · [變更紀錄](CHANGELOG.md)
- 配套模組：[QvQStalker](https://github.com/wsu2059q/ErisPulse-QvQStalker) · [QvQMemes](https://github.com/wsu2059q/ErisPulse-QvQMemes) · [QvQComputer](https://github.com/wsu2059q/ErisPulse-QvQComputer)

[MIT](LICENSE)
