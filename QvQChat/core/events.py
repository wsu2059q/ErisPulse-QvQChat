"""运行事件流：创建、状态迁移与阶段事件的记录和分发。"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol, runtime_checkable

from .constants import EVENT_SUBSCRIPTION_QUEUE_MAX, RUN_EVENT_BUFFER_MAX

__all__ = [
    "EventSink",
    "RunEvent",
    "RunEventLog",
    "RunEventType",
    "Subscription",
]


class RunEventType(StrEnum):
    """内核产生的事件类型

    :attribute CREATED: 运行已创建
    :attribute STATE: 运行状态已迁移，data 含 from 与 to
    :attribute STAGE: 管线阶段已执行完毕，data 含 stage、duration 与 outcome
    :attribute CHECKPOINT: 管线检查点已保存，data 含 stage
    :attribute TOOL: 工具调用，data 含 name、arguments、output 与 ok
    :attribute MODEL: 一次模型调用的标记事件，data 由产生者定义
    :attribute DELTA: 回复正文的流式增量，data 含 text
    :attribute REASONING: 思考过程的流式增量，data 含 text
    :attribute REPLY: 一次回复的最终文本，data 含 text
    :attribute FINISHED: 运行已到达终态，data 含 error 与 skip_reason
    :attribute INTERACTION: 运行向人请求输入并进入 WAITING，data 含 interaction_id、kind、
        prompt、choices 与 timeout
    :attribute INTERACTION_RESOLVED: 输入请求已了结，data 含 interaction_id 与 outcome，
        outcome 取值为 answered、timeout、cancelled 或 unanswered
    :attribute NOTE: 阶段处理器的自定义通知，data 由产生者定义
    """

    CREATED = "run.created"
    STATE = "run.state"
    STAGE = "run.stage"
    CHECKPOINT = "run.checkpoint"
    TOOL = "run.tool"
    MODEL = "model.call"
    DELTA = "run.delta"
    REASONING = "run.reasoning"
    REPLY = "run.reply"
    FINISHED = "run.finished"
    INTERACTION = "run.interaction"
    INTERACTION_RESOLVED = "run.interaction.resolved"
    NOTE = "run.note"


@dataclass(frozen=True)
class RunEvent:
    """一条运行事件

    :attribute seq: [int] 事件流内的全局序号，按产生顺序递增
    :attribute ts: [float] 产生时间戳（秒）
    :attribute type: [str] 事件类型，取值为 RunEventType 的成员值或自定义类型名
    :attribute run_id: [str] 所属运行 id
    :attribute data: [Mapping[str, Any]] 事件内容
    :attribute source: [str] 产生者标识：内核阶段名或扩展 id，内核通用事件为空串
    """

    seq: int
    ts: float
    type: str
    run_id: str
    data: Mapping[str, Any]
    source: str = ""

    def to_dict(self) -> dict[str, Any]:
        """导出为字典

        :return: dict[str, Any] 含全部字段，data 转为普通字典，可直接序列化为 JSON
        """
        return {
            "seq": self.seq,
            "ts": self.ts,
            "type": self.type,
            "run_id": self.run_id,
            "data": dict(self.data),
            "source": self.source,
        }


@runtime_checkable
class EventSink(Protocol):
    """外部事件汇：接收全部事件的异步回调，如把事件转发到框架事件总线"""

    async def __call__(self, event: RunEvent) -> None:
        """处理一条事件

        :param event: [RunEvent] 事件
        """
        ...


class Subscription:
    """事件订阅

    :attribute queue: [asyncio.Queue[RunEvent]] 待消费的事件队列，队列满时丢弃最旧的事件
    :attribute run_id: [str] 订阅的运行 id，空串表示订阅全部运行
    :attribute dropped: [int] 因队列满而被丢弃的事件数
    """

    queue: asyncio.Queue[RunEvent]
    run_id: str
    dropped: int = 0
    _types: frozenset[str] | None
    _closed: bool = False

    def __init__(self, run_id: str = "", types: Iterable[str] | None = None) -> None:
        """初始化订阅

        :param run_id: [str] 订阅的运行 id，空串表示全部运行 (默认: "")
        :param types: [Iterable[str] | None] 只订阅的事件类型，None 表示全部类型 (默认: None)
        """
        self.queue = asyncio.Queue(maxsize=EVENT_SUBSCRIPTION_QUEUE_MAX)
        self.run_id = run_id
        self._types = frozenset(types) if types is not None else None

    @property
    def closed(self) -> bool:
        """订阅是否已关闭

        :return: bool 已关闭时为 True
        """
        return self._closed

    def matches(self, event: RunEvent) -> bool:
        """判断事件是否属于本订阅

        :param event: [RunEvent] 事件
        :return: bool 事件的运行与类型都在订阅范围内时为 True
        """
        return (
            not self._closed
            and (not self.run_id or event.run_id == self.run_id)
            and (self._types is None or event.type in self._types)
        )

    def offer(self, event: RunEvent) -> None:
        """把事件放入队列，队列满时丢弃最旧的事件

        :param event: [RunEvent] 事件
        """
        while self.queue.full():
            try:
                self.queue.get_nowait()
            except asyncio.QueueEmpty:
                break
            self.dropped += 1
        self.queue.put_nowait(event)

    def close(self) -> None:
        """关闭订阅，此后不再收到事件"""
        self._closed = True


class RunEventLog:
    """运行事件日志"""

    def __init__(
        self,
        *,
        buffer_max: int = RUN_EVENT_BUFFER_MAX,
        clock: Callable[[], float] = time.time,
        logger: Any = None,
    ) -> None:
        """初始化事件日志

        :param buffer_max: [int] 单个运行保留的事件条数上限 (默认: RUN_EVENT_BUFFER_MAX)
        :param clock: [Callable[[], float] 墙上时钟 (默认: time.time)
        :param logger: [Any | None] 日志对象，需提供 warning 方法 (默认: None，不输出日志)
        """
        self._buffers: dict[str, deque[RunEvent]] = {}
        self._subscriptions: list[Subscription] = []
        self._sinks: list[EventSink] = []
        self._pending: set[asyncio.Task[None]] = set()
        self._seq = 0
        self._buffer_max = buffer_max
        self._clock = clock
        self._logger = logger

    @property
    def position(self) -> int:
        """当前事件序号。"""
        return self._seq

    @property
    def buffer_max(self) -> int:
        """单个运行保留的事件条数上限

        :return: int 条数上限
        """
        return self._buffer_max

    async def emit(
        self,
        type: str | RunEventType,
        run_id: str,
        data: Mapping[str, Any] | None = None,
        *,
        source: str = "",
    ) -> RunEvent:
        """产生一条事件

        :param type: [str | RunEventType] 事件类型
        :param run_id: [str] 所属运行 id
        :param data: [Mapping[str, Any] | None] 事件内容 (默认: None)
        :param source: [str] 产生者标识 (默认: "")
        :return: RunEvent 已产生的事件
        """
        self._seq += 1
        event = RunEvent(
            seq=self._seq,
            ts=self._clock(),
            type=type.value if isinstance(type, RunEventType) else str(type),
            run_id=run_id,
            data=dict(data or {}),
            source=source,
        )
        buffer = self._buffers.setdefault(run_id, deque(maxlen=self._buffer_max))
        buffer.append(event)
        for subscription in list(self._subscriptions):
            if subscription.matches(event):
                subscription.offer(event)
        for sink in list(self._sinks):
            self._schedule(sink, event)
        return event

    def subscribe(self, run_id: str = "", *, types: Iterable[str] | None = None) -> Subscription:
        """订阅事件

        :param run_id: [str] 订阅的运行 id，空串表示全部运行 (默认: "")
        :param types: [Iterable[str] | None] 只订阅的事件类型，None 表示全部类型 (默认: None)
        :return: Subscription 订阅，用完后调用 RunEventLog.unsubscribe 归还
        """
        subscription = Subscription(run_id, types=types)
        self._subscriptions.append(subscription)
        return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        """取消订阅

        :param subscription: [Subscription] 订阅
        """
        subscription.close()
        if subscription in self._subscriptions:
            self._subscriptions.remove(subscription)

    def events(self, run_id: str) -> tuple[RunEvent, ...]:
        """列出某个运行已保留的事件

        :param run_id: [str] 运行 id
        :return: tuple[RunEvent, ...] 按产生顺序排列，最多保留 buffer_max 条
        """
        return tuple(self._buffers.get(run_id, ()))

    def forget(self, run_id: str) -> None:
        """释放某个运行的事件缓冲

        :param run_id: [str] 运行 id
        """
        self._buffers.pop(run_id, None)

    def add_sink(self, sink: EventSink) -> None:
        """登记一个外部事件汇

        :param sink: [EventSink] 事件汇
        """
        self._sinks.append(sink)

    async def close(self) -> None:
        """关闭日志：清空订阅与缓冲，等待未完成的转交任务结束"""
        for subscription in list(self._subscriptions):
            subscription.close()
        self._subscriptions.clear()
        self._buffers.clear()
        if self._pending:
            await asyncio.gather(*list(self._pending), return_exceptions=True)

    def _schedule(self, sink: EventSink, event: RunEvent) -> None:
        task = asyncio.ensure_future(self._deliver(sink, event))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    async def _deliver(self, sink: EventSink, event: RunEvent) -> None:
        try:
            await sink(event)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            if self._logger is not None:
                self._logger.warning(f"event sink failed: {type(e).__name__}: {e}")
