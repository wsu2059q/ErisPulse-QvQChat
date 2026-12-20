"""分阶段运行管线与钩子补丁。"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from .constants import KERNEL_HOOK_PRIORITY, PIPELINE_SKIP_KEY
from .errors import RunStateError
from .events import RunEventLog, RunEventType
from .hooks import HookDispatcher, HookPoint
from .run import Run, RunManager, RunState

__all__ = [
    "OUTCOME_CANCELLED",
    "OUTCOME_DONE",
    "OUTCOME_FAILED",
    "OUTCOME_SKIPPED",
    "Pipeline",
    "Stage",
    "StageHandler",
]

StageHandler = Callable[[Run, dict[str, Any]], Awaitable[str | None]]

OUTCOME_DONE: Final[str] = "done"
OUTCOME_SKIPPED: Final[str] = "skipped"
OUTCOME_FAILED: Final[str] = "failed"
OUTCOME_CANCELLED: Final[str] = "cancelled"


@dataclass(frozen=True)
class Stage:
    """管线阶段

    :attribute name: [str] 阶段名，用于耗时记录与事件
    :attribute point: [HookPoint] 该阶段分发的钩子点
    :attribute handler: [StageHandler | None] 内核默认处理器，None 表示该阶段只分发钩子
    """

    name: str
    point: HookPoint
    handler: StageHandler | None = None


class _Skip(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Pipeline:
    """运行管线

    :ivar stages: [tuple[Stage, ...]] 阶段，按执行顺序排列
    :ivar hooks: [HookDispatcher] 钩子分发器
    :ivar events: [RunEventLog | None] 事件日志
    :ivar runs: [RunManager] 运行管理器
    """

    def __init__(
        self,
        stages: Sequence[Stage],
        *,
        hooks: HookDispatcher,
        runs: RunManager,
        events: RunEventLog | None = None,
        logger: Any = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """初始化管线

        :param stages: [Sequence[Stage]] 阶段，按执行顺序排列
        :param hooks: [HookDispatcher] 钩子分发器
        :param runs: [RunManager] 运行管理器，用于状态迁移与摘要记录
        :param events: [RunEventLog | None] 事件日志 (默认: None，不产生阶段事件)
        :param logger: [Any | None] 日志对象，需提供 warning 方法 (默认: None，不输出日志)
        :param clock: [Callable[[], float]] 单调时钟，用于阶段计时 (默认: time.monotonic)
        """
        names = [stage.name for stage in stages]
        if len(names) != len(set(names)):
            raise ValueError("pipeline stage names must be unique")
        self.stages = tuple(stages)
        self.hooks = hooks
        self.runs = runs
        self.events = events
        self._logger = logger
        self._clock = clock
        self._stage_index: dict[str, int] = {stage.name: index for index, stage in enumerate(self.stages)}

    async def execute(
        self,
        run: Run,
        *,
        resume_at: str | None = None,
        work: Mapping[str, Any] | None = None,
    ) -> Run:
        """执行一个运行

        :param run: [Run] 状态为 QUEUED 的运行
        :param resume_at: [str | None] 从该阶段开始执行，之前的阶段全部跳过；None 表示从头执行
            (默认: None)
        :param work: [Mapping[str, Any] | None] 阶段载荷的初始内容，复制后贯穿全部阶段 (默认: None，空载荷)
        :return: Run 到达终态的运行
        :raises ValueError: resume_at 不是管线阶段名时抛出
        :raises RunStateError: 运行不处于 QUEUED 状态时抛出
        """
        stages = self._stages_from(resume_at)
        if run.state is not RunState.QUEUED:
            raise RunStateError(f"run {run.id}: cannot execute a run in state {run.state.value}")
        await self.runs.move(run, RunState.RUNNING)
        payload: dict[str, Any] = dict(work or {})
        try:
            for stage in stages:
                await self._run_stage(run, stage, payload)
        except _Skip as skip:
            await self.runs.finish(run, RunState.SKIPPED, skip_reason=skip.reason)
        except asyncio.CancelledError:
            await self.runs.finish(run, RunState.CANCELLED)
            raise
        except Exception as e:
            run.exc = e
            error = f"{type(e).__name__}: {e}"
            if self._logger is not None:
                self._logger.warning(f"run {run.id} failed in pipeline: {error}")
            await self.runs.finish(run, RunState.FAILED, error=error)
        else:
            await self.runs.finish(run, RunState.SUCCEEDED)
        return run

    async def checkpoint(self, run: Run, stage: str, work: Mapping[str, Any]) -> None:
        """保存一个阶段检查点

        :param run: [Run] 运行，检查点写入其 checkpoint 属性
        :param stage: [str] 管线阶段名
        :param work: [Mapping[str, Any]] 阶段载荷，复制后随检查点保存
        :raises ValueError: stage 不是管线阶段名时抛出
        """
        if stage not in self._stage_index:
            raise ValueError(f"unknown pipeline stage: {stage!r}")
        run.checkpoint = {"stage": stage, "work": dict(work)}
        if self.events is not None:
            await self.events.emit(RunEventType.CHECKPOINT, run.id, {"stage": stage}, source=stage)

    async def before_model(self, run: Run, data: dict[str, Any]) -> bool:
        """分发 BEFORE_MODEL 钩子点，两个优先级窗口都执行，无内核默认处理器

        :param run: [Run] 运行，以只读快照传给处理器
        :param data: [dict[str, Any]] 载荷，就地被采纳的补丁修改
        :return: bool 有处理器请求终止时为 False，调用方应跳过本次模型调用；其余为 True
        """
        snapshot = run.snapshot()
        above = await self.hooks.dispatch(HookPoint.BEFORE_MODEL, data, run=snapshot, above=KERNEL_HOOK_PRIORITY)
        at_most = await self.hooks.dispatch(HookPoint.BEFORE_MODEL, data, run=snapshot, at_most=KERNEL_HOOK_PRIORITY)
        return not (above.stopped or at_most.stopped)

    async def after_model(self, run: Run, data: dict[str, Any]) -> None:
        """分发 AFTER_MODEL 钩子点，两个优先级窗口都执行，无内核默认处理器

        :param run: [Run] 运行，以只读快照传给处理器
        :param data: [dict[str, Any]] 载荷，就地被采纳的补丁修改
        """
        snapshot = run.snapshot()
        await self.hooks.dispatch(HookPoint.AFTER_MODEL, data, run=snapshot, above=KERNEL_HOOK_PRIORITY)
        await self.hooks.dispatch(HookPoint.AFTER_MODEL, data, run=snapshot, at_most=KERNEL_HOOK_PRIORITY)

    def _stages_from(self, resume_at: str | None) -> tuple[Stage, ...]:
        if resume_at is None:
            return self.stages
        if resume_at not in self._stage_index:
            raise ValueError(f"unknown pipeline stage: {resume_at!r}")
        return self.stages[self._stage_index[resume_at] :]

    async def _run_stage(self, run: Run, stage: Stage, work: dict[str, Any]) -> None:
        started = self._clock()
        outcome = OUTCOME_DONE
        try:
            await self.hooks.dispatch(stage.point, work, run=run.snapshot(), above=KERNEL_HOOK_PRIORITY)
            self._check_skip(work)
            if stage.handler is not None:
                reason = await stage.handler(run, work)
                if reason:
                    raise _Skip(str(reason))
            await self.hooks.dispatch(stage.point, work, run=run.snapshot(), at_most=KERNEL_HOOK_PRIORITY)
            self._check_skip(work)
        except _Skip:
            outcome = OUTCOME_SKIPPED
            raise
        except asyncio.CancelledError:
            outcome = OUTCOME_CANCELLED
            raise
        except Exception:
            outcome = OUTCOME_FAILED
            raise
        finally:
            duration = self._clock() - started
            run.stages[stage.name] = duration
            if self.events is not None:
                await self.events.emit(
                    RunEventType.STAGE,
                    run.id,
                    {"stage": stage.name, "duration": round(duration, 4), "outcome": outcome},
                    source=stage.name,
                )

    @staticmethod
    def _check_skip(work: Mapping[str, Any]) -> None:
        reason = work.get(PIPELINE_SKIP_KEY)
        if reason:
            raise _Skip(str(reason))
