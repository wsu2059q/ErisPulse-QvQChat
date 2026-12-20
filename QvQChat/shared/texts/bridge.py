"""接入桥文案
生态桥、MCP 与文档检索使用的界面文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "mcp_name_required": {
        "zh-CN": "MCP 服务器名称不能为空",
        "zh-TW": "MCP 伺服器名稱不能為空",
        "en": "MCP server name is required",
        "ja": "MCP サーバー名は必須です",
        "ru": "Требуется имя MCP-сервера",
    },
    "docs_not_ready": {
        "zh-CN": "本地还没有可用的 ErisPulse 文档缓存：请检查网络，或用 /qvq 刷新文档 / refresh_docs 工具重试",
        "zh-TW": "本機尚無可用的 ErisPulse 文件快取：請檢查網路，或用 refresh_docs 工具重試",
        "en": "No local ErisPulse docs cache yet: check the network and retry with the refresh_docs tool",
        "ja": "ローカルに ErisPulse ドキュメントのキャッシュがありません：ネットワークを確認し refresh_docs "
        "で再試行してください",
        "ru": "Локального кэша документации ErisPulse нет: проверьте сеть и повторите через refresh_docs",
    },
    "docs_not_found": {
        "zh-CN": "文档文件不存在：{file}",
        "zh-TW": "文件不存在：{file}",
        "en": "Documentation file not found: {file}",
        "ja": "ドキュメントが見つかりません：{file}",
        "ru": "Файл документации не найден: {file}",
    },
    "docs_path_denied": {
        "zh-CN": "拒绝访问：只能读取文档目录内的文件",
        "zh-TW": "拒絕存取：只能讀取文件目錄內的檔案",
        "en": "Access denied: only files under the docs root can be read",
        "ja": "アクセス拒否：ドキュメントディレクトリ内のファイルのみ読み取り可能です",
        "ru": "Доступ запрещён: читать можно только файлы внутри каталога документации",
    },
    "docs_read_failed": {
        "zh-CN": "读取文档失败：{error}",
        "zh-TW": "讀取文件失敗：{error}",
        "en": "Failed to read the documentation: {error}",
        "ja": "ドキュメントの読み取りに失敗：{error}",
        "ru": "Не удалось прочитать документацию: {error}",
    },
}
