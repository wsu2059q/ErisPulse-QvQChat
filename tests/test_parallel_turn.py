"""任务运行中来新消息：并行支线（两条回复、不取消旧任务）+ 回复不被硬打断吞掉 + 会话写入串行化。"""
import asyncio

from QvQChat import texts
from QvQChat.Main import Main
from QvQChat.chat.recovery import INFLIGHT_KEY_PREFIX
from QvQChat.conversation.service import ConversationService
from QvQChat.dashboard.live import LiveRegistry
from fakes import FakeChatEvent, FakeMain, FakeStorage
from test_aggregate import make_main

KEY = "onebot11:private:u1"


def _result(text):
    return type("R", (), {"text": text, "usage": {}, "tool_trace": [], "rounds": []})()


async def _always_demote(chat_key, old_live, new_text):
    return "demote", "independent", ""


async def _wait_until(cond, timeout: float = 3.0) -> None:
    deadline = asyncio.get_running_loop().time() + timeout
    while not cond():
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError("condition not met in time")
        await asyncio.sleep(0.02)


async def test_new_message_answered_while_long_task_keeps_running():
    main = make_main(aggregate_window=0.01)
    main.live_registry = LiveRegistry()
    main.cfg.interrupt_mode = "auto"
    main.cfg.interrupt_say_mode = "plain"
    release = asyncio.Event()
    calls = []

    class Runner:
        async def run(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                await release.wait()  # 长任务卡在工具轮
                return _result("长任务的结果")
            return _result("先回你这条")

    main.runner = Runner()
    main._auto_interrupt_decide = _always_demote
    ev_a = FakeChatEvent(text="帮我整理一份长报告", group=False)
    task_a = asyncio.ensure_future(Main._on_message(main, ev_a))
    await asyncio.sleep(0.15)
    assert len(calls) == 1 and main._lock_for(KEY).locked()
    live_a = main.live_registry.get(KEY)
    assert live_a is not None and live_a.status == "running"
    cancelled = []
    orig_cancel = live_a.cancel
    live_a.cancel = lambda: (cancelled.append(True), orig_cancel())

    ev_b = FakeChatEvent(text="顺便问下今天几号", group=False)
    await Main._on_message(main, ev_b)
    await asyncio.sleep(0.25)
# 新消息在长任务仍运行时得到回答：旧任务没被取消、没有重起子智能体
    assert len(calls) == 2 and not release.is_set()
    assert not cancelled and live_a.status == "running"
    assert not [k for k in main.sdk.storage._data if ":demote:" in k]
    answered = [content for _, content in ev_b.replies]
    assert "先回你这条" in answered
    assert answered.count(texts.t("interrupt_auto_demote")) == 1  # 让路回执恰好一条
    assert ev_a.replies == []
# 支线提示只进请求、不落库；主线仍持有悬空标记，支线没有覆盖它
    note_head = texts.t("side_turn_note", task="@T@").split("@T@")[0]
    assert any(note_head in str(m.get("content")) and "帮我整理一份长报告" in str(m.get("content"))
               for m in calls[1]["messages"])
    assert all(note_head not in str(m.get("content")) for m in calls[0]["messages"])
    assert main.sdk.storage.get(INFLIGHT_KEY_PREFIX + KEY)
    ctx = await main.sessions.get_contexts(KEY)
    assert [m["content"] for m in ctx][-2:] == ["顺便问下今天几号", "先回你这条"]

    release.set()
    await asyncio.wait_for(_wait_until(lambda: live_a.status == "done"), 3)
    ctx = await main.sessions.get_contexts(KEY)
# 按真实时间顺序落库：问A、问B、答B、答A——两条回复都在
    assert [m["content"] for m in ctx][-4:] == [
        "帮我整理一份长报告", "顺便问下今天几号", "先回你这条", "长任务的结果",
    ]
    assert "长任务的结果" in [content for _, content in ev_a.replies]
    assert live_a.status == "done" and main.live_registry.get(KEY) is live_a
    assert main.sdk.storage.get(INFLIGHT_KEY_PREFIX + KEY) is None


async def test_live_conflict_demote_returns_side_without_cancel():
    main = make_main(aggregate_window=0.01)
    main.cfg.interrupt_mode = "auto"
    main.cfg.interrupt_say_mode = "off"
    main.live_registry = LiveRegistry()
    live = main.live_registry.start(KEY)
    live.task = asyncio.ensure_future(asyncio.sleep(30))
    live.text = "做到一半的进度"
    main._auto_interrupt_decide = _always_demote
    try:
        flow = await Main._live_conflict(main, KEY, FakeChatEvent(text="帮我查下充值方式", group=False),
                                         [{"text": "帮我查下充值方式", "images": []}])
        assert flow == "side"
        assert live.status == "running" and not live.task.done()
    finally:
        live.task.cancel()


async def test_interrupt_during_generation_does_not_arm_send_interrupt():
    main = make_main(aggregate_window=0.01)
    main.cfg.humanize_interrupt_signals = ["mention", "reply", "burst", "urge"]
    main.delivery.begin_budget(KEY, 30.0)  # 长任务生成期
    ev = FakeChatEvent(text="在吗", at=True, group_id="1", user_id="u9")
    await Main._maybe_interrupt(main, ev, KEY, "在吗")
    assert KEY not in main.delivery._interrupted


async def test_interrupt_while_sending_arms_flag():
    main = make_main(aggregate_window=0.01)
    main.cfg.humanize_interrupt_signals = ["mention", "reply", "burst", "urge"]
    main.delivery._sending_now.add(KEY)  # 上一条回复正在发送
    ev = FakeChatEvent(text="等等", at=True, group_id="1", user_id="u9")
    await Main._maybe_interrupt(main, ev, KEY, "等等")
    assert KEY in main.delivery._interrupted


async def test_stale_interrupt_flag_never_suppresses_a_reply():
    main = make_main(aggregate_window=0.01)
    main.delivery._interrupted.add(KEY)  # 生成期/防抖期留下的残留标记
    ev = FakeChatEvent(text="在吗", group=False)
    await main.delivery._send_split(ev, "这是正经回复", quote=True)
    assert [content for _, content in ev.replies] == ["这是正经回复"]
    assert KEY not in main.delivery._interrupted


async def test_concurrent_session_writes_do_not_lose_entries():
    class SlowStorage(FakeStorage):
        async def aget(self, key, default=None):
            await asyncio.sleep(0.01)
            return await super().aget(key, default)

        async def aset(self, key, value):
            await asyncio.sleep(0.01)
            return await super().aset(key, value)

    main = FakeMain()
    main.sdk.storage = SlowStorage()
    svc = ConversationService(main)
    expected = [f"第{i}条" for i in range(6)]
    await asyncio.gather(*(svc.append(KEY, "assistant", text) for text in expected))
    await asyncio.gather(*(svc.set_name(KEY, f"名{i}") for i in range(3)), svc.append(KEY, "user", "再来一条"))
    ctx = await svc.get_contexts(KEY)
    assert sorted(m["content"] for m in ctx) == sorted(expected + ["再来一条"])
