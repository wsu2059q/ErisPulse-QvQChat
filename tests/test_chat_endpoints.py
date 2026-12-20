from QvQChat.dashboard.manager import DashboardManager

from fakes import FakeMain


class _ChatRequest:
    def __init__(self, body):
        self._body = body

    async def json(self):
        return self._body


def make_manager():
    main = FakeMain()
    return main, DashboardManager(main)


async def test_chat_post_rejects_when_busy():
    """回归：SSE 回退路径盲 POST /chat 不得与服务端运行中的任务双跑。"""

    main, manager = make_manager()
    manager._live.start("dashboard:private:web")
    resp = await manager.chat_post(_ChatRequest({"text": "hi", "session": "dashboard:private:web"}))
    assert resp == ({"error": "session busy"}, 409)


async def test_chat_post_allows_when_idle():
    calls = []

    class _Main(FakeMain):
        async def run_dashboard_chat(self, session, text, **kw):
            calls.append((session, text))
            return "ok"

    main = _Main()
    manager = DashboardManager(main)
    resp = await manager.chat_post(_ChatRequest({"text": "hi", "session": "dashboard:private:web"}))
    assert resp == {"reply": "ok", "session": "dashboard:private:web"}
    assert calls == [("dashboard:private:web", "hi")]


async def test_session_rename_and_regenerate():
    """F2：改名走 set_name；重新生成弹出末轮交换并返回 user 文本。"""
    main, manager = make_manager()
    key = "dashboard:private:web"
    await main.sessions.append_user(key, "原始问题")
    await main.sessions.append(key, "assistant", "原回答")

    resp = await manager.session_rename(_ChatRequest({"chat_key": key, "name": "新名字"}))
    assert resp["ok"] is True
    assert (await main.sessions.list_sessions())[0]["name"] == "新名字"

    resp = await manager.session_regenerate(_ChatRequest({"chat_key": key}))
    assert resp["ok"] is True
    assert resp["text"] == "原始问题"
    assert await main.sessions.get_contexts(key) == []


async def test_session_regenerate_requires_trailing_assistant():
    _, manager = make_manager()
    main = manager.main
    await main.sessions.append_user("dashboard:private:web", "只有用户消息")
    resp = await manager.session_regenerate(_ChatRequest({"chat_key": "dashboard:private:web"}))
    assert resp == ({"error": "nothing to regenerate"}, 409)


async def test_session_message_search_returns_indexed_hits():
    from types import SimpleNamespace

    main, manager = make_manager()
    key = "dashboard:private:web"
    await main.sessions.append_user(key, "第一句，关于预算")
    await main.sessions.append(key, "assistant", "回答与预算无关")
    await main.sessions.append_user(key, "最后再问预算")
    resp = await manager.session_messages_search(
        SimpleNamespace(query_params={"chat_key": key, "q": "预算"})
    )
    assert resp["total"] == 3
    assert [hit["index"] for hit in resp["hits"]] == [2, 1, 0]
    assert "预算" in resp["hits"][0]["snippet"]
    assert resp["hits"][0]["role"] == "user"

    empty = await manager.session_messages_search(
        SimpleNamespace(query_params={"chat_key": key, "q": "不存在"})
    )
    assert empty["hits"] == [] and empty["total"] == 0


async def test_session_messages_exposes_bot_sender_flag():
    from types import SimpleNamespace

    main, manager = make_manager()
    key = "onebot11:group:1"
    main._platform_bots = lambda platform: {"1325859446"}
    await main.sessions.append_user(
        key, "小eris(1325859446): 收到", sender_id="1325859446", sender_name="小eris"
    )
    await main.sessions.append_user(
        key, "其他机器人(id)[bot]: 在吗", sender_id="id", sender_name="其他机器人", sender_is_bot=True
    )
    resp = await manager.session_messages(SimpleNamespace(query_params={"chat_key": key}))
    assert resp["messages"][0]["sender_is_bot"] is True
    assert resp["messages"][1]["sender_is_bot"] is True
