"""运行向人请求输入的中转。"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Final

from .constants import CONFIRM_NO_WORDS, CONFIRM_YES_WORDS, INTERACTION_DEFAULT_TIMEOUT_SECS
from .errors import InteractionError
from .events import RunEventLog, RunEventType
from .run import Run, RunManager, RunState

__all__ = [
    "Answerer",
    "InteractionBroker",
    "InteractionError",
    "InteractionKind",
    "InteractionReply",
    "InteractionRequest",
    "PendingInteraction",
]

Answerer = Callable[[Run, "InteractionRequest"], Awaitable["InteractionReply | None"]]

INTERACTION_ANSWERED: Final[str] = "answered"
INTERACTION_TIMEOUT: Final[str] = "timeout"
INTERACTION_CANCELLED: Final[str] = "cancelled"
INTERACTION_UNANSWERED: Final[str] = "unanswered"

_UNANSWERED: Final[object] = object()


class InteractionKind(StrEnum):
    """输入请求的类型

    :attribute CONFIRM: 是/否确认
    :attribute CHOICE: 从若干选项中选一个
    :attribute INPUT: 自由文本
    :attribute FORM: 依次收集多个字段
    """

    CONFIRM = "confirm"
    CHOICE = "choice"
    INPUT = "input"
    FORM = "form"


@dataclass(frozen=True)
class InteractionRequest:
    """输入请求

    :attribute kind: [InteractionKind] 请求类型
    :attribute prompt: [str] 向用户展示的问题
    :attribute choices: [tuple[str, ...]] CHOICE 的选项，按展示顺序排列
    :attribute fields: [tuple[str, ...]] FORM 的字段名，按收集顺序排列
    :attribute timeout: [float | None] 等待超时（秒），None 表示一直等待
    :attribute remind_after: [float] 用户沉默多少秒后提醒一次，0 表示不提醒
    :attribute remind_text: [str] 提醒文案，为空时由入口决定
    :attribute meta: [Mapping[str, Any]] 入口附带的其它信息，原样透传给回答器
    """

    kind: InteractionKind
    prompt: str
    choices: tuple[str, ...] = ()
    fields: tuple[str, ...] = ()
    timeout: float | None = INTERACTION_DEFAULT_TIMEOUT_SECS
    remind_after: float = 0.0
    remind_text: str = ""
    meta: Mapping[str, Any] = field(default_factory=dict)

    def choice_index(self, text: str) -> int | None:
        """把一条文本解析为选项序号

        :param text: [str] 用户输入
        :return: int | None 匹配的选项序号（从 0 起）；输入是序号（从 1 起）或选项全文时匹配，否则为 None
        """
        value = text.strip().lower()
        if not value:
            return None
        for index, choice in enumerate(self.choices):
            if value == str(index + 1) or value == choice.strip().lower():
                return index
        return None

    def accepts(self, text: str) -> bool:
        """判断一条文本是否可作为本请求的回答

        :param text: [str] 入站文本
        :return: bool 可以作为回答时为 True
        """
        value = text.strip().lower()
        if not value:
            return False
        if self.kind is InteractionKind.INPUT:
            return True
        if self.kind is InteractionKind.CONFIRM:
            return value in CONFIRM_YES_WORDS or value in CONFIRM_NO_WORDS
        if self.kind is InteractionKind.CHOICE:
            return self.choice_index(value) is not None
        return False

    def to_dict(self) -> dict[str, Any]:
        """导出为字典

        :return: dict[str, Any] 含 kind、prompt、choices、fields 与 timeout，可直接序列化为 JSON
        """
        return {
            "kind": self.kind.value,
            "prompt": self.prompt,
            "choices": list(self.choices),
            "fields": list(self.fields),
            "timeout": self.timeout,
        }


@dataclass(frozen=True)
class InteractionReply:
    """对输入请求的回答

    :attribute confirmed: [bool | None] CONFIRM 的结果：True 同意、False 拒绝
    :attribute choice: [int | None] CHOICE 选中的选项序号（从 0 起）
    :attribute text: [str] INPUT 的文本，或 CONFIRM 与 CHOICE 的用户原话
    :attribute fields: [Mapping[str, str]] FORM 各字段的回答
    :attribute user_id: [str] 回答者 id
    """

    confirmed: bool | None = None
    choice: int | None = None
    text: str = ""
    fields: Mapping[str, str] = field(default_factory=dict)
    user_id: str = ""


@dataclass(frozen=True)
class PendingInteraction:
    """一个进行中的输入请求

    :attribute id: [str] 请求 id，形如 "<运行 id>:<序号>"
    :attribute run_id: [str] 所属运行 id
    :attribute request: [InteractionRequest] 请求
    :attribute since: [float] 提出时刻的时间戳（秒）
    """

    id: str
    run_id: str
    request: InteractionRequest
    since: float


@dataclass
class _Waiting:
    pending: PendingInteraction
    future: asyncio.Future[object]
    cancelled: bool = False


class InteractionBroker:
    """输入请求的中转

    :ivar runs: [RunManager] 运行管理器，用于 WAITING 与 RUNNING 之间的迁移
    """

    runs: RunManager
    _answerers: dict[str, Answerer | None]
    _waiting: dict[str, _Waiting]
    _seq: int

    def __init__(
        self,
        *,
        runs: RunManager,
        events: RunEventLog | None = None,
        logger: Any = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """初始化中转

        :param runs: [RunManager] 运行管理器
        :param events: [RunEventLog | None] 事件日志 (默认: None，不产生事件)
        :param logger: [Any | None] 日志对象，需提供 warning 方法 (默认: None，不输出日志)
        :param clock: [Callable[[], float] 单调时钟 (默认: time.monotonic)
        """
        self.runs = runs
        self._events = events
        self._logger = logger
        self._clock = clock
        self._answerers = {}
        self._waiting = {}
        self._seq = 0

    def enable(self, run_id: str, answerer: Answerer | None = None) -> None:
        """允许一个运行向人请求输入

        :param run_id: [str] 运行 id
        :param answerer: [Answerer | None] 回答器；None 表示由入口经 resolve 回答 (默认: None)
        """
        self._answerers[run_id] = answerer

    def disable(self, run_id: str) -> None:
        """撤销一个运行请求输入的能力，进行中的请求随之取消

        :param run_id: [str] 运行 id
        """
        self.cancel(run_id, "disabled")
        self._answerers.pop(run_id, None)

    def is_enabled(self, run_id: str) -> bool:
        """判断一个运行能否向人请求输入

        :param run_id: [str] 运行 id
        :return: bool 已登记回答能力时为 True
        """
        return run_id in self._answerers

    def pending(self, run_id: str) -> PendingInteraction | None:
        """查询一个运行进行中的请求

        :param run_id: [str] 运行 id
        :return: PendingInteraction | None 进行中的请求；没有时为 None
        """
        waiting = self._waiting.get(run_id)
        return waiting.pending if waiting is not None else None

    def pending_for(self, chat_key: str, text: str = "", *, user_id: str = "") -> tuple[PendingInteraction, ...]:
        """列出某会话中可由一条消息回答的进行中请求

        :param chat_key: [str] 会话键
        :param text: [str] 待判定的消息文本，空串表示不按文本过滤
        :param user_id: [str] 只返回向该用户提出的请求，空串表示不区分用户 (默认: "")
        :return: tuple[PendingInteraction, ...] 按提出顺序排列
        """
        found: list[tuple[float, PendingInteraction]] = []
        for run_id, waiting in self._waiting.items():
            run = self.runs.get(run_id)
            if run is None or run.chat_key != chat_key:
                continue
            if user_id and run.request.user_id != user_id:
                continue
            if text and not waiting.pending.request.accepts(text):
                continue
            found.append((waiting.pending.since, waiting.pending))
        return tuple(item for _, item in sorted(found, key=lambda pair: (pair[0], pair[1].id)))

    async def ask(self, run: Run, request: InteractionRequest) -> InteractionReply | None:
        """向人请求输入：把运行迁入 WAITING，等待回答或超时后迁回 RUNNING

        :param run: [Run] 处于 RUNNING 的运行
        :param request: [InteractionRequest] 输入请求
        :return: InteractionReply | None 回答；超时、被取消或没有得到回答时为 None
        :raises InteractionError: 该运行已有一个进行中的请求时抛出
        :raises RunStateError: 运行不处于 RUNNING 状态时抛出
        """
        if run.id in self._waiting:
            raise InteractionError(f"run {run.id} already has a pending interaction")
        if run.id not in self._answerers:
            return None
        await self.runs.move(run, RunState.WAITING)
        self._seq += 1
        pending = PendingInteraction(
            id=f"{run.id}:{self._seq}",
            run_id=run.id,
            request=request,
            since=self._clock(),
        )
        waiting = _Waiting(pending=pending, future=asyncio.get_running_loop().create_future())
        self._waiting[run.id] = waiting
        answerer = self._answerers[run.id]
        await self._emit(
            RunEventType.INTERACTION,
            run.id,
            {**request.to_dict(), "interaction_id": pending.id},
        )
        driver = asyncio.ensure_future(self._drive(answerer, run, request, waiting)) if answerer else None
        outcome = INTERACTION_UNANSWERED
        torn_down = False
        try:
            result = await asyncio.wait_for(asyncio.shield(waiting.future), timeout=request.timeout)
            if isinstance(result, InteractionReply):
                outcome = INTERACTION_ANSWERED
                return result
            return None
        except TimeoutError:
            outcome = INTERACTION_TIMEOUT
            return None
        except asyncio.CancelledError:
            torn_down = True
            raise
        finally:
            if driver is not None and not driver.done():
                driver.cancel()
            self._waiting.pop(run.id, None)
            if torn_down or waiting.cancelled:
                outcome = INTERACTION_CANCELLED
            await self._emit(
                RunEventType.INTERACTION_RESOLVED,
                run.id,
                {"interaction_id": pending.id, "outcome": outcome},
            )
            if run.state is RunState.WAITING and not torn_down:
                await self.runs.move(run, RunState.RUNNING)

    def resolve(self, run_id: str, reply: InteractionReply) -> bool:
        """回答一个进行中的请求

        :param run_id: [str] 运行 id
        :param reply: [InteractionReply] 回答
        :return: bool 该运行有进行中的请求且尚未了结时为 True
        """
        waiting = self._waiting.get(run_id)
        if waiting is None or waiting.future.done():
            return False
        waiting.future.set_result(reply)
        return True

    def cancel(self, run_id: str, reason: str = "") -> bool:
        """取消一个进行中的请求：请求立即不再可被回答，等待方随后得到 None，运行回到 RUNNING

        :param run_id: [str] 运行 id
        :param reason: [str] 取消原因，仅用于日志 (默认: "")
        :return: bool 该运行有进行中的请求且尚未了结时为 True
        """
        waiting = self._waiting.get(run_id)
        if waiting is None or waiting.future.done():
            return False
        waiting.cancelled = True
        waiting.future.set_result(_UNANSWERED)
        self._waiting.pop(run_id, None)
        if reason and self._logger is not None:
            self._logger.debug(f"interaction {waiting.pending.id} cancelled: {reason}")
        return True

    async def _drive(
        self,
        answerer: Answerer,
        run: Run,
        request: InteractionRequest,
        waiting: _Waiting,
    ) -> None:
        try:
            reply = await answerer(run, request)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            if self._logger is not None:
                self._logger.warning(f"interaction {waiting.pending.id} answerer failed: {type(e).__name__}: {e}")
            reply = None
        if not waiting.future.done():
            waiting.future.set_result(reply if reply is not None else _UNANSWERED)

    async def _emit(self, type: RunEventType, run_id: str, data: Mapping[str, Any]) -> None:
        if self._events is not None:
            await self._events.emit(type, run_id, data)
