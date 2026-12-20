from __future__ import annotations

import asyncio

import pytest

from QvQChat.core.errors import RunDepthError, RunStateError
from QvQChat.core.events import RunEventLog
from QvQChat.core.run import Run, RunManager, RunRequest, RunResult, RunState

ALLOWED = {
    RunState.QUEUED: {"running", "failed", "cancelled", "skipped"},
    RunState.RUNNING: {"waiting", "succeeded", "failed", "cancelled", "skipped"},
    RunState.WAITING: {"running", "succeeded", "failed", "cancelled", "skipped"},
    RunState.SUCCEEDED: set(),
    RunState.FAILED: set(),
    RunState.CANCELLED: set(),
    RunState.SKIPPED: set(),
}


def request(**overrides: object) -> RunRequest:
    base: dict[str, object] = {
        "origin": "chat",
        "chat_key": "onebot:group:1",
        "platform": "onebot",
        "detail_type": "group",
        "target_id": "1",
        "user_id": "u1",
        "text": "你好",
        "images": ("https://img",),
    }
    return RunRequest(**{**base, **overrides})  # type: ignore[arg-type]


def test_only_listed_transitions_are_allowed() -> None:
    for state, targets in ALLOWED.items():
        for target in RunState:
            run = Run(id="r", origin="chat", request=request())
            run.state = state
            if target.value in targets:
                run.transition(target)
            else:
                with pytest.raises(RunStateError, match=f"from {state.value} to {target.value}"):
                    run.transition(target)


async def end(manager: RunManager, run: Run, state: RunState = RunState.SUCCEEDED) -> Run:
    await manager.move(run, RunState.RUNNING)
    return await manager.finish(run, state)


def test_terminal_states_and_timestamps() -> None:
    run = Run(id="r", origin="chat", request=request(), created_at=5.0)
    assert not run.is_terminal and run.duration == 0.0

    run.transition(RunState.RUNNING, now=10.0)
    run.transition(RunState.WAITING, now=11.0)
    run.transition(RunState.RUNNING, now=12.0)

    assert run.started_at == 10.0
    run.transition(RunState.SUCCEEDED, now=15.0)
    assert run.finished_at == 15.0
    assert run.is_terminal and run.duration == 5.0


def test_snapshot_and_summary() -> None:
    run = Run(
        id="r1",
        origin="task",
        request=request(meta={"scene": "巡检"}),
        result=RunResult(tool_trace=[{"name": "x"}], usage={"total_tokens": 42}, model="m1"),
    )

    snapshot = run.snapshot()
    summary = run.summary()

    assert snapshot["id"] == "r1" and snapshot["chat_key"] == "onebot:group:1" and snapshot["meta"] == {"scene": "巡检"}
    assert snapshot["images"] == ["https://img"] and snapshot["state"] == "queued"
    assert "result" not in snapshot
    assert summary["tool_calls"] == 1 and summary["total_tokens"] == 42 and summary["model"] == "m1"
    assert summary["state"] == "queued" and summary["error"] == ""


async def test_manager_creates_runs_and_emits_created_event() -> None:
    events = RunEventLog()
    manager = RunManager(events=events, clock=lambda: 100.0)

    run = await manager.create(request())

    assert run.id == "186a0-0001"
    assert run.state is RunState.QUEUED and run.created_at == 100.0
    assert manager.get(run.id) is run and manager.all() == (run,)
    created = events.events(run.id)
    assert [event.type for event in created] == ["run.created"]
    assert created[0].data == {"origin": "chat", "chat_key": "onebot:group:1"}


async def test_manager_move_and_finish_record_state_events_and_history() -> None:
    events = RunEventLog()
    manager = RunManager(events=events, clock=lambda: 7.0)
    run = await manager.create(request())

    await manager.move(run, RunState.RUNNING)
    await manager.move(run, RunState.WAITING)
    finished = await manager.finish(run, RunState.FAILED, error="boom")

    assert finished is run and run.state is RunState.FAILED and run.error == "boom"
    assert run.finished_at == 7.0 and run.started_at == 7.0
    assert [(event.type, dict(event.data)) for event in events.events(run.id)] == [
        ("run.created", {"origin": "chat", "chat_key": "onebot:group:1"}),
        ("run.state", {"from": "queued", "to": "running"}),
        ("run.state", {"from": "running", "to": "waiting"}),
        ("run.state", {"from": "waiting", "to": "failed"}),
        ("run.finished", {"from": "waiting", "to": "failed", "error": "boom", "skip_reason": ""}),
    ]
    assert manager.history[0]["id"] == run.id and manager.history[0]["error"] == "boom"
    with pytest.raises(RunStateError):
        await manager.finish(run, RunState.SUCCEEDED)


async def test_manager_lists_active_and_latest_runs() -> None:
    manager = RunManager()
    first = await manager.create(request(chat_key="a:group:1"))
    second = await manager.create(request(chat_key="a:group:1"))
    third = await manager.create(request(chat_key="b:private:2"))
    await end(manager, first)

    assert manager.active() == (second, third)
    assert manager.active("a:group:1") == (second,)
    assert manager.latest("a:group:1") is second
    assert manager.latest("b:private:2") is third
    assert manager.latest("zzz") is None
    assert manager.all() == (first, second, third)


async def test_cancel_requests_task_cancellation() -> None:
    manager = RunManager()
    run = await manager.create(request())
    assert manager.cancel(run) is False

    task = asyncio.ensure_future(asyncio.sleep(10))
    run.task = task

    assert manager.cancel(run) is True
    with pytest.raises(asyncio.CancelledError):
        await task
    assert manager.cancel(run) is False


async def test_finished_runs_are_pruned_to_the_history_limit() -> None:
    manager = RunManager(history_max=2)
    runs = [await manager.create(request()) for _ in range(4)]
    for run in runs[:3]:
        await end(manager, run)

    assert manager.get(runs[0].id) is None
    assert manager.get(runs[1].id) is runs[1]
    assert manager.get(runs[3].id) is runs[3]
    assert len(manager.history) == 2


def test_manager_without_event_log_is_silent() -> None:
    assert RunManager().history == () and RunManager().all() == ()


async def test_create_with_parent_tracks_the_run_tree() -> None:
    manager = RunManager()
    parent = await manager.create(request(kind="chat"))
    child = await manager.create(request(origin="subagent", kind="subagent"), parent=parent)
    assert child.parent_id == parent.id and child.depth == 1 and parent.depth == 0
    grandchild = await manager.create(request(), parent=child)
    assert grandchild.depth == 2 and grandchild.parent_id == child.id


async def test_create_rejects_children_beyond_the_depth_limit() -> None:
    manager = RunManager()
    parent = await manager.create(request())
    child = await manager.create(request(), parent=parent)
    grandchild = await manager.create(request(), parent=child)
    with pytest.raises(RunDepthError, match="exceeds limit"):
        await manager.create(request(), parent=grandchild)


async def test_kind_parent_and_depth_reach_snapshot_and_summary() -> None:
    manager = RunManager()
    parent = await manager.create(request(kind="prompt"))
    child = await manager.create(request(kind="subagent"), parent=parent)
    snapshot = child.snapshot()
    assert (snapshot["kind"], snapshot["parent_id"], snapshot["depth"]) == ("subagent", parent.id, 1)
    await manager.move(child, RunState.RUNNING)
    await manager.finish(child, RunState.FAILED, error="boom")
    summary = child.summary()
    assert (summary["kind"], summary["parent_id"], summary["depth"]) == ("subagent", parent.id, 1)


def test_duration_uses_the_injected_clock() -> None:
    now = [100.0]
    run = Run(id="r", origin="chat", request=request(), clock=lambda: now[0])
    run.transition(RunState.RUNNING, now=10.0)
    assert run.duration == 90.0
    now[0] = 105.0
    assert run.duration == 95.0
    run.transition(RunState.SUCCEEDED, now=110.0)
    assert run.duration == 100.0


async def test_interrupt_marks_only_non_terminal_runs() -> None:
    events = RunEventLog()
    manager = RunManager(events=events)
    run = await manager.create(request())
    await manager.move(run, RunState.RUNNING)
    stopped = await manager.interrupt(run, error="reboot")
    assert stopped.state is RunState.INTERRUPTED and stopped.is_terminal and stopped.error == "reboot"
    assert [event.type for event in events.events(run.id)] == [
        "run.created",
        "run.state",
        "run.state",
        "run.finished",
    ]
    assert manager.history[-1]["state"] == "interrupted"
    finished_at = stopped.finished_at
    assert await manager.interrupt(run) is stopped
    assert stopped.finished_at == finished_at
    assert len(events.events(run.id)) == 4


async def test_interrupt_leaves_terminal_runs_alone() -> None:
    manager = RunManager()
    done = await end(manager, await manager.create(request()))
    await manager.interrupt(done, error="late")
    assert done.state is RunState.SUCCEEDED and done.error == ""


async def test_children_listing_filters_by_parent_and_terminal_state() -> None:
    manager = RunManager()
    parent = await manager.create(request())
    first = await manager.create(request(), parent=parent)
    second = await manager.create(request(), parent=parent)
    await manager.create(request())
    assert [run.id for run in manager.children(parent.id)] == [first.id, second.id]
    assert len(manager.active_children(parent.id)) == 2
    await end(manager, first)
    assert [run.id for run in manager.active_children(parent.id)] == [second.id]
    assert manager.children("missing") == ()
