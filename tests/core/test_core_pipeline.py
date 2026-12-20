from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import NamedTuple

import pytest

from QvQChat.core import constants
from QvQChat.core.errors import RunStateError
from QvQChat.core.events import RunEventLog
from QvQChat.core.hooks import HookDispatcher, HookPoint, HookSpec
from QvQChat.core.pipeline import (
    OUTCOME_CANCELLED,
    OUTCOME_DONE,
    OUTCOME_FAILED,
    OUTCOME_SKIPPED,
    Pipeline,
    Stage,
    StageHandler,
)
from QvQChat.core.run import Run, RunManager, RunRequest, RunState

STAGES = (
    Stage("gate", HookPoint.GATE),
    Stage("prepare", HookPoint.PREPARE),
    Stage("model", HookPoint.BEFORE_MODEL),
    Stage("finalize", HookPoint.FINALIZE),
    Stage("deliver", HookPoint.DELIVER),
)
STAGE_NAMES = tuple(stage.name for stage in STAGES)


class Recorder:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def warning(self, message: str) -> None:
        self.lines.append(message)


class Harness(NamedTuple):
    pipeline: Pipeline
    hooks: HookDispatcher
    runs: RunManager
    events: RunEventLog
    calls: list[str]


def hook(point: HookPoint, handler: object, priority: int = 0) -> HookSpec:
    return HookSpec(point=point, handler=handler, priority=priority)  # type: ignore[arg-type]


def recording_kernel(calls: list[str], name: str) -> StageHandler:
    """
    记录调用并把阶段名写入工作数据的内核处理器
    """

    async def handler(run: Run, work: dict) -> str | None:
        calls.append(f"kernel:{name}")
        work["last"] = name
        return None

    return handler


def harness(
    *,
    stages: tuple[Stage, ...] = STAGES,
    handlers: Mapping[str, StageHandler] | None = None,
    logger: Recorder | None = None,
) -> Harness:
    calls: list[str] = []
    events = RunEventLog()
    runs = RunManager(events=events)
    hooks = HookDispatcher()
    overrides = handlers or {}

    def handler_of(stage: Stage) -> StageHandler:
        if stage.name in overrides:
            return overrides[stage.name]
        return stage.handler or recording_kernel(calls, stage.name)

    pipeline = Pipeline(
        tuple(Stage(stage.name, stage.point, handler_of(stage)) for stage in stages),
        hooks=hooks,
        runs=runs,
        events=events,
        logger=logger,
    )
    return Harness(pipeline, hooks, runs, events, calls)


async def new_run(harness_: Harness, **request: object) -> Run:
    return await harness_.runs.create(RunRequest(origin="chat", chat_key="c1", **request))  # type: ignore[arg-type]


def outcomes(harness_: Harness, run: Run) -> list[str]:
    return [event.data["outcome"] for event in harness_.events.events(run.id) if event.type == "run.stage"]


async def test_stages_run_in_order_with_hooks_around_the_kernel_handler() -> None:
    seen: list[str] = []

    async def kernel(run: Run, work: dict) -> str | None:
        seen.append(f"kernel:{work.get('note')}")
        work["text"] = "ok"

    async def before(context) -> dict:  # type: ignore[no-untyped-def]
        seen.append("before")
        return {"note": "from-hook"}

    async def after(context) -> None:  # type: ignore[no-untyped-def]
        seen.append(f"after:{context.data.get('note')}")

    h = harness(
        stages=(Stage("gate", HookPoint.GATE), Stage("model", HookPoint.BEFORE_MODEL)),
        handlers={"model": kernel},
    )
    h.hooks.register(hook(HookPoint.BEFORE_MODEL, before, priority=5), owner="ext")
    h.hooks.register(hook(HookPoint.BEFORE_MODEL, after, priority=-5), owner="ext")

    done = await h.pipeline.execute(await new_run(h))

    assert seen == ["before", "kernel:from-hook", "after:from-hook"]
    assert done.state is RunState.SUCCEEDED and done.started_at and done.finished_at
    assert list(done.stages) == ["gate", "model"]


async def test_stage_events_and_timings_are_recorded() -> None:
    h = harness()
    run = await new_run(h)

    done = await h.pipeline.execute(run)

    assert done.state is RunState.SUCCEEDED
    assert h.calls == [f"kernel:{name}" for name in STAGE_NAMES]
    assert list(done.stages) == list(STAGE_NAMES)
    stage_events = [event for event in h.events.events(run.id) if event.type == "run.stage"]
    assert [(event.data["stage"], event.data["outcome"], event.source) for event in stage_events] == [
        (name, OUTCOME_DONE, name) for name in STAGE_NAMES
    ]
    assert all(event.data["duration"] >= 0 for event in stage_events)
    types = [event.type for event in h.events.events(run.id)]
    assert types[0] == "run.created" and types[-1] == "run.finished"
    assert types.count("run.state") == 2
    assert h.runs.history[0]["state"] == "succeeded"


async def test_handler_can_end_the_run_as_skipped() -> None:
    calls: list[str] = []

    async def deny(run: Run, work: dict) -> str | None:
        return "not triggered"

    async def never(run: Run, work: dict) -> str | None:
        calls.append("never")
        return None

    h = harness(
        stages=(Stage("gate", HookPoint.GATE), Stage("model", HookPoint.BEFORE_MODEL)),
        handlers={"gate": deny, "model": never},
    )
    run = await new_run(h)

    done = await h.pipeline.execute(run)

    assert done.state is RunState.SKIPPED and done.skip_reason == "not triggered"
    assert calls == [] and list(done.stages) == ["gate"]
    assert outcomes(h, run) == [OUTCOME_SKIPPED]
    assert h.runs.history[0]["skip_reason"] == "not triggered"


async def test_hook_patch_can_skip_the_run() -> None:
    async def veto(context) -> dict:  # type: ignore[no-untyped-def]
        return {constants.PIPELINE_SKIP_KEY: "blocked by moderation"}

    h = harness()
    h.hooks.register(hook(HookPoint.PREPARE, veto, priority=1), owner="mod")
    run = await new_run(h)

    done = await h.pipeline.execute(run)

    assert done.state is RunState.SKIPPED and done.skip_reason == "blocked by moderation"
    assert h.calls == ["kernel:gate"]
    assert outcomes(h, run) == [OUTCOME_DONE, OUTCOME_SKIPPED]


async def test_handler_failure_ends_the_run_as_failed_without_raising() -> None:
    recorder = Recorder()

    async def boom(run: Run, work: dict) -> str | None:
        raise RuntimeError("model down")

    h = harness(stages=(STAGES[0], STAGES[2], STAGES[3]), handlers={"model": boom}, logger=recorder)
    run = await new_run(h)

    done = await h.pipeline.execute(run)

    assert done.state is RunState.FAILED and done.error == "RuntimeError: model down"
    assert h.calls == ["kernel:gate"]
    assert recorder.lines == [f"run {run.id} failed in pipeline: RuntimeError: model down"]
    assert outcomes(h, run) == [OUTCOME_DONE, OUTCOME_FAILED]
    assert h.runs.history[0]["error"] == "RuntimeError: model down"


async def test_hook_failure_does_not_break_the_run() -> None:
    async def broken(context) -> None:  # type: ignore[no-untyped-def]
        raise ValueError("hook bug")

    h = harness()
    h.hooks.register(hook(HookPoint.PREPARE, broken, priority=9), owner="bad")
    run = await new_run(h)

    done = await h.pipeline.execute(run)

    assert done.state is RunState.SUCCEEDED
    assert "kernel:prepare" in h.calls and outcomes(h, run) == [OUTCOME_DONE] * len(STAGES)


async def test_cancellation_marks_the_run_cancelled_and_propagates() -> None:
    started = asyncio.Event()

    async def forever(run: Run, work: dict) -> str | None:
        started.set()
        await asyncio.sleep(100)

    h = harness(stages=(Stage("gate", HookPoint.GATE, forever),))
    run = await new_run(h)
    task = asyncio.ensure_future(h.pipeline.execute(run))
    run.task = task
    await started.wait()

    assert h.runs.cancel(run) is True
    with pytest.raises(asyncio.CancelledError):
        await task

    assert run.state is RunState.CANCELLED and run.is_terminal
    assert outcomes(h, run) == [OUTCOME_CANCELLED]
    assert h.runs.history[0]["state"] == "cancelled"


async def test_only_queued_runs_can_execute() -> None:
    h = harness()
    run = await new_run(h)
    await h.runs.move(run, RunState.RUNNING)
    await h.runs.finish(run, RunState.SUCCEEDED)

    with pytest.raises(RunStateError, match="cannot execute a run in state succeeded"):
        await h.pipeline.execute(run)


def test_stage_names_must_be_unique() -> None:
    with pytest.raises(ValueError, match="stage names must be unique"):
        Pipeline(
            (Stage("a", HookPoint.GATE), Stage("a", HookPoint.PREPARE)),
            hooks=HookDispatcher(),
            runs=RunManager(),
        )


async def test_dispatcher_priority_window_selects_handlers() -> None:
    dispatcher = HookDispatcher()
    seen: list[int] = []

    def handler(priority: int) -> object:  # type: ignore[no-untyped-def]
        async def run(context) -> None:
            seen.append(priority)

        return run

    for priority in (10, 5, 0, -5, -10):
        dispatcher.register(hook(HookPoint.GATE, handler(priority), priority), owner=f"p{priority}")
    data: dict = {}

    above = await dispatcher.dispatch(HookPoint.GATE, data, above=constants.KERNEL_HOOK_PRIORITY)
    at_most = await dispatcher.dispatch(HookPoint.GATE, data, at_most=constants.KERNEL_HOOK_PRIORITY)

    assert seen == [10, 5, 0, -5, -10]
    assert [item.extension_id for item in above.handlers] == ["p10", "p5"]
    assert [item.extension_id for item in at_most.handlers] == ["p0", "p-5", "p-10"]


async def test_resume_at_skips_earlier_stages_and_carries_work() -> None:
    h = harness()
    done = await h.pipeline.execute(await new_run(h), resume_at="finalize", work={"last": "prepare"})
    assert done.state is RunState.SUCCEEDED
    assert h.calls == ["kernel:finalize", "kernel:deliver"]
    assert done.checkpoint is None
    with pytest.raises(ValueError, match="unknown pipeline stage"):
        await h.pipeline.execute(await new_run(h), resume_at="nope")


async def test_checkpoint_records_stage_work_and_emits_event() -> None:
    h = harness()
    run = await new_run(h)
    await h.pipeline.checkpoint(run, "prepare", {"contexts": [1]})
    assert run.checkpoint == {"stage": "prepare", "work": {"contexts": [1]}}
    events = [event for event in h.events.events(run.id) if event.type == "run.checkpoint"]
    assert len(events) == 1
    assert events[0].data == {"stage": "prepare"} and events[0].source == "prepare"
    with pytest.raises(ValueError, match="unknown pipeline stage"):
        await h.pipeline.checkpoint(run, "nope", {})


async def test_failed_stages_keep_the_original_exception_on_the_run() -> None:
    async def boom(run: Run, work: dict) -> str | None:
        raise RuntimeError("model down")

    h = harness(handlers={"model": boom}, logger=Recorder())
    done = await h.pipeline.execute(await new_run(h))
    assert done.state is RunState.FAILED
    assert isinstance(done.exc, RuntimeError) and str(done.exc) == "model down"
    assert done.error == "RuntimeError: model down"


async def test_successful_and_cancelled_runs_leave_exc_none() -> None:
    h = harness()
    ok = await h.pipeline.execute(await new_run(h))
    assert ok.state is RunState.SUCCEEDED and ok.exc is None
    started = asyncio.Event()

    async def forever(run: Run, work: dict) -> str | None:
        started.set()
        await asyncio.sleep(100)

    blocking = harness(stages=(Stage("gate", HookPoint.GATE, forever),))
    run = await new_run(blocking)
    task = asyncio.ensure_future(blocking.pipeline.execute(run))
    run.task = task
    await started.wait()
    blocking.runs.cancel(run)
    with pytest.raises(asyncio.CancelledError):
        await task
    assert run.state is RunState.CANCELLED and run.exc is None


async def test_before_model_applies_patches_and_reports_stop() -> None:
    async def patch(context) -> dict | None:  # type: ignore[no-untyped-def]
        if context.data.get("halt"):
            return {"touched": True, "stop": True}
        return {"touched": True}

    h = harness()
    h.hooks.register(hook(HookPoint.BEFORE_MODEL, patch), owner="plug")
    run = await new_run(h)
    data: dict = {"temperature": 0.7}
    assert await h.pipeline.before_model(run, data) is True
    assert data == {"temperature": 0.7, "touched": True}
    halt: dict = {"halt": True}
    assert await h.pipeline.before_model(run, halt) is False


async def test_before_model_hook_failure_does_not_skip_the_call() -> None:
    async def broken(context) -> None:  # type: ignore[no-untyped-def]
        raise ValueError("hook bug")

    h = harness()
    h.hooks.register(hook(HookPoint.BEFORE_MODEL, broken), owner="bad")
    assert await h.pipeline.before_model(await new_run(h), {}) is True


async def test_after_model_reaches_both_priority_windows() -> None:
    seen: list[str] = []

    async def high(context) -> None:  # type: ignore[no-untyped-def]
        seen.append("high")

    async def low(context) -> None:  # type: ignore[no-untyped-def]
        seen.append("low")

    h = harness()
    h.hooks.register(hook(HookPoint.AFTER_MODEL, high, priority=5), owner="high")
    h.hooks.register(hook(HookPoint.AFTER_MODEL, low, priority=-5), owner="low")
    await h.pipeline.after_model(await new_run(h), {})
    assert seen == ["high", "low"]
