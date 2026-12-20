"""群人格回应与请求能力范围。"""

from unittest.mock import AsyncMock

from fakes import FakeRequestEvent, make_ctx
from test_notice_guard import make_main, _join_event
from QvQChat.Main import Main
from QvQChat.engine.base import ChatResponse
from QvQChat.agent.tools import Tool
from QvQChat.tools_builtin import erispulse


async def test_self_join_uses_ai_group_voice_without_admin_private_history():
    main = make_main(group_greeting_mode="ai", admins=["10001"])
    await main.sessions.append("onebot11:private:10001", "user", "PRIVATE_ADMIN_SENTINEL")
    captured = []

    async def dispatch(spec, request, **kwargs):
        captured.append(request)
        return ChatResponse(content="大家好呀，之后有事直接叫我就行。", model="test:model", usage={})

    main.pool.dispatch = dispatch
    sent = []
    main.delivery.send_segments = AsyncMock(side_effect=lambda *args, **kwargs: sent.append(args))
    event = _join_event(user_id="bot")
    entry = {"platform": "onebot11", "group_id": "1", "self_id": "bot"}
    await Main._report_self_join(main, event, "onebot11:group:1", entry)
    assert captured and "PRIVATE_ADMIN_SENTINEL" not in str(captured[0].messages)
    assert captured[0].tools is None
    group = [row for row in sent if row[1] == "group"]
    assert group[0][3] == [(0.0, "大家好呀，之后有事直接叫我就行。")]
    assert entry["greeting_status"] == "attempted"


async def test_new_member_greeting_can_run_without_general_notice_listening():
    import asyncio
    main = make_main(group_greeting_mode="ai", welcome_members=True, notice_listen=False)
    main.pool.dispatch = AsyncMock(return_value=ChatResponse(content="欢迎来聊聊！", model="test:model", usage={}))
    main.delivery.send_segments = AsyncMock()
    event = _join_event(user_id="new-user", target_id="new-user")
    entry = {"platform": "onebot11", "group_id": "1", "user_id": "new-user", "user_name": "小新"}
    tasks = []
    def spawn(coro):
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task
    main.spawn = spawn
    await main._maybe_wake_on_notice(event, "onebot11:group:1", entry)
    await asyncio.gather(*tasks)
    main.pool.dispatch.assert_called_once()
    assert any(call.args[1] == "group" for call in main.delivery.send_segments.call_args_list)


async def test_greeting_off_sends_no_group_message_or_model_call():
    main = make_main(group_greeting_mode="off", admins=["10001"])
    model = AsyncMock()
    main.pool.dispatch = model
    main.delivery.send_segments = AsyncMock()
    await Main._report_self_join(main, _join_event(user_id="bot"), "onebot11:group:1", {"platform": "onebot11", "group_id": "1"})
    model.assert_not_called()
    assert all(call.args[1] == "private" for call in main.delivery.send_segments.call_args_list)


async def test_greeting_status_is_persisted_to_inbox():
    main = make_main(group_greeting_mode="plain", admins=["10001"])
    for name in ("_inbox_add", "_inbox_load", "_inbox_save", "_inbox_alias_keys", "_inbox_index_accounts",
                 "_inbox_index_sync", "_event_summary", "_event_raw_text"):
        setattr(main, name, getattr(Main, name).__get__(main))
    main.delivery.send_segments = AsyncMock()
    event = _join_event(user_id="new-user", target_id="new-user")
    chat_key = "onebot11:group:1"
    entry = await main._inbox_add(event, "notice", chat_key)
    await Main._greet_group(main, chat_key, entry, "member_join", "新人")
    stored = await main._inbox_load(entry["account"])
    assert next(item for item in stored if item["id"] == entry["id"])["greeting_status"] == "attempted"


async def test_tool_scope_blocks_unrelated_registered_tools():
    main = make_main()
    called = AsyncMock(return_value="unexpected")
    main.registry.register(Tool(name="unrelated", description="", parameters={}, handler=called))
    ctx = make_ctx(main)
    ctx.allowed_tools = frozenset({"handle_request"})
    result = await main.registry.invoke("unrelated", {}, ctx)
    assert "unrelated" in result
    called.assert_not_called()


async def test_request_scope_rejects_another_request_before_dsl_call():
    main = make_main()
    main.sdk.adapter.add("onebot11", None)
    adapter = main.sdk.adapter.get("onebot11")
    adapter.Request = AsyncMock()
    ctx = make_ctx(main)
    ctx.request_scope = {"platform": "onebot11", "request_id": "allowed", "account": ""}
    result = await erispulse.handle_request(ctx, "onebot11", "other")
    assert "scope" in result
    adapter.Request.assert_not_called()
