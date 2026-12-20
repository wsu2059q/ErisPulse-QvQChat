from __future__ import annotations

import asyncio

import pytest

from QvQChat.core import constants
from QvQChat.core.errors import InteractionError
from QvQChat.core.events import RunEventLog
from QvQChat.core.interaction import (
    INTERACTION_ANSWERED,
    INTERACTION_CANCELLED,
    INTERACTION_TIMEOUT,
    INTERACTION_UNANSWERED,
    InteractionBroker,
    InteractionKind,
    InteractionReply,
    InteractionRequest,
    PendingInteraction,
)
from QvQChat.core.run import Run, RunManager, RunRequest, RunState


class Recorder:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str]] = []

    def warning(self, message: str) -> None:
        self.lines.append(("warning", message))

    def debug(self, message: str) -> None:
        self.lines.append(("debug", message))


class Harness:
    def __init__(self, recorder: Recorder | None = None) -> None:
        self.events = RunEventLog()
        self.runs = RunManager(events=self.events)
        self.broker = InteractionBroker(runs=self.runs, events=self.events, logger=recorder)

    async def running(self, **request: object) -> Run:
        data: dict[str, object] = {"origin": "chat", "chat_key": "c1", "user_id": "u1"}
        data.update(request)
        run = await self.runs.create(RunRequest(**data))  # type: ignore[arg-type]
        await self.runs.move(run, RunState.RUNNING)
        return run

    def outcomes(self, run: Run) -> list[tuple[str, str]]:
        resolved = [event for event in self.events.events(run.id) if event.type == "run.interaction.resolved"]
        return [(event.data["interaction_id"], event.data["outcome"]) for event in resolved]


def confirm(prompt: str = "执行吗？", timeout: float | None = 5.0) -> InteractionRequest:
    return InteractionRequest(kind=InteractionKind.CONFIRM, prompt=prompt, timeout=timeout)


def choice(prompt: str = "选一个", timeout: float | None = 5.0) -> InteractionRequest:
    return InteractionRequest(
        kind=InteractionKind.CHOICE, prompt=prompt, choices=("红", "绿", "蓝"), timeout=timeout
    )


def test_request_accepts_text_by_kind() -> None:
    text = InteractionRequest(kind=InteractionKind.INPUT, prompt="叫什么")
    yes_no = confirm()
    options = choice()
    form = InteractionRequest(kind=InteractionKind.FORM, prompt="登记", fields=("名字", "电话"))

    assert text.accepts("  张三 ") and not text.accepts("   ")
    assert yes_no.accepts(" 是 ") and yes_no.accepts("NO") and yes_no.accepts("取消")
    assert not yes_no.accepts("也许") and not yes_no.accepts("")
    assert options.accepts("2") and options.accepts(" 蓝 ") and not options.accepts("4") and not options.accepts("紫")
    assert not form.accepts("任何文字")
    with pytest.raises(ValueError):
        InteractionKind("maybe")


def test_request_choice_index_and_dict() -> None:
    options = choice()

    assert options.choice_index("1") == 0
    assert options.choice_index("红") == 0
    assert options.choice_index(" 蓝 ") == 2
    assert options.choice_index("") is None
    assert options.to_dict() == {
        "kind": "choice", "prompt": "选一个", "choices": ["红", "绿", "蓝"], "fields": [], "timeout": 5.0
    }
    assert confirm().timeout == 5.0
    free_text = InteractionRequest(kind=InteractionKind.INPUT, prompt="p")
    assert free_text.timeout == constants.INTERACTION_DEFAULT_TIMEOUT_SECS


async def test_run_without_an_answerer_gets_no_answer_and_keeps_running() -> None:
    h = Harness()
    run = await h.running()

    assert await h.broker.ask(run, confirm()) is None

    assert run.state is RunState.RUNNING and h.broker.pending(run.id) is None
    assert h.outcomes(run) == []


async def test_answerer_resolves_the_request_and_run_goes_waiting_then_running() -> None:
    h = Harness()
    seen: list[tuple[RunState, str, float]] = []

    async def answerer(run: Run, request: InteractionRequest) -> InteractionReply:
        seen.append((run.state, h.broker.pending(run.id).request.kind.value, h.broker.pending(run.id).since))  # type: ignore[union-attr]
        await asyncio.sleep(0)
        return InteractionReply(confirmed=True, text="是", user_id="u1")

    run = await h.running()
    h.broker.enable(run.id, answerer)

    reply = await h.broker.ask(run, confirm(prompt="删库吗？"))

    assert reply is not None and reply.confirmed is True and reply.text == "是"
    assert seen[0][0] is RunState.WAITING and seen[0][1] == "confirm"
    assert run.state is RunState.RUNNING and h.broker.pending(run.id) is None
    requested = [event for event in h.events.events(run.id) if event.type == "run.interaction"]
    assert requested[0].data["prompt"] == "删库吗？" and requested[0].data["kind"] == "confirm"
    interaction_id = requested[0].data["interaction_id"]
    assert h.outcomes(run) == [(interaction_id, INTERACTION_ANSWERED)]


async def test_passive_channel_is_answered_through_resolve() -> None:
    h = Harness()
    run = await h.running()
    h.broker.enable(run.id)

    async def answer_later() -> None:
        for _ in range(5):
            await asyncio.sleep(0)
        assert h.broker.resolve(run.id, InteractionReply(choice=1, text="2", user_id="u1")) is True

    later = asyncio.ensure_future(answer_later())
    reply = await h.broker.ask(run, choice())
    await later

    assert reply is not None and reply.choice == 1
    assert run.state is RunState.RUNNING


async def test_timeout_returns_none_and_run_resumes() -> None:
    h = Harness()
    run = await h.running()
    h.broker.enable(run.id)

    assert await h.broker.ask(run, confirm(timeout=0.02)) is None

    assert run.state is RunState.RUNNING
    assert [outcome for _, outcome in h.outcomes(run)] == [INTERACTION_TIMEOUT]
    assert h.broker.resolve(run.id, InteractionReply(confirmed=True)) is False


async def test_hanging_answerer_is_cancelled_on_timeout() -> None:
    h = Harness()
    finished = asyncio.Event()

    async def never(run: Run, request: InteractionRequest) -> InteractionReply:
        try:
            await asyncio.sleep(100)
        except asyncio.CancelledError:
            finished.set()
            raise
        return InteractionReply(confirmed=True)

    run = await h.running()
    h.broker.enable(run.id, never)

    assert await h.broker.ask(run, confirm(timeout=0.02)) is None

    await asyncio.wait_for(finished.wait(), 1)


async def test_failing_answerer_means_no_answer_without_waiting() -> None:
    recorder = Recorder()
    h = Harness(recorder)
    calls: list[str] = []

    async def broken(run: Run, request: InteractionRequest) -> InteractionReply:
        calls.append("called")
        raise RuntimeError("adapter send failed")

    run = await h.running()
    h.broker.enable(run.id, broken)

    assert await h.broker.ask(run, confirm(timeout=30)) is None

    assert calls == ["called"]
    assert [outcome for _, outcome in h.outcomes(run)] == [INTERACTION_UNANSWERED]
    assert recorder.lines == [("warning", f"interaction {run.id}:1 answerer failed: RuntimeError: adapter send failed")]


async def test_answerer_returning_none_is_unanswered() -> None:
    h = Harness()

    async def nothing(run: Run, request: InteractionRequest) -> None:
        return None

    run = await h.running()
    h.broker.enable(run.id, nothing)

    assert await h.broker.ask(run, confirm(timeout=30)) is None
    assert [outcome for _, outcome in h.outcomes(run)] == [INTERACTION_UNANSWERED]


async def test_cancel_releases_the_waiter() -> None:
    h = Harness()
    run = await h.running()
    h.broker.enable(run.id)

    async def cancel_later() -> None:
        for _ in range(3):
            await asyncio.sleep(0)
        assert h.broker.cancel(run.id, "unload") is True

    later = asyncio.ensure_future(cancel_later())
    assert await h.broker.ask(run, confirm(timeout=30)) is None
    await later

    assert run.state is RunState.RUNNING
    assert [outcome for _, outcome in h.outcomes(run)] == [INTERACTION_CANCELLED]
    assert h.broker.cancel(run.id) is False


async def test_cancelling_the_waiting_task_keeps_the_run_waiting() -> None:
    h = Harness()
    run = await h.running()
    h.broker.enable(run.id)
    task = asyncio.ensure_future(h.broker.ask(run, confirm(timeout=30)))
    for _ in range(3):
        await asyncio.sleep(0)
    assert run.state is RunState.WAITING

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert run.state is RunState.WAITING
    assert h.broker.pending(run.id) is None
    assert [outcome for _, outcome in h.outcomes(run)] == [INTERACTION_CANCELLED]


async def test_one_pending_request_per_run() -> None:
    h = Harness()
    run = await h.running()
    h.broker.enable(run.id)
    first = asyncio.ensure_future(h.broker.ask(run, confirm(timeout=30)))
    for _ in range(3):
        await asyncio.sleep(0)

    with pytest.raises(InteractionError, match="already has a pending interaction"):
        await h.broker.ask(run, confirm())

    h.broker.cancel(run.id)
    await first


async def test_pending_for_filters_by_chat_user_and_text() -> None:
    h = Harness()
    alice = await h.running(chat_key="c1", user_id="alice")
    bob = await h.running(chat_key="c1", user_id="bob")
    other = await h.running(chat_key="c2", user_id="alice")
    tasks: dict[str, asyncio.Task[InteractionReply | None]] = {}
    for run in (alice, bob, other):
        h.broker.enable(run.id)
        tasks[run.id] = asyncio.ensure_future(h.broker.ask(run, confirm(timeout=30)))
    for _ in range(3):
        await asyncio.sleep(0)

    assert h.broker.is_enabled(alice.id) and not h.broker.is_enabled("unknown")
    assert [item.run_id for item in h.broker.pending_for("c1", "是")] == [alice.id, bob.id]
    assert [item.run_id for item in h.broker.pending_for("c1", "是", user_id="bob")] == [bob.id]
    assert h.broker.pending_for("c1", "也许") == ()
    assert [item.run_id for item in h.broker.pending_for("c2")] == [other.id]
    pending = h.broker.pending(alice.id)
    assert isinstance(pending, PendingInteraction) and pending.id == f"{alice.id}:1"
    assert pending.request.kind is InteractionKind.CONFIRM

    h.broker.disable(bob.id)

    assert h.broker.pending(bob.id) is None and not h.broker.is_enabled(bob.id)
    assert h.broker.resolve(bob.id, InteractionReply(confirmed=True)) is False
    assert await tasks[bob.id] is None
    assert bob.state is RunState.RUNNING
    assert [outcome for _, outcome in h.outcomes(bob)] == [INTERACTION_CANCELLED]

    for run in (alice, other):
        h.broker.disable(run.id)
    await asyncio.gather(*tasks.values())
