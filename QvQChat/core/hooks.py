"""管线钩子点与钩子分发器。"""

from __future__ import annotations

import asyncio
import inspect
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from ._parsing import Parser
from .constants import HOOK_FAILURE_LOG_COOLDOWN_SECS, HOOK_STOP_KEY, HOOK_TIMEOUT_SECS
from .errors import ContributionError

__all__ = [
    "DispatchOutcome",
    "HandlerOutcome",
    "HookContext",
    "HookDispatcher",
    "HookHandler",
    "HookPoint",
    "HookResult",
    "HookSpec",
    "RegisteredHook",
]


class HookPoint(StrEnum):
    """管线钩子点"""

    INBOUND = "message.inbound"
    GATE = "run.gate"
    PREPARE = "run.prepare"
    TOOLS = "run.tools"
    BEFORE_MODEL = "run.before_model"
    AFTER_MODEL = "run.after_model"
    FINALIZE = "run.finalize"
    DELIVER = "run.deliver"

    @classmethod
    def parse(cls, value: Any) -> HookPoint:
        """解析钩子点名

        :param value: [Any] 钩子点名，取值为 HookPoint 或 str
        :return: HookPoint 对应的钩子点
        :raises ValueError: value 不是已定义的钩子点时抛出
        """
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip())
        except ValueError:
            raise ValueError(f"unknown hook point: {value!r}") from None


HookHandler = Callable[["HookContext"], Any]


@dataclass(frozen=True)
class HookSpec:
    """钩子贡献

    :attribute point: [HookPoint] 挂接的钩子点
    :attribute handler: [HookHandler | None] 进程内处理器，调用形态为 handler(context)
    :attribute module: [str] 远程处理器所属的模块名，进程内处理器为空串
    :attribute service: [str] 远程处理器对应的模块服务名，进程内处理器为空串
    :attribute priority: [int] 优先级，数值大的先执行
    :attribute timeout: [float | None] 单次调用超时（秒），None 表示使用内核默认超时
    """

    point: HookPoint
    handler: HookHandler | None = None
    module: str = ""
    service: str = ""
    priority: int = 0
    timeout: float | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, module: str = "") -> HookSpec:
        """从字典构造钩子贡献并校验

        :param data: [Mapping[str, Any] 钩子字段，键名与本类属性名一致，不含 handler
        :param module: [str] 远程处理器所属的模块名 (默认: "")
        :return: HookSpec 校验通过的钩子贡献
        :raises ContributionError: 钩子点未知、字段缺失或取值不合法时抛出
        """
        if not isinstance(data, Mapping):
            raise ContributionError(f"hook must be a mapping, got {type(data).__name__}")
        Parser.reject_unknown(data, "hook", ("point service priority timeout"))
        try:
            point = HookPoint.parse(data.get("point"))
        except ValueError as e:
            raise ContributionError(str(e)) from None
        return cls(
            point=point,
            module=module,
            service=Parser.text(data.get("service"), "hook service", allow_empty=not module),
            priority=Parser.integer(data.get("priority"), f"hook {point.value}: priority", 0),
            timeout=Parser.positive_number(data.get("timeout"), f"hook {point.value}: timeout"),
        )


@dataclass(frozen=True)
class HookContext:
    """钩子处理器的入参

    :attribute point: [HookPoint] 触发的钩子点
    :attribute extension_id: [str] 当前处理器的所属扩展 id
    :attribute data: [Mapping[str, Any]] 钩子点载荷快照
    :attribute run: [Mapping[str, Any] | None] 所属运行的只读快照，运行创建前的钩子点为 None
    """

    point: HookPoint
    extension_id: str
    data: Mapping[str, Any]
    run: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class HookResult:
    """钩子处理器的返回值

    :attribute patch: [Mapping[str, Any]] 对载荷的修改，按键覆盖原值
    :attribute stop: [bool] 为 True 时终止分发，其后的处理器不再执行
    """

    patch: Mapping[str, Any] = field(default_factory=dict)
    stop: bool = False


@dataclass(frozen=True)
class HandlerOutcome:
    """单个钩子处理器的调用结果

    :attribute extension_id: [str] 处理器的所属扩展 id
    :attribute ok: [bool] 是否执行成功
    :attribute patch: [Mapping[str, Any]] 处理器提交并被采纳的修改，未提交时为空
    :attribute stop: [bool] 处理器是否请求终止分发
    :attribute error: [str] 失败原因，成功时为空串
    :attribute duration: [float] 执行耗时（秒）
    """

    extension_id: str
    ok: bool
    patch: Mapping[str, Any] = field(default_factory=dict)
    stop: bool = False
    error: str = ""
    duration: float = 0.0


@dataclass(frozen=True)
class DispatchOutcome:
    """一次钩子分发的结果

    :attribute point: [HookPoint] 分发的钩子点
    :attribute handlers: [tuple[HandlerOutcome, ...]] 各处理器的调用结果，按执行顺序排列
    :attribute stopped: [bool] 分发是否被终止
    """

    point: HookPoint
    handlers: tuple[HandlerOutcome, ...] = ()
    stopped: bool = False

    @property
    def failures(self) -> tuple[HandlerOutcome, ...]:
        """执行失败的处理器结果

        :return: tuple[HandlerOutcome, ...] ok 为 False 的调用结果，按执行顺序排列
        """
        return tuple(item for item in self.handlers if not item.ok)


@dataclass(frozen=True)
class RegisteredHook:
    """已登记的钩子处理器

    :attribute owner: [str] 所属扩展 id
    :attribute spec: [HookSpec] 钩子贡献
    """

    owner: str
    spec: HookSpec


@dataclass
class _FailureCounter:
    count: int = 0
    last_warned: float = 0.0


@dataclass
class _Entry:
    owner: str
    spec: HookSpec
    seq: int


class HookDispatcher:
    """钩子分发器"""

    def __init__(
        self,
        *,
        logger: Any = None,
        clock: Callable[[], float] = time.monotonic,
        default_timeout: float = HOOK_TIMEOUT_SECS,
        failure_log_cooldown: float = HOOK_FAILURE_LOG_COOLDOWN_SECS,
    ) -> None:
        """初始化分发器

        :param logger: [Any | None] 日志对象，需提供 warning 与 debug 方法 (默认: None)
        :param clock: [Callable[[], float]] 单调时钟，用于计时与失败节流 (默认: time.monotonic)
        :param default_timeout: [float] 处理器未声明 timeout 时使用的调用超时（秒）
            (默认: HOOK_TIMEOUT_SECS)
        :param failure_log_cooldown: [float] 同一扩展同一钩子点的失败告警间隔（秒）
            (默认: HOOK_FAILURE_LOG_COOLDOWN_SECS)
        """
        self._table: dict[HookPoint, list[_Entry]] = {point: [] for point in HookPoint}
        self._logger = logger
        self._clock = clock
        self._default_timeout = default_timeout
        self._failure_log_cooldown = failure_log_cooldown
        self._failures: dict[tuple[str, HookPoint], _FailureCounter] = {}
        self._seq = 0

    def register(self, spec: HookSpec, *, owner: str) -> None:
        """登记钩子处理器

        :param spec: [HookSpec] 钩子贡献；其 handler 为 None 时不登记
        :param owner: [str] 所属扩展 id
        """
        if spec.handler is None:
            return
        self._seq += 1
        entries = self._table[spec.point]
        entries.append(_Entry(owner=owner, spec=spec, seq=self._seq))
        entries.sort(key=lambda entry: (-entry.spec.priority, entry.seq))

    def unregister_by_owner(self, owner: str) -> int:
        """回收某扩展登记的全部钩子处理器

        :param owner: [str] 扩展 id
        :return: int 被移除的处理器数量
        """
        removed = 0
        for point, entries in self._table.items():
            before = len(entries)
            self._table[point] = [entry for entry in entries if entry.owner != owner]
            removed += before - len(self._table[point])
        self._failures = {key: value for key, value in self._failures.items() if key[0] != owner}
        return removed

    def clear(self) -> None:
        """回收全部钩子处理器"""
        for point in self._table:
            self._table[point] = []
        self._failures.clear()

    def handlers(self, point: HookPoint | str) -> tuple[RegisteredHook, ...]:
        """列出某钩子点上已登记的处理器

        :param point: [HookPoint | str] 钩子点
        :return: tuple[RegisteredHook, ...] 按执行顺序排列
        """
        hook_point = HookPoint.parse(point)
        return tuple(RegisteredHook(owner=entry.owner, spec=entry.spec) for entry in self._table[hook_point])

    def owners(self, point: HookPoint | str) -> tuple[str, ...]:
        """列出在某钩子点上登记了处理器的扩展

        :param point: [HookPoint | str] 钩子点
        :return: tuple[str, ...] 扩展 id，按首次登记顺序排列
        """
        seen: dict[str, None] = {}
        for registered in self.handlers(point):
            seen.setdefault(registered.owner)
        return tuple(seen)

    def has_handlers(self, point: HookPoint | str) -> bool:
        """判断某钩子点是否有已登记的处理器

        :param point: [HookPoint | str] 钩子点
        :return: bool 存在处理器时为 True
        """
        return bool(self._table[HookPoint.parse(point)])

    async def dispatch(
        self,
        point: HookPoint | str,
        data: dict[str, Any],
        *,
        run: Mapping[str, Any] | None = None,
        above: int | None = None,
        at_most: int | None = None,
    ) -> DispatchOutcome:
        """向某钩子点的处理器分发载荷

        :param point: [HookPoint | str] 钩子点
        :param data: [dict[str, Any]] 载荷，就地被采纳的补丁修改
        :param run: [Mapping[str, Any] | None] 所属运行的只读快照 (默认: None)
        :param above: [int | None] 只执行 priority 大于该值的处理器 (默认: None，不限)
        :param at_most: [int | None] 只执行 priority 不大于该值的处理器 (默认: None，不限)
        :return: DispatchOutcome 分发结果
        """
        hook_point = HookPoint.parse(point)
        entries = [
            entry
            for entry in self._table[hook_point]
            if (above is None or entry.spec.priority > above) and (at_most is None or entry.spec.priority <= at_most)
        ]
        if not entries:
            return DispatchOutcome(point=hook_point)
        outcomes: list[HandlerOutcome] = []
        stopped = False
        for entry in entries:
            outcome = await self._invoke(entry, hook_point, data, run)
            outcomes.append(outcome)
            if outcome.ok:
                data.update(outcome.patch)
                if outcome.stop:
                    stopped = True
                    break
        return DispatchOutcome(point=hook_point, handlers=tuple(outcomes), stopped=stopped)

    async def _invoke(
        self,
        entry: _Entry,
        point: HookPoint,
        data: Mapping[str, Any],
        run: Mapping[str, Any] | None,
    ) -> HandlerOutcome:
        started = self._clock()
        context = HookContext(point=point, extension_id=entry.owner, data=dict(data), run=run)
        timeout = entry.spec.timeout if entry.spec.timeout else self._default_timeout
        try:
            raw = await asyncio.wait_for(self._call(entry.spec.handler, context), timeout=timeout)
            patch, stop = self._interpret(raw)
        except TimeoutError:
            return self._failed(entry.owner, point, f"timeout after {timeout:g}s", started)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            return self._failed(entry.owner, point, f"{type(e).__name__}: {e}", started)
        duration = self._clock() - started
        if patch is None:
            return self._failed(
                entry.owner,
                point,
                f"unsupported return type {type(raw).__name__}; expected dict or HookResult",
                started,
            )
        return HandlerOutcome(extension_id=entry.owner, ok=True, patch=patch, stop=stop, duration=duration)

    @staticmethod
    async def _call(handler: Any, context: HookContext) -> Any:
        if inspect.iscoroutinefunction(handler):
            return await handler(context)
        result = await asyncio.to_thread(handler, context)
        if inspect.isawaitable(result):
            result = await result
        return result

    @staticmethod
    def _interpret(raw: Any) -> tuple[Mapping[str, Any] | None, bool]:
        if raw is None:
            return {}, False
        if isinstance(raw, HookResult):
            if not isinstance(raw.patch, Mapping):
                return None, False
            return dict(raw.patch), bool(raw.stop)
        if isinstance(raw, Mapping):
            stop = bool(raw.get(HOOK_STOP_KEY))
            return {key: value for key, value in raw.items() if key != HOOK_STOP_KEY}, stop
        return None, False

    def _failed(self, owner: str, point: HookPoint, error: str, started: float) -> HandlerOutcome:
        now = self._clock()
        counter = self._failures.setdefault((owner, point), _FailureCounter())
        counter.count += 1
        message = f"hook {point.value} failed [{owner}] ({counter.count}x): {error}"
        if self._logger is None:
            return HandlerOutcome(extension_id=owner, ok=False, error=error, duration=now - started)
        if now - counter.last_warned >= self._failure_log_cooldown:
            counter.last_warned = now
            self._logger.warning(message)
        else:
            self._logger.debug(message)
        return HandlerOutcome(extension_id=owner, ok=False, error=error, duration=now - started)
