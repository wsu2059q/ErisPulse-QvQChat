"""控制台文案
控制台接口使用的界面文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "dashboard_session_name": {
        "zh-CN": "网页对话",
        "zh-TW": "網頁對話",
        "en": "Web chat",
        "ja": "ウェブチャット",
        "ru": "Веб-чат",
    },
    "share_chat_system": {
        "zh-CN": "访问者正在通过一个只读分享链接基于这段对话继续提问。只依据上下文内容回答；"
        "超出上下文的问题就说明不知道。这是纯文本对话：不执行任务、不调用任何工具、不承诺任何操作。"
        "回答保持简洁。",
        "zh-TW": "訪問者正在透過一個唯讀分享連結基於這段對話繼續提問。只依據上下文內容回答；"
        "超出上下文的問題就說明不知道。這是純文字對話：不執行任務、不呼叫任何工具、不承諾任何操作。"
        "回答保持簡潔。",
        "en": "A visitor is continuing this conversation through a read-only share link. Answer only from the context "
        "below; say you don't know when it's beyond it. This is plain-text chat: no tasks, no tools, no promised "
        "actions. Keep replies concise.",
        "ja": "訪問者が読み取り専用の共有リンクを通じてこの会話に基づいて質問を続けています。"
        "文脈の内容に基づいてのみ回答し、範囲外のことはわからないと述べてください。これはテキストのみの会話です："
        "タスク実行・ツール呼び出し・操作の約束はしません。簡潔に答えてください。",
        "ru": "Посетитель продолжает этот разговор по ссылке «только для чтения». Отвечайте только на основе контекста;"
        " если вопрос за его пределами — так и скажите. Это чисто текстовый чат: никаких задач, инструментов и "
        "обещаний действий. Отвечайте кратко.",
    },
    "attachment_saved": {
        "zh-CN": "[attachment {name}] 已保存到: {path}（{size} 字节）。这是磁盘上的真实文件，可用 run_command / "
        "read_file 等工具按需读取或解压。",
        "zh-TW": "[attachment {name}] 已儲存到: {path}（{size} 位元組）。這是磁碟上的真實檔案，可用 run_command / "
        "read_file 等工具按需讀取或解壓。",
        "en": "[attachment {name}] saved to: {path} ({size} bytes). A real file on disk — inspect or extract it with "
        "tools like run_command / read_file as needed.",
        "ja": "[attachment {name}] 保存先: {path}（{size} バイト）。実ファイルなので run_command / read_file "
        "などのツールで読み取り・解凍できます。",
        "ru": "[attachment {name}] сохранён в: {path} ({size} байт). Это реальный файл на диске — читайте или "
        "распаковывайте инструментами run_command / read_file.",
    },
    "kb_need_title_content": {
        "zh-CN": "需要标题与内容",
        "zh-TW": "需要標題與內容",
        "en": "Title and content are required",
        "ja": "タイトルと内容が必要です",
        "ru": "Нужны заголовок и содержимое",
    },
}
