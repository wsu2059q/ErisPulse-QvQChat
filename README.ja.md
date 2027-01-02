<div align="center">

[简体中文](README.md) | [繁體中文](README.zh-TW.md) | [English](README.en.md) | 日本語 | [Русский](README.ru.md)

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="120" alt="ErisPulse" />

# ErisPulse-QvQChat

会話、拡張ツール、記憶、バックグラウンドタスク、実行観測を提供する ErisPulse のエージェントモジュールです。

[![PyPI](https://img.shields.io/pypi/v/ErisPulse-QvQChat)](https://pypi.org/project/ErisPulse-QvQChat/) [![Python](https://img.shields.io/badge/Python-3.11%2B-FFD43B)](pyproject.toml) [![CI](https://img.shields.io/github/actions/workflow/status/wsu2059q/ErisPulse-QvQChat/ci.yml)](https://github.com/wsu2059q/ErisPulse-QvQChat/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

</div>

## 仕組み

トリガーと権限を確認し、モデルが会話の文脈をもとに ErisPulse モジュールや拡張のツールを選びます。通知と要求は設定に従って受信箱へ入り、必要に応じて処理を起動します。返信と記憶は共通の実行サービスが管理します。

長いタスクは独立した会話のサブエージェントに委任し、元の会話へ結果を報告できます。コンソールには実行関係、タイムライン、使用量、監査、バックアップがあり、文脈共有と低トークン動作も設定できます。

```text
メッセージ / 要求 -> トリガーと権限 -> 文脈 -> モデルとツール -> 返信と記憶
                                               |
                                               +-> サブタスク -> 元の会話へ報告
```

## インストール

Python 3.11+、ErisPulse 2.12.1+、プラットフォームアダプター、OpenAI 互換モデルが必要です。

```bash
epsdk install ErisPulse-QvQChat
# または
pip install ErisPulse-QvQChat
```

## 使用方法

1. Dashboard または `/QvQChat/view` から開きます。単独実行時のアクセストークンは起動ログで確認できます。
2. モデルプールにプロバイダー、API Key、モデルを追加し、人格とツール権限を設定します。
3. チャット管理者を設定します：

```toml
[QvQChat]
admins = ["123456"]
```

4. ボットに私信を送るか、グループでメンションします。`/qvq` でコマンドを確認し、コンソールでタスクと会話を管理します。

私聊資料は既定でグループ返信に使いません。会話設定で参照元、アカウント境界、長期記憶の追加を調整できます。低トークン設定では総合スイッチだけでなく、実際に有効な動作も確認できます。

## 画面

[オンラインデモ（模擬データ）](https://qvqdemo.erisdev.com)

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/chat-ja.png" width="860" alt="会話" />

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/overview-ja.png" width="860" alt="概要" />

## 拡張と資料

ErisPulse モジュールはサービス、人格、知識、技能を提供し、権限確認を通じて接続できます。MCP サーバーのツールも利用できます。

- [インストール説明](INSTALL.md)
- [構造](ARCHITECTURE.md) · [拡張開発](docs/extensions.md) · [変更履歴](CHANGELOG.md)
- 関連モジュール：[QvQStalker](https://github.com/wsu2059q/ErisPulse-QvQStalker) · [QvQMemes](https://github.com/wsu2059q/ErisPulse-QvQMemes) · [QvQComputer](https://github.com/wsu2059q/ErisPulse-QvQComputer)

[MIT](LICENSE)
