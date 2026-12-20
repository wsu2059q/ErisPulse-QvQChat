from __future__ import annotations

import asyncio

from QvQChat.core import constants
from QvQChat.core.events import RunEvent, RunEventLog, RunEventType, Subscription


class Recorder:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def warning(self, message: str) -> None:
        self.lines.append(message)


async def test_events_get_increasing_sequence_and_are_kept_per_run() -> None:
    log = RunEventLog(clock=lambda: 1.5)

    first = await log.emit(RunEventType.CREATED, "r1", {"origin": "chat"})
    second = await log.emit("run.delta", "r1", {"text": "你"})
    third = await log.emit(RunEventType.CREATED, "r2")

    assert (first.seq, second.seq, third.seq) == (1, 2, 3)
    assert first.ts == 1.5 and first.type == "run.created" and first.run_id == "r1"
    assert [event.type for event in log.events("r1")] == ["run.created", "run.delta"]
    assert [event.type for event in log.events("r2")] == ["run.created"]
    assert log.events("missing") == ()
    assert first.to_dict() == {
        "seq": 1, "ts": 1.5, "type": "run.created", "run_id": "r1",
        "data": {"origin": "chat"}, "source": "",
    }


async def test_buffer_is_bounded_and_forget_releases_it() -> None:
    log = RunEventLog(buffer_max=3)
    for index in range(5):
        await log.emit("run.note", "r1", {"index": index})

    assert [event.data["index"] for event in log.events("r1")] == [2, 3, 4]

    log.forget("r1")

    assert log.events("r1") == ()


async def test_subscription_filters_by_run_and_type() -> None:
    log = RunEventLog()
    all_events = log.subscribe()
    one_run = log.subscribe("r1")
    deltas = log.subscribe("r1", types=["run.delta"])

    await log.emit("run.created", "r1")
    await log.emit("run.delta", "r1", {"text": "a"})
    await log.emit("run.delta", "r2", {"text": "b"})

    assert [event.run_id + event.type for event in list(all_events.queue._queue)] == [
        "r1run.created", "r1run.delta", "r2run.delta"
    ]
    assert [event.type for event in list(one_run.queue._queue)] == ["run.created", "run.delta"]
    assert [event.data for event in list(deltas.queue._queue)] == [{"text": "a"}]

    log.unsubscribe(deltas)
    await log.emit("run.delta", "r1", {"text": "c"})

    assert deltas.closed and deltas.queue.qsize() == 1
    assert one_run.queue.qsize() == 3


async def test_subscription_drops_oldest_event_when_full() -> None:
    log = RunEventLog()
    subscription = log.subscribe("r1")
    original = constants.EVENT_SUBSCRIPTION_QUEUE_MAX
    assert subscription.queue.maxsize == original
    assert isinstance(subscription, Subscription)

    for index in range(original + 2):
        subscription.offer(RunEvent(seq=index, ts=0.0, type="run.note", run_id="r1", data={"index": index}))

    assert subscription.queue.qsize() == original
    assert subscription.dropped == 2
    assert subscription.queue.get_nowait().data["index"] == 2


async def test_sinks_run_in_background_and_failures_are_isolated() -> None:
    recorder = Recorder()
    log = RunEventLog(logger=recorder)
    seen: list[str] = []

    async def slow(event: RunEvent) -> None:
        await asyncio.sleep(0)
        seen.append(f"slow:{event.type}")

    async def broken(event: RunEvent) -> None:
        raise RuntimeError("sink down")

    async def fine(event: RunEvent) -> None:
        seen.append(f"fine:{event.type}")

    log.add_sink(slow)
    log.add_sink(broken)
    log.add_sink(fine)

    await log.emit("run.created", "r1")
    assert seen == []

    await log.close()

    assert sorted(seen) == ["fine:run.created", "slow:run.created"]
    assert recorder.lines == ["event sink failed: RuntimeError: sink down"]


async def test_close_clears_subscriptions_and_buffers() -> None:
    log = RunEventLog()
    subscription = log.subscribe()
    await log.emit("run.created", "r1")

    await log.close()

    assert subscription.closed and log.events("r1") == ()
