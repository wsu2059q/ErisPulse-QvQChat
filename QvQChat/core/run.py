"""运行状态机与生命周期管理。"""

from __future__ import annotations

import asyncio
import time
from collections import OrderedDict, deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Final

from .constants import RUN_HISTORY_MAX, SUBAGENT_MAX_DEPTH
from .errors import RunDepthError, RunStateError
from .events import RunEventLog, RunEventType

__all__ = ["Run", "RunManager", "RunRequest", "RunResult", "RunState"]


class RunState(StrEnum):
    """运行状态

    :attribute QUEUED: 已创建，等待执行
    :attribute RUNNING: 正在执行
    :attribute WAITING: 等待外部输入（如聊天内确认）后继续执行
    :attribute SUCCEEDED: 执行完成
    :attribute FAILED: 执行出错
    :attribute CANCELLED: 被取消
    :attribute SKIPPED: 在产生回复之前结束，未执行后续阶段
    :attribute INTERRUPTED: 进程重启前未结束，由 RunManager.interrupt 标记的终态；
        不在正常迁移表中，只能经 interrupt 设置
    """

    QUEUED = "queued"
    RUNNING = "running"
    WAITING = "waiting"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"
    INTERRUPTED = "interrupted"


_TERMINAL: Final[frozenset[RunState]] = frozenset(
    {RunState.SUCCEEDED, RunState.FAILED, RunState.CANCELLED, RunState.SKIPPED, RunState.INTERRUPTED}
)

_TRANSITIONS: Final[dict[RunState, frozenset[RunState]]] = {
    RunState.QUEUED: frozenset({RunState.RUNNING, RunState.FAILED, RunState.CANCELLED, RunState.SKIPPED}),
    RunState.RUNNING: frozenset(
        {RunState.WAITING, RunState.SUCCEEDED, RunState.FAILED, RunState.CANCELLED, RunState.SKIPPED}
    ),
    RunState.WAITING: frozenset(
        {RunState.RUNNING, RunState.SUCCEEDED, RunState.FAILED, RunState.CANCELLED, RunState.SKIPPED}
    ),
    RunState.SUCCEEDED: frozenset(),
    RunState.FAILED: frozenset(),
    RunState.CANCELLED: frozenset(),
    RunState.SKIPPED: frozenset(),
    RunState.INTERRUPTED: frozenset(),
}


@dataclass(frozen=True)
class RunRequest:
    """创建运行的请求，由各入口按统一形态给出

    :attribute origin: [str] 运行来源，如 chat、dashboard、task、rpc、proactive、plugin、subagent
    :attribute kind: [str] 管线形态，取值 chat、side、prompt、dashboard、subagent 或 handover
    :attribute chat_key: [str] 会话键
    :attribute session_key: [str] 会话在平台侧的标识
    :attribute platform: [str] 平台名
    :attribute detail_type: [str] 会话类型，如 group、private
    :attribute target_id: [str] 会话目标 id
    :attribute user_id: [str] 触发用户 id
    :attribute text: [str] 输入文本
    :attribute images: [tuple[str, ...]] 输入图片地址
    :attribute priority: [int] 并发闸门优先级，数值小的先获得执行机会
    :attribute meta: [Mapping[str, Any]] 入口附带的其它信息，原样保留
    """

    origin: str
    kind: str = "chat"
    chat_key: str = ""
    session_key: str = ""
    platform: str = ""
    detail_type: str = ""
    target_id: str = ""
    user_id: str = ""
    text: str = ""
    images: tuple[str, ...] = ()
    priority: int = 0
    meta: Mapping[str, Any] = field(default_factory=dict)


@dataclass
class RunResult:
    """运行的产出

    :attribute text: [str] 最终回复文本
    :attribute tool_trace: [list[dict[str, Any]]] 工具调用轨迹
    :attribute rounds: [list[dict[str, Any]]] 按轮次记录的中间发言与最终回复
    :attribute usage: [dict] token 用量
    :attribute model: [str] 实际使用的模型 id
    :attribute delivery_hint: [bool | None] 模型声明的投递方式：True 转发卡片、False 直发、None 未声明
    :attribute tool_injection: [dict[str, Any]] 工具注入决策摘要（模式、原因、数量、token 与已激活工具）
    :attribute sent: [list[dict[str, Any]]] 实际投递记录
    """

    text: str = ""
    tool_trace: list[dict[str, Any]] = field(default_factory=list)
    rounds: list[dict[str, Any]] = field(default_factory=list)
    usage: dict[str, Any] = field(default_factory=dict)
    model: str = ""
    delivery_hint: bool | None = None
    tool_injection: dict[str, Any] = field(default_factory=dict)
    sent: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Run:
    """一次运行

    :attribute id: [str] 运行 id，进程内唯一
    :attribute origin: [str] 运行来源
    :attribute request: [RunRequest] 创建该运行的请求
    :attribute state: [RunState] 当前状态
    :attribute created_at: [float] 创建时间戳（秒）
    :attribute started_at: [float] 开始执行的时间戳（秒），未开始为 0.0
    :attribute finished_at: [float] 到达终态的时间戳（秒），未结束为 0.0
    :attribute result: [RunResult] 产出
    :attribute error: [str] 失败原因，未失败为空串
    :attribute skip_reason: [str] 提前结束的原因，未提前结束为空串
    :attribute stages: [dict[str, float]] 各阶段的耗时（秒）
    :attribute parent_id: [str] 父运行的 id，顶层运行为空串
    :attribute depth: [int] 运行树深度，顶层运行为 0
    :attribute checkpoint: [Mapping[str, Any] | None] 最近一次保存的检查点，形如
        {"stage": 阶段名, "work": 阶段载荷}，未保存为 None
    :attribute exc: [BaseException | None] 使运行失败的原始异常，非失败为 None
    :attribute task: [asyncio.Task | None] 执行该运行的任务，由执行方设置
    """

    id: str
    origin: str
    request: RunRequest
    state: RunState = RunState.QUEUED
    created_at: float = 0.0
    started_at: float = 0.0
    finished_at: float = 0.0
    result: RunResult = field(default_factory=RunResult)
    error: str = ""
    skip_reason: str = ""
    stages: dict[str, float] = field(default_factory=dict)
    parent_id: str = ""
    depth: int = 0
    checkpoint: Mapping[str, Any] | None = None
    exc: BaseException | None = field(default=None, repr=False, compare=False)
    task: asyncio.Task[None] | None = field(default=None, repr=False, compare=False)
    clock: Callable[[], float] = field(default=time.time, repr=False, compare=False)

    @property
    def chat_key(self) -> str:
        """会话键

        :return: str 请求中的会话键
        """
        return self.request.chat_key

    @property
    def kind(self) -> str:
        """管线形态

        :return: str 请求中的 kind
        """
        return self.request.kind

    @property
    def is_terminal(self) -> bool:
        """是否已到达终态

        :return: bool 状态为终态时为 True
        """
        return self.state in _TERMINAL

    @property
    def duration(self) -> float:
        """执行耗时（秒）

        :return: float 从开始执行到当前或结束的秒数，未开始为 0.0
        """
        if not self.started_at:
            return 0.0
        return (self.finished_at or self.clock()) - self.started_at

    def transition(self, state: RunState, *, now: float = 0.0) -> None:
        """迁移到新状态

        :param state: [RunState] 目标状态
        :param now: [float] 迁移时刻的时间戳（秒），0 表示不记录时间 (默认: 0)
        :raises RunStateError: 当前状态不允许迁移到目标状态时抛出
        """
        if state not in _TRANSITIONS[self.state]:
            raise RunStateError(f"run {self.id}: cannot transition from {self.state.value} to {state.value}")
        self.state = state
        if state is RunState.RUNNING and not self.started_at:
            self.started_at = now
        if state in _TERMINAL:
            self.finished_at = now or self.finished_at

    def snapshot(self) -> dict[str, Any]:
        """导出给钩子处理器的只读视图

        :return: dict[str, Any] 含标识、来源、形态、运行树位置、会话、输入与状态，不含产出
        """
        request = self.request
        return {
            "id": self.id,
            "origin": self.origin,
            "kind": request.kind,
            "parent_id": self.parent_id,
            "depth": self.depth,
            "chat_key": request.chat_key,
            "session_key": request.session_key,
            "platform": request.platform,
            "detail_type": request.detail_type,
            "target_id": request.target_id,
            "user_id": request.user_id,
            "text": request.text,
            "images": list(request.images),
            "priority": request.priority,
            "meta": dict(request.meta),
            "state": self.state.value,
            "created_at": self.created_at,
        }

    def summary(self) -> dict[str, Any]:
        """导出运行摘要

        :return: dict[str, Any] 含标识、来源、形态、运行树位置、会话、状态、耗时、用量与失败原因
        """
        usage = self.result.usage
        return {
            "id": self.id,
            "origin": self.origin,
            "kind": self.request.kind,
            "parent_id": self.parent_id,
            "depth": self.depth,
            "chat_key": self.request.chat_key,
            "state": self.state.value,
            "error": self.error,
            "skip_reason": self.skip_reason,
            "tool_calls": len(self.result.tool_trace),
            "model": self.result.model,
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration": round(self.duration, 3),
        }


class RunManager:
    """运行管理器"""

    def __init__(
        self,
        *,
        events: RunEventLog | None = None,
        clock: Callable[[], float] = time.time,
        id_factory: Callable[[], str] | None = None,
        history_max: int = RUN_HISTORY_MAX,
    ) -> None:
        """初始化管理器

        :param events: [RunEventLog | None] 事件日志，迁移时产生事件 (默认: None，不产生事件)
        :param clock: [Callable[[], float] 墙上时钟 (默认: time.time)
        :param id_factory: [Callable[[], str] | None] 运行 id 生成函数 (默认: None，
            形如 "<毫秒时间戳十六进制>-<序号>")
        :param history_max: [int] 保留的运行摘要条数上限 (默认: RUN_HISTORY_MAX)
        """
        self._runs: OrderedDict[str, Run] = OrderedDict()
        self._history: deque[dict[str, Any]] = deque(maxlen=history_max)
        self._history_max = history_max
        self._events = events
        self._clock = clock
        self._id_factory = id_factory
        self._seq = 0

    async def create(self, request: RunRequest, *, parent: Run | None = None) -> Run:
        """创建一个运行

        :param request: [RunRequest] 创建请求
        :param parent: [Run | None] 父运行；给出时新运行继承其 id 与深度加一 (默认: None，顶层运行)
        :return: Run 状态为 QUEUED 的新运行
        :raises RunDepthError: 父运行深度已达 SUBAGENT_MAX_DEPTH 时抛出
        """
        if parent is not None and parent.depth >= SUBAGENT_MAX_DEPTH:
            raise RunDepthError(
                f"run {parent.id}: child depth {parent.depth + 1} exceeds limit {SUBAGENT_MAX_DEPTH}"
            )
        now = self._clock()
        self._seq += 1
        run_id = self._id_factory() if self._id_factory else f"{int(now * 1000):x}-{self._seq:04x}"
        run = Run(
            id=run_id,
            origin=request.origin,
            request=request,
            created_at=now,
            parent_id=parent.id if parent is not None else "",
            depth=parent.depth + 1 if parent is not None else 0,
        )
        self._runs[run_id] = run
        self._prune()
        if self._events is not None:
            await self._events.emit(RunEventType.CREATED, run_id, {"origin": run.origin, "chat_key": run.chat_key})
        return run

    async def move(self, run: Run, state: RunState) -> Run:
        """把运行迁移到新状态并产生状态事件

        :param run: [Run] 运行
        :param state: [RunState] 目标状态
        :return: Run 迁移后的运行
        :raises RunStateError: 当前状态不允许迁移到目标状态时抛出
        """
        previous = run.state
        run.transition(state, now=self._clock())
        if self._events is not None:
            await self._events.emit(RunEventType.STATE, run.id, {"from": previous.value, "to": state.value})
        return run

    async def finish(
        self,
        run: Run,
        state: RunState,
        *,
        error: str = "",
        skip_reason: str = "",
    ) -> Run:
        """把运行迁入终态并记录摘要

        :param run: [Run] 运行
        :param state: [RunState] 终态
        :param error: [str] 失败原因 (默认: "")
        :param skip_reason: [str] 提前结束的原因 (默认: "")
        :return: Run 已结束的运行
        :raises RunStateError: 运行的当前状态不允许迁入该终态时抛出
        """
        previous = run.state
        run.error = error
        run.skip_reason = skip_reason
        await self.move(run, state)
        self._history.append(run.summary())
        self._prune()
        if self._events is not None:
            await self._events.emit(
                RunEventType.FINISHED,
                run.id,
                {"from": previous.value, "to": state.value, "error": error, "skip_reason": skip_reason},
            )
        return run

    async def interrupt(self, run: Run, *, error: str = "") -> Run:
        """把未结束的运行标记为 INTERRUPTED，不经迁移表；已结束的运行不做任何事

        :param run: [Run] 运行
        :param error: [str] 中断原因 (默认: "")
        :return: Run 中断后的运行；运行已结束时原样返回
        """
        if run.is_terminal:
            return run
        previous = run.state
        run.error = error
        run.state = RunState.INTERRUPTED
        run.finished_at = self._clock() or run.finished_at
        self._history.append(run.summary())
        self._prune()
        if self._events is not None:
            await self._events.emit(
                RunEventType.STATE,
                run.id,
                {"from": previous.value, "to": RunState.INTERRUPTED.value},
            )
            await self._events.emit(
                RunEventType.FINISHED,
                run.id,
                {"from": previous.value, "to": RunState.INTERRUPTED.value, "error": error, "skip_reason": ""},
            )
        return run

    def get(self, run_id: str) -> Run | None:
        """按运行 id 查询

        :param run_id: [str] 运行 id
        :return: Run | None 运行；已被清理或不存在时为 None
        """
        return self._runs.get(run_id)

    def all(self) -> tuple[Run, ...]:
        """管理器中现存的全部运行

        :return: tuple[Run, ...] 按创建顺序排列
        """
        return tuple(self._runs.values())

    def active(self, chat_key: str | None = None) -> tuple[Run, ...]:
        """未结束的运行

        :param chat_key: [str | None] 只返回该会话的运行，None 表示全部会话 (默认: None)
        :return: tuple[Run, ...] 按创建顺序排列
        """
        return tuple(
            run for run in self._runs.values() if not run.is_terminal and (chat_key is None or run.chat_key == chat_key)
        )

    def children(self, parent_id: str) -> tuple[Run, ...]:
        """某运行的全部子运行

        :param parent_id: [str] 父运行 id
        :return: tuple[Run, ...] 按创建顺序排列；父运行不存在或没有子运行时为空元组
        """
        return tuple(run for run in self._runs.values() if run.parent_id == parent_id)

    def active_children(self, parent_id: str) -> tuple[Run, ...]:
        """某运行未结束的子运行

        :param parent_id: [str] 父运行 id
        :return: tuple[Run, ...] 按创建顺序排列
        """
        return tuple(run for run in self._runs.values() if run.parent_id == parent_id and not run.is_terminal)

    def latest(self, chat_key: str) -> Run | None:
        """某会话最近创建的运行

        :param chat_key: [str] 会话键
        :return: Run | None 该会话的最近运行；没有时为 None
        """
        for run in reversed(self._runs.values()):
            if run.chat_key == chat_key:
                return run
        return None

    def cancel(self, run: Run) -> bool:
        """请求取消运行

        :param run: [Run] 运行
        :return: bool 已对执行任务发出取消时为 True；运行没有任务、任务已结束或运行已结束时为 False
        """
        task = run.task
        if task is None or task.done() or run.is_terminal:
            return False
        return task.cancel()

    @property
    def history(self) -> tuple[dict[str, Any], ...]:
        """已结束运行的摘要

        :return: tuple[dict[str, Any], ...] 按结束顺序排列，最多保留 history_max 条
        """
        return tuple(self._history)

    def _prune(self) -> None:
        finished = [run_id for run_id, run in self._runs.items() if run.is_terminal]
        excess = len(finished) - self._history_max
        for run_id in finished[: max(excess, 0)]:
            del self._runs[run_id]
