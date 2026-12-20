"""入口路径特征测试
钉住五种入口传给智能体循环的参数契约、对外事件载荷，以及取消与超时后的落库行为。
"""

import asyncio

from fakes import FakeChatEvent, FakeMain, make_ctx
from QvQChat.agent.runner import AgentResult
from QvQChat.chat.recovery import INFLIGHT_KEY_PREFIX
from QvQChat.Main import Main
from QvQChat.runtime.live import LiveRegistry
from QvQChat.shared import texts
from QvQChat.tools_builtin import agent as agent_tool
from test_aggregate import make_main

KEY = "onebot11:private:u1"
STREAM_CALLBACKS = ("on_delta", "on_reset", "on_tool_event", "on_reasoning")


def _result(text: str) -> AgentResult:
    return AgentResult(text=text, tool_trace=[], rounds=[], usage={}, model="test:model")


async def _until(predicate, timeout: float = 3.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not predicate():
        if loop.time() > deadline:
            raise AssertionError("condition not met in time")
        await asyncio.sleep(0.01)


async def _settle(main) -> None:
    """等待回合收尾（悬空标记清除）与后台事件发射完成。"""
    await _until(lambda: main.sdk.storage.get(INFLIGHT_KEY_PREFIX + KEY) is None)
    for _ in range(5):
        await asyncio.sleep(0)


async def _chat_turn(main, text: str = "你好") -> FakeChatEvent:
    event = FakeChatEvent(text=text, group=False)
    await Main._on_message(main, event)
    await _until(lambda: main.captured)
    await _settle(main)
    return event


async def _start_blocking_turn(main, runner) -> tuple:
    """用一个卡住的运行器起一个回合，返回 (回合任务, 事件, 实况流, 已发布事件名列表)。"""
    started = asyncio.Event()

    async def run(**kwargs):
        delta = kwargs["on_delta"]("写了一半")
        if asyncio.iscoroutine(delta):
            await delta
        started.set()
        await asyncio.sleep(30)
        return _result("不该到这里")

    runner.run = run
    main.runner = runner
    event = FakeChatEvent(text="写点东西", group=False)
    task = asyncio.ensure_future(Main._on_message(main, event))
    await asyncio.wait_for(started.wait(), 3)
    live = main.live_registry.get(KEY)
    published: list[str] = []
    publish = live.publish
    live.publish = lambda name, data=None: (published.append(name), publish(name, data))
    return task, event, live, published


async def _assistant_texts(main) -> list[str]:
    return [m["content"] for m in await main.sessions.get_contexts(KEY) if m.get("role") == "assistant"]


# ---- 对话回合 ----


async def test_chat_turn_passes_event_bound_context_to_runner():
    main = make_main(aggregate_window=0.01)
    main.live_registry = LiveRegistry()

    await _chat_turn(main)

    (call,) = main.captured
    ctx = call["ctx"]
    assert ctx.chat_key == KEY and ctx.origin == "chat"
    assert ctx.event is not None and callable(ctx.confirmer)
    assert call["messages"][-1]["role"] == "user" and "你好" in str(call["messages"][-1]["content"])
    assert isinstance(call["system"], str) and call["system"]
    assert all(callable(call[name]) for name in STREAM_CALLBACKS)
    assert callable(call["on_tool_round"]) and callable(call["on_intermediate"])
    assert call["priority"] == 0


async def test_chat_turn_emits_message_and_replied_events():
    main = make_main(aggregate_window=0.01)
    main.live_registry = LiveRegistry()

    await _chat_turn(main)

    events = {name: data for name, data in main.sdk.lifecycle.emitted}
    assert set(events["qvq.message"]) >= {
        "chat_key",
        "platform",
        "sender_id",
        "sender_name",
        "text",
        "is_group",
        "merged",
    }
    assert events["qvq.message"]["chat_key"] == KEY
    assert events["qvq.message"]["text"] == "你好"
    assert events["qvq.message"]["is_group"] is False
    assert events["qvq.replied"] == {"chat_key": KEY, "reply": "收到", "tools": 0}


async def test_chat_turn_cancel_saves_partial_reply_once():
    main = make_main(aggregate_window=0.01)
    main.live_registry = LiveRegistry()
    task, _event, live, published = await _start_blocking_turn(main, type("Runner", (), {})())

    live.cancel()
    await _until(lambda: live.status == "done")
    await asyncio.gather(task, return_exceptions=True)
    await _settle(main)

    assert await _assistant_texts(main) == ["写了一半"]
    assert published.count("end") == 1


async def test_chat_turn_timeout_saves_partial_reply_once_and_notifies():
    main = make_main(aggregate_window=0.01)
    main.live_registry = LiveRegistry()
    main.cfg.turn_timeout = 0.05
    task, event, live, published = await _start_blocking_turn(main, type("Runner", (), {})())

    await _until(lambda: live.status == "done")
    await asyncio.gather(task, return_exceptions=True)
    await _settle(main)

    assert await _assistant_texts(main) == ["写了一半"]
    assert published.count("end") == 1
    assert [content for _, content in event.replies] == [texts.t("run_timeout", seconds=0)]


# ---- 合成上下文：run_prompt ----


async def test_run_prompt_uses_detached_context():
    main = make_main(aggregate_window=0.01)

    assert await Main.run_prompt(main, KEY, "定时任务提示", origin="task", send=False) == "收到"

    (call,) = main.captured
    ctx = call["ctx"]
    assert ctx.chat_key == KEY and ctx.origin == "task"
    assert ctx.event is None and ctx.confirmer is None
    assert call["messages"][-1]["content"] == "定时任务提示"
    assert not any(name in call for name in STREAM_CALLBACKS)
    assert main.sdk.storage.get(INFLIGHT_KEY_PREFIX + KEY) is None


async def test_run_prompt_priority_follows_origin():
    main = make_main(aggregate_window=0.01)

    for origin, expected in (("plugin", 6), ("proactive", 6), ("trigger", 0), ("rpc", 8), ("task", 8)):
        await Main.run_prompt(main, KEY, f"提示-{origin}", origin=origin, send=False)
        assert main.captured[-1]["priority"] == expected, origin
        assert main.captured[-1]["ctx"].origin == origin


async def test_run_prompt_does_not_persist_unless_asked():
    main = make_main(aggregate_window=0.01)

    await Main.run_prompt(main, KEY, "不落库", send=False)
    assert await main.sessions.get_contexts(KEY) == []

    await Main.run_prompt(main, KEY, "落库", send=False, persist=True)
    assert [m["role"] for m in await main.sessions.get_contexts(KEY)] == ["user", "assistant"]


# ---- 控制台对话 ----


async def test_dashboard_chat_uses_console_context_and_persists():
    main = make_main(aggregate_window=0.01)
    seen: list[str] = []

    def on_delta(piece: str) -> None:
        seen.append(piece)

    assert await Main.run_dashboard_chat(main, KEY, "控制台消息", on_delta=on_delta) == "收到"

    (call,) = main.captured
    ctx = call["ctx"]
    assert ctx.chat_key == KEY and ctx.origin == "dashboard" and ctx.user_id == "dashboard"
    assert ctx.event is None and ctx.confirmer is None
    assert call["messages"][-1]["content"] == "控制台消息"
    assert call["on_delta"] is on_delta
    assert call["on_reset"] is None and call["on_tool_event"] is None
    assert [m["role"] for m in await main.sessions.get_contexts(KEY)] == ["user", "assistant"]


# ---- 子智能体 ----

_SPY_INSTANCES: list = []


class _SpyRunner:
    def __init__(self, pool, registry, config):
        self.config = config
        self.calls: list[dict] = []
        _SPY_INSTANCES.append(self)

    async def run(self, **kwargs):
        self.calls.append(kwargs)
        return _result("子任务结果")


async def _spawn(background: bool) -> tuple:
    real = agent_tool.AgentRunner
    agent_tool.AgentRunner = _SpyRunner
    _SPY_INSTANCES.clear()
    try:
        main = FakeMain()
        ctx = make_ctx(main, chat_key=KEY, platform="onebot11", detail_type="private", target_id="u1", user_id="u1")
        ctx.confirmer = lambda *_args: None
        await agent_tool.spawn_agent(ctx, task="查资料", tools=["web_search"], max_rounds=3, background=background)
        await asyncio.gather(*main.spawned)
        (runner,) = [item for item in _SPY_INSTANCES if item.calls]
        (call,) = runner.calls
        return runner, call
    finally:
        agent_tool.AgentRunner = real


async def test_spawn_agent_foreground_child_contract():
    runner, call = await _spawn(background=False)

    child = call["ctx"]
    assert child.chat_key.startswith("sub:" + KEY + ":")
    assert child.parent_chat_key == KEY
    assert child.confirmer is not None
    assert runner.config.max_tool_rounds == 3
    assert call["messages"] == []
    assert "查资料" in call["system"]
    assert call["persona_tools"] == ["web_search"]
    assert call["priority"] == 6


async def test_spawn_agent_background_child_has_no_confirm_channel():
    _runner, call = await _spawn(background=True)

    assert call["ctx"].confirmer is None
    assert call["ctx"].parent_chat_key == KEY
