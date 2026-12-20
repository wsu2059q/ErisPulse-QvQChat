"""生产运行接入：身份、内核管线、终态、关联与重启记录。"""

import asyncio
from types import SimpleNamespace

import pytest

from fakes import make_console_host, make_ctx
from QvQChat.core.events import RunEventLog
from QvQChat.core.hooks import HookDispatcher
from QvQChat.core.run import RunManager
from QvQChat.runtime.execution import ExecutionRuntime


async def test_execution_returns_original_result_and_records_terminal_state():
    main = make_console_host()
    execution = main.execution
    ctx = make_ctx(main)
    result = SimpleNamespace(text="ready", usage={"total_tokens": 7}, model="mock:model", tool_trace=[], rounds=[])

    async def work():
        assert execution.current().run.id == ctx.run_id
        return result

    assert await execution.execute(ctx, work, text="hello") is result
    assert execution.current() is None
    record = await execution.detail(ctx.run_id)
    assert record["run"]["state"] == "succeeded"
    assert record["run"]["root_id"] == ctx.run_id
    assert record["run"]["total_tokens"] == 7
    assert any(event["type"] == "run.stage" for event in record["events"])


async def test_context_and_model_observations_keep_source_metadata_without_raw_text():
    from QvQChat.engine.base import ChatRequest, ChatResponse
    main = make_console_host()
    ctx = make_ctx(main)
    await main.pool.save_provider({"id": "priced", "base_url": "https://example.invalid/v1", "api_key": "secret", "models": [{"id": "m", "cost": {"input": 2, "output": 3}}]})
    async def chat(base_url, api_key, request, on_delta=None, **kwargs):
        if on_delta is not None:
            await on_delta("hello")
        return ChatResponse(content="hello", usage={"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30})
    main.pool.engine = SimpleNamespace(chat=chat)
    prompt = "Do not include this raw prompt in observation metadata"
    async def work():
        prepared = await main.sessions.prepare(ctx.chat_key, prompt, persist=False)
        before = len(main.execution.events.events(ctx.run_id))
        await main.sessions.prepare(ctx.chat_key, prompt, persist=False, read_only=True)
        assert len(main.execution.events.events(ctx.run_id)) == before
        return await main.pool.chat(ChatRequest(messages=[{"role": "system", "content": prepared["system"]}, prepared["user_msg"]]), on_delta=lambda piece: None)
    await main.execution.execute(ctx, work)
    record = await main.execution.detail(ctx.run_id)
    row = record["run"]
    assert row["context"]["parts"] and row["context"]["user_tokens"] > 0
    assert prompt not in str(row["context"])
    assert row["model_calls"] == 1 and row["observed_tokens"] == 30
    assert row["priced_calls"] == 1 and row["estimated_cost"] == pytest.approx(0.00007)
    end = next(event for event in record["events"] if event["type"] == "model.call" and event["data"]["phase"] == "end")
    assert end["data"]["first_token_ms"] >= 0


async def test_execution_propagates_errors_and_records_failure():
    main = make_console_host()
    ctx = make_ctx(main)

    async def work():
        raise ValueError("invalid")

    with pytest.raises(ValueError, match="invalid"):
        await main.execution.execute(ctx, work)
    assert (await main.execution.detail(ctx.run_id))["run"]["state"] == "failed"
    assert main.execution.current() is None


async def test_execution_cancel_is_not_success():
    main = make_console_host()
    ctx = make_ctx(main)
    started = asyncio.Event()

    async def work():
        started.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(main.execution.execute(ctx, work))
    await started.wait()
    assert main.execution.cancel(ctx.run_id)
    with pytest.raises(asyncio.CancelledError):
        await task
    assert (await main.execution.detail(ctx.run_id))["run"]["state"] == "cancelled"
    assert main.execution.cancel(ctx.run_id) is False


async def test_child_and_followup_preserve_root_without_merging_runs():
    main = make_console_host()
    parent = make_ctx(main)
    child = make_ctx(main)
    child.chat_key = "sub:" + parent.chat_key
    child.parent_chat_key = parent.chat_key

    async def child_work():
        return SimpleNamespace(text="child")

    async def parent_work():
        await main.execution.execute(child, child_work)
        assert main.execution.current().run.id == parent.run_id
        return SimpleNamespace(text="parent")

    await main.execution.execute(parent, parent_work)
    child_record = (await main.execution.detail(child.run_id))["run"]
    assert child_record["parent_id"] == parent.run_id
    assert child_record["root_id"] == parent.run_id
    followup = make_ctx(main)
    followup.cause_run_id = child.run_id
    await main.execution.execute(followup, child_work)
    row = (await main.execution.detail(followup.run_id))["run"]
    assert row["cause_id"] == child.run_id
    assert row["root_id"] == parent.run_id
    assert not row["parent_id"]
    assert len(await main.execution.listing(root_id=parent.run_id)) == 3


async def test_shutdown_cancels_owned_runs_and_rejects_new_execution():
    from QvQChat.core.errors import QvQChatError
    main = make_console_host()
    ctx = make_ctx(main)
    started = asyncio.Event()

    async def work():
        started.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(main.execution.execute(ctx, work))
    await started.wait()
    await main.execution.shutdown()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert (await main.execution.detail(ctx.run_id))["run"]["state"] == "cancelled"
    with pytest.raises(QvQChatError):
        await main.execution.execute(ctx, work)


async def test_restart_preserves_history_and_interrupts_abandoned_runs():
    main = make_console_host()
    ctx = make_ctx(main)

    async def work():
        return SimpleNamespace(text="ready")

    await main.execution.execute(ctx, work)
    rows = await main.execution.listing()
    rows.append({"id": "abandoned", "state": "running", "created_at": 1, "root_id": "abandoned"})
    await main.sdk.storage.aset("QvQChat:runs:index", rows)
    events = RunEventLog()
    execution = ExecutionRuntime(main, RunManager(events=events), events, HookDispatcher())
    await execution.start()
    assert (await execution.detail(ctx.run_id))["run"]["state"] == "succeeded"
    assert (await execution.detail("abandoned"))["run"]["state"] == "interrupted"
    assert execution.stream_id != main.execution.stream_id


async def test_compaction_emits_a_flow_note_for_the_active_run():
    main = make_console_host()
    ctx = make_ctx(main)
    for index in range(8):
        await main.sessions.append(ctx.chat_key, "user", f"message {index}")

    async def work():
        await main.conversations.compactor.compact(ctx.chat_key, force=True, strategy="truncate", keep_recent=1)
        return SimpleNamespace(text="done")

    await main.execution.execute(ctx, work)
    events = (await main.execution.detail(ctx.run_id))["events"]
    notes = [event["data"] for event in events if event["type"] == "run.note"]
    assert any(note.get("kind") == "compaction" and note.get("actions") for note in notes)


async def test_nested_runner_reuses_entry_run_and_preserves_result(monkeypatch):
    from QvQChat.agent.runner import AgentResult, AgentRunner
    main = make_console_host()
    ctx = make_ctx(main)
    runner = AgentRunner(main.pool, main.registry, main.cfg)
    result = AgentResult(text="ready", usage={"total_tokens": 3})

    async def loop(**kwargs):
        return result

    monkeypatch.setattr(runner, "_execute", loop)

    async def entry():
        return await runner.run(system="test", messages=[], ctx=ctx)

    assert await main.execution.execute(ctx, entry) is result
    rows = await main.execution.listing()
    assert len(rows) == 1 and rows[0]["total_tokens"] == 3


async def test_dashboard_confirmation_uses_broker_and_can_be_answered():
    from QvQChat.core.interaction import InteractionReply
    main = make_console_host()
    ctx = make_ctx(main)
    ctx.origin = "dashboard"
    subscription = main.execution.events.subscribe(types=["run.interaction"])

    async def work():
        return await ctx.confirm("Proceed?", timeout=1)

    task = asyncio.create_task(main.execution.execute(ctx, work))
    event = await asyncio.wait_for(subscription.queue.get(), 1)
    assert event.run_id == ctx.run_id
    assert (await main.execution.listing())[0]["state"] == "waiting"
    assert main.execution.interactions.resolve(ctx.run_id, InteractionReply(confirmed=True))
    assert await task is True
    assert main.execution.interactions.pending(ctx.run_id) is None
    main.execution.events.unsubscribe(subscription)


async def test_replayed_pending_send_updates_the_original_run_delivery():
    from QvQChat.conversation.delivery import dispatch_text, pending_key
    from fakes import FakeSendChain

    main = make_console_host(send_retry=0, retry_delay=0)
    ctx = make_ctx(main)
    chat_key = "onebot11:private:u9"
    ctx.chat_key = chat_key
    ctx.platform = "onebot11"
    ctx.detail_type = "private"
    ctx.target_id = "u9"

    async def work():
        async def fail(name, content):
            raise RuntimeError("network timeout")

        await dispatch_text(main.sdk, main.cfg, fail, ["Text"], "queued reply", queue={
            "chat_key": chat_key, "platform": "onebot11", "detail_type": "private", "target_id": "u9",
        }, logger=main.logger)

    await main.execution.execute(ctx, work)
    pending = main.sdk.storage.get(pending_key(chat_key))
    assert pending[0]["run_id"] == ctx.run_id
    assert (await main.execution.detail(ctx.run_id))["run"]["delivery"] == "queued"
    main.sdk.adapter.add("onebot11", FakeSendChain(sends=("Text",)), sends=("Text",))
    assert await main.delivery.replay_pending(chat_key) is True
    assert (await main.execution.detail(ctx.run_id))["run"]["delivery"] == "sent"


async def test_tokens_and_reasoning_are_not_persisted_in_observation_events():
    main = make_console_host()
    ctx = make_ctx(main)

    async def work():
        await main.execution.emit("run.reasoning", ctx.run_id, {"text": "private reasoning"})
        await main.execution.emit("run.delta", ctx.run_id, {"text": "private output"})
        return SimpleNamespace(text="ready")

    await main.execution.execute(ctx, work)
    events = (await main.execution.detail(ctx.run_id))["events"]
    assert not any(event["type"] in {"run.reasoning", "run.delta"} for event in events)


async def test_handover_turn_records_a_linked_handover_branch(monkeypatch):
    from QvQChat.agent.runner import AgentResult, AgentRunner
    from QvQChat.chat.inbox_parts.handover import HandoverMixin

    main = make_console_host()
    parent = make_ctx(main)
    parent.chat_key = "test:group:1"
    parent.platform = "test"
    parent.detail_type = "group"
    parent.target_id = "1"
    runner = AgentRunner(main.pool, main.registry, main.cfg)

    async def loop(**kwargs):
        assert kwargs["ctx"].chat_key == "test:group:1"
        assert kwargs["ctx"].run_kind == "handover"
        return AgentResult(text="role reply", usage={"total_tokens": 5}, model="mock:model")

    monkeypatch.setattr(runner, "_execute", loop)

    async def body(event, chat_key, state, ctx, labeled, sender_id, origin, **kwargs):
        return await runner.run(system="role", messages=[{"role": "user", "content": labeled}], ctx=ctx, persona_tools=[])

    main._process_handover_body = body
    state = {"sub_key": "sub:handover:test:group:1:abcd1234"}

    async def work():
        await HandoverMixin._process_handover(main, None, parent.chat_key, state, parent, "hello role", "u1", "chat")
        assert main.execution.current().run.id == parent.run_id
        return SimpleNamespace(text="done", usage={}, model="", tool_trace=[], rounds=[])

    await main.execution.execute(parent, work, text="hello")
    rows = await main.execution.listing()
    parent_row = next(row for row in rows if row["id"] == parent.run_id)
    child = next(row for row in rows if row["parent_id"] == parent.run_id)
    assert child["kind"] == "handover" and child["origin"] == "handover"
    assert child["chat_key"] == state["sub_key"] and child["root_id"] == parent.run_id
    assert child["state"] == "succeeded" and child["total_tokens"] == 5
    assert parent_row["chat_key"] == parent.chat_key and parent_row["state"] == "succeeded"


async def test_auxiliary_call_records_its_own_run_and_model_usage():
    from QvQChat.engine.base import ChatRequest, ChatResponse

    main = make_console_host()
    await main.pool.save_provider({
        "id": "aux",
        "base_url": "https://example.invalid/v1",
        "api_key": "secret",
        "models": [{"id": "m"}],
    })

    async def chat(base_url, api_key, request, on_delta=None, **kwargs):
        return ChatResponse(content="ok", usage={"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6}, model="aux:m")

    main.pool.engine = SimpleNamespace(chat=chat)

    async def operation():
        return await main.pool.chat(ChatRequest(messages=[{"role": "user", "content": "ping"}]))

    result = await main.execution.run_auxiliary(operation, origin="dashboard", kind="translate", text="翻译测试")
    assert result.content == "ok"
    row = (await main.execution.listing())[0]
    assert row["origin"] == "dashboard" and row["kind"] == "translate"
    assert row["state"] == "succeeded"
    assert row["model_calls"] == 1 and row["observed_tokens"] == 6


async def test_organize_ask_creates_auxiliary_run():
    from QvQChat.dashboard.manager import DashboardManager
    from QvQChat.engine.base import ChatResponse

    main = make_console_host()

    class Pool:
        async def dispatch(self, spec, request):
            return ChatResponse(content="[]", model="mock:cheap")

    main.pool = Pool()
    manager = DashboardManager(main)
    raw = await manager._organize_ask()("system", "user")
    assert raw == "[]"
    rows = await main.execution.listing()
    assert any(row["kind"] == "organize" and row["state"] == "succeeded" for row in rows)


async def test_model_probe_creates_auxiliary_run():
    from QvQChat.dashboard.manager import DashboardManager
    from QvQChat.engine.base import ChatResponse

    main = make_console_host()

    async def fake_chat(request, **kwargs):
        return ChatResponse(content="pong", model="p:m")

    main.pool.chat = fake_chat
    manager = DashboardManager(main)

    class Request:
        async def json(self):
            return {"id": "p:m"}

    data = await manager.models_test(Request())
    assert data["ok"] is True
    rows = await main.execution.listing()
    assert any(row["kind"] == "model_probe" and row["state"] == "succeeded" for row in rows)


async def test_tool_events_expose_origin_and_duplicate_calls():
    from QvQChat.agent.runner import AgentRunner
    from QvQChat.agent.tools import Tool
    from QvQChat.engine.base import ToolCall

    main = make_console_host()
    ctx = make_ctx(main)
    calls = []

    async def handler(ctx, **kwargs):
        calls.append(dict(kwargs))
        return "sent ok"

    main.registry.register(
        Tool(
            name="eco_memes_send",
            description="send",
            parameters={"type": "object", "properties": {}, "required": []},
            handler=handler,
            origin="eco",
            dedupe_success=True,
        ),
        owner="qvq.eco",
    )
    runner = AgentRunner(main.pool, main.registry, main.cfg)

    async def work():
        memo: dict[str, str] = {}
        await runner._run_tool(ToolCall(call_id="c1", name="eco_memes_send", arguments={"name": "happy"}), ctx, [], call_memo=memo)
        await runner._run_tool(ToolCall(call_id="c2", name="eco_memes_send", arguments={"name": "happy"}), ctx, [], call_memo=memo)
        return SimpleNamespace(text="done")

    await main.execution.execute(ctx, work, text="send sticker")
    events = [
        event["data"]
        for event in (await main.execution.detail(ctx.run_id))["events"]
        if event["type"] == "run.tool"
    ]
    assert len(events) == 4
    assert len(calls) == 1
    assert events[0]["phase"] == "start" and events[0]["origin"] == "eco" and events[0]["owner"] == "qvq.eco"
    assert '"name"' in events[0]["arguments"]
    assert events[1]["phase"] == "end" and events[1]["ok"] is True and events[1]["output"] == "sent ok"
    assert events[2]["phase"] == "start" and events[2]["call_id"] == "c2"
    assert events[3]["duplicate"] is True and events[3]["ms"] == 0 and "duplicate call" in events[3]["output"]

async def test_index_compaction_keeps_inflight_row_from_other_runs(monkeypatch):
    """历史达到上限时，另一条运行触发索引回收不应把尚未落盘的占位行当成缺 id 的已结束行。"""
    from QvQChat.shared.constants import EXECUTION_HISTORY_MAX

    main = make_console_host()
    execution = main.execution
    ctx = make_ctx(main)
    for i in range(EXECUTION_HISTORY_MAX):
        execution._rows[f"old-{i}"] = {"id": f"old-{i}", "state": "succeeded", "created_at": float(i + 1)}

    original = execution._record
    triggered = False

    async def record_with_concurrent_compaction(run):
        nonlocal triggered
        row = execution._rows.get(run.id)
        if run.id == ctx.run_id and row is not None and "stages" not in row:
            triggered = True
            assert row.get("id") == run.id and row.get("state") == "queued"
            await execution._save_index()
        await original(run)

    monkeypatch.setattr(execution, "_record", record_with_concurrent_compaction)

    async def work():
        return SimpleNamespace(text="ok")

    result = await execution.execute(ctx, work, text="concurrent")
    assert triggered
    assert result.text == "ok"
    assert (await execution.detail(ctx.run_id))["run"]["state"] == "succeeded"
