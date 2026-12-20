"""控制台接口回归：删除会话、带多模态内容的会话消息。"""

from fakes import FakeMain, FakeRequest
from QvQChat.conversation.repository import CONV_PREFIX
from QvQChat.dashboard.manager import DashboardManager

CHAT_KEY = "onebot11:private:u1"
IMAGE_URL = "data:image/png;base64,AAAA"


def make_manager():
    main = FakeMain()
    return main, DashboardManager(main)


async def test_sessions_delete_removes_session_and_returns_undo_token():
    """删除已有会话：状态被移除，并返回可用于撤销的回收站令牌。"""
    main, manager = make_manager()
    await main.sdk.storage.aset(CONV_PREFIX + CHAT_KEY, {"contexts": [{"role": "user", "content": "hi"}]})

    result = await manager.sessions_delete(FakeRequest(body={"chat_key": CHAT_KEY}))

    assert result["ok"] is True
    assert result["undo"]
    assert await main.sdk.storage.aget(CONV_PREFIX + CHAT_KEY, None) is None


async def test_sessions_delete_missing_session_reports_no_undo():
    """删除不存在的会话：不报错，没有可撤销的内容。"""
    _main, manager = make_manager()

    result = await manager.sessions_delete(FakeRequest(body={"chat_key": CHAT_KEY}))

    assert result == {"ok": False, "undo": ""}


async def test_sessions_delete_requires_chat_key():
    _main, manager = make_manager()

    assert await manager.sessions_delete(FakeRequest(body={})) == ({"error": "chat_key required"}, 400)


async def test_session_messages_flattens_multimodal_content():
    """多模态消息：文本段合并为 content，图片段整理为附件列表。"""
    main, manager = make_manager()
    await main.sdk.storage.aset(
        CONV_PREFIX + CHAT_KEY,
        {
            "contexts": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "看看这张"},
                        {"type": "text", "text": "还有这段"},
                        {"type": "image_url", "image_url": {"url": IMAGE_URL}},
                    ],
                }
            ]
        },
    )

    data = await manager.session_messages(FakeRequest(query={"chat_key": CHAT_KEY}))

    assert data["total"] == 1
    message = data["messages"][0]
    assert message["content"] == "看看这张\n还有这段"
    assert message["atts"] == [{"isImage": True, "name": "image", "data": IMAGE_URL}]


async def test_session_messages_keeps_plain_text_content():
    """纯文本消息原样返回，不带附件字段。"""
    main, manager = make_manager()
    await main.sdk.storage.aset(CONV_PREFIX + CHAT_KEY, {"contexts": [{"role": "assistant", "content": "好的"}]})

    data = await manager.session_messages(FakeRequest(query={"chat_key": CHAT_KEY}))

    assert data["messages"] == [{"role": "assistant", "content": "好的"}]
