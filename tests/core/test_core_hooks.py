from __future__ import annotations

import asyncio
import threading

import pytest

from QvQChat.core import constants
from QvQChat.core.contributions import HookSpec
from QvQChat.core.hooks import HookDispatcher, HookPoint, HookResult


class Clock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class Recorder:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str]] = []

    def warning(self, message: str) -> None:
        self.lines.append(("warning", message))

    def debug(self, message: str) -> None:
        self.lines.append(("debug", message))


def spec(point: HookPoint, handler: object, priority: int = 0, timeout: float | None = None) -> HookSpec:
    return HookSpec(point=point, handler=handler, priority=priority, timeout=timeout)  # type: ignore[arg-type]


def test_hook_point_parse() -> None:
    assert HookPoint.parse(" run.gate ") is HookPoint.GATE
    assert HookPoint.parse(HookPoint.GATE) is HookPoint.GATE
    with pytest.raises(ValueError, match="unknown hook point"):
        HookPoint.parse("run.nope")


async def test_handlers_run_by_priority_then_registration_order() -> None:
    dispatcher = HookDispatcher()
    seen: list[str] = []

    async def later(context):  # type: ignore[no-untyped-def]
        seen.append("later")

    async def first(context):  # type: ignore[no-untyped-def]
        seen.append("first")

    dispatcher.register(spec(HookPoint.GATE, later, priority=1), owner="a")
    dispatcher.register(spec(HookPoint.GATE, first, priority=10), owner="b")
    dispatcher.register(spec(HookPoint.GATE, later, priority=10), owner="c")

    outcome = await dispatcher.dispatch(HookPoint.GATE, {})

    assert seen == ["first", "later", "later"]
    assert [item.extension_id for item in outcome.handlers] == ["b", "c", "a"]
    assert not outcome.stopped and outcome.failures == ()
    assert dispatcher.owners("run.gate") == ("b", "c", "a")


async def test_patches_are_visible_to_later_handlers_and_applied_in_place() -> None:
    dispatcher = HookDispatcher()

    async def add(context):  # type: ignore[no-untyped-def]
        return {"system": context.data["system"] + "+a", "admit": True}

    async def read(context):  # type: ignore[no-untyped-def]
        return HookResult(patch={"note": f"seen={context.data['system']}"})

    dispatcher.register(spec(HookPoint.GATE, add), owner="a")
    dispatcher.register(spec(HookPoint.GATE, read), owner="b")
    data = {"system": "base"}

    await dispatcher.dispatch(HookPoint.GATE, data)

    assert data == {"system": "base+a", "admit": True, "note": "seen=base+a"}


async def test_handler_snapshot_is_isolated_from_payload() -> None:
    dispatcher = HookDispatcher()

    async def mutate(context):  # type: ignore[no-untyped-def]
        context.data["system"] = "hijacked"
        return None

    dispatcher.register(spec(HookPoint.GATE, mutate), owner="a")
    data = {"system": "base"}

    await dispatcher.dispatch(HookPoint.GATE, data)

    assert data == {"system": "base"}


async def test_stop_terminates_dispatch() -> None:
    dispatcher = HookDispatcher()
    seen: list[str] = []

    async def stopper(context):  # type: ignore[no-untyped-def]
        seen.append("stopper")
        return {constants.HOOK_STOP_KEY: True, "admit": False}

    async def never(context):  # type: ignore[no-untyped-def]
        seen.append("never")

    dispatcher.register(spec(HookPoint.GATE, stopper, priority=5), owner="a")
    dispatcher.register(spec(HookPoint.GATE, never), owner="b")
    data: dict = {}

    outcome = await dispatcher.dispatch(HookPoint.GATE, data)

    assert seen == ["stopper"]
    assert outcome.stopped is True
    assert data == {"admit": False}


async def test_timeout_is_isolated_and_does_not_stop_the_run() -> None:
    dispatcher = HookDispatcher()

    async def slow(context):  # type: ignore[no-untyped-def]
        await asyncio.sleep(5)
        return {"admit": True}

    async def quick(context):  # type: ignore[no-untyped-def]
        return {"admit": "quick"}

    dispatcher.register(spec(HookPoint.GATE, slow, priority=5, timeout=0.05), owner="slow")
    dispatcher.register(spec(HookPoint.GATE, quick), owner="quick")
    data: dict = {}

    outcome = await dispatcher.dispatch(HookPoint.GATE, data)

    assert data == {"admit": "quick"}
    assert len(outcome.failures) == 1
    assert "timeout after" in outcome.failures[0].error
    assert outcome.failures[0].extension_id == "slow"


async def test_default_timeout_is_injectable() -> None:
    async def slow(context):  # type: ignore[no-untyped-def]
        await asyncio.sleep(constants.HOOK_TIMEOUT_SECS + 1)

    dispatcher = HookDispatcher(default_timeout=0.05)
    dispatcher.register(spec(HookPoint.GATE, slow), owner="slow")

    outcome = await dispatcher.dispatch(HookPoint.GATE, {})

    assert "timeout after 0.05s" in outcome.failures[0].error


async def test_exception_is_isolated() -> None:
    dispatcher = HookDispatcher()

    async def broken(context):  # type: ignore[no-untyped-def]
        raise RuntimeError("boom")

    async def fine(context):  # type: ignore[no-untyped-def]
        return {"ok": 1}

    dispatcher.register(spec(HookPoint.GATE, broken), owner="bad")
    dispatcher.register(spec(HookPoint.GATE, fine), owner="good")
    data: dict = {}

    outcome = await dispatcher.dispatch(HookPoint.GATE, data)

    assert outcome.failures[0].error == "RuntimeError: boom"
    assert data == {"ok": 1}


async def test_unsupported_return_type_counts_as_failure() -> None:
    dispatcher = HookDispatcher()

    async def weird(context):  # type: ignore[no-untyped-def]
        return ["not", "a", "patch"]

    dispatcher.register(spec(HookPoint.GATE, weird), owner="w")
    outcome = await dispatcher.dispatch(HookPoint.GATE, {})

    assert "unsupported return type list" in outcome.failures[0].error


async def test_sync_handler_runs_off_the_event_loop() -> None:
    dispatcher = HookDispatcher()
    seen: dict[str, threading.Thread] = {}

    def sync_handler(context):  # type: ignore[no-untyped-def]
        seen["thread"] = threading.current_thread()
        return {"thread": "worker"}

    dispatcher.register(spec(HookPoint.GATE, sync_handler), owner="sync")
    data: dict = {}

    outcome = await dispatcher.dispatch(HookPoint.GATE, data)

    assert outcome.failures == ()
    assert data == {"thread": "worker"}
    assert seen["thread"] is not threading.current_thread()


async def test_sync_handler_returning_coroutine_is_awaited() -> None:
    dispatcher = HookDispatcher()

    def factory(context):  # type: ignore[no-untyped-def]
        async def inner() -> dict:
            return {"lazy": True}

        return inner()

    dispatcher.register(spec(HookPoint.GATE, factory), owner="lazy")
    data: dict = {}

    await dispatcher.dispatch(HookPoint.GATE, data)

    assert data == {"lazy": True}


async def test_failures_are_logged_with_cooldown() -> None:
    clock = Clock()
    recorder = Recorder()
    dispatcher = HookDispatcher(logger=recorder, clock=clock)

    async def broken(context):  # type: ignore[no-untyped-def]
        raise ValueError("nope")

    dispatcher.register(spec(HookPoint.GATE, broken), owner="bad")
    dispatcher.register(spec(HookPoint.PREPARE, broken), owner="bad")

    await dispatcher.dispatch(HookPoint.GATE, {})
    await dispatcher.dispatch(HookPoint.GATE, {})
    await dispatcher.dispatch(HookPoint.PREPARE, {})
    clock.now += constants.HOOK_FAILURE_LOG_COOLDOWN_SECS
    await dispatcher.dispatch(HookPoint.GATE, {})

    levels = [level for level, _ in recorder.lines]
    assert levels == ["warning", "debug", "warning", "warning"]
    assert "run.gate failed [bad] (1x): ValueError: nope" in recorder.lines[0][1]
    assert "(2x)" in recorder.lines[1][1]
    assert "(3x)" in recorder.lines[3][1]


async def test_hook_without_handler_is_not_registered() -> None:
    dispatcher = HookDispatcher()
    remote = HookSpec(point=HookPoint.GATE, module="Mod", service="on_gate")

    dispatcher.register(remote, owner="remote")

    assert not dispatcher.has_handlers(HookPoint.GATE)
    outcome = await dispatcher.dispatch(HookPoint.GATE, {})
    assert outcome.handlers == () and not outcome.stopped


async def test_unregister_by_owner_removes_only_that_owner_and_resets_its_counters() -> None:
    recorder = Recorder()
    dispatcher = HookDispatcher(logger=recorder, clock=Clock())

    async def broken(context):  # type: ignore[no-untyped-def]
        raise ValueError("nope")

    async def fine(context) -> None:
        return None

    dispatcher.register(spec(HookPoint.GATE, broken), owner="a")
    dispatcher.register(spec(HookPoint.PREPARE, broken), owner="a")
    dispatcher.register(spec(HookPoint.GATE, fine), owner="b")
    await dispatcher.dispatch(HookPoint.GATE, {})

    assert dispatcher.unregister_by_owner("a") == 2
    assert dispatcher.owners(HookPoint.GATE) == ("b",)
    assert not dispatcher.has_handlers(HookPoint.PREPARE)
    assert dispatcher.unregister_by_owner("a") == 0

    dispatcher.register(spec(HookPoint.GATE, broken), owner="a")
    await dispatcher.dispatch(HookPoint.GATE, {})

    assert "(1x)" in recorder.lines[1][1]


async def test_clear_removes_everything() -> None:
    dispatcher = HookDispatcher()

    def noop(context) -> None:
        return None

    dispatcher.register(spec(HookPoint.GATE, noop), owner="a")
    assert dispatcher.has_handlers("run.gate")

    dispatcher.clear()

    assert dispatcher.handlers(HookPoint.GATE) == ()
