"""数据导出任务：后台执行，按任务号查询进度与领取成品。"""

from __future__ import annotations

import asyncio
import time
import threading
import uuid
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from ..shared.constants import EXPORT_MEASURED_ETA_PROGRESS

__all__ = [
    "ACTIVE_STATUSES",
    "STATUS_CANCELLED",
    "STATUS_DONE",
    "STATUS_FAILED",
    "STATUS_QUEUED",
    "STATUS_RUNNING",
    "ExportJob",
    "ExportJobs",
    "ExportProgress",
]

STATUS_QUEUED = "queued"
STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"

ACTIVE_STATUSES = frozenset({STATUS_QUEUED, STATUS_RUNNING})

class ExportProgress:
    """导出工作回报的阶段与进度；由工作协程或 worker 线程写入，接口层读取。"""

    def __init__(self) -> None:
        self.stage = "scan"
        self.progress = 0.0
        self.eta_total: float | None = None
        self.files = 0
        self.bytes = 0
        self.cancelled = threading.Event()

    def report(self, stage: str, progress: float, **extra: Any) -> None:
        """更新阶段与进度。

        :param stage: [str] 阶段名
        :param progress: [float] 0 到 1 的进度
        :param extra: 写入本对象的附加字段（eta_total、files、bytes）
        """
        self.stage = stage
        self.progress = min(1.0, max(0.0, float(progress)))
        for name, value in extra.items():
            setattr(self, name, value)


@dataclass
class ExportJob:
    """一次导出任务及其成品。"""

    id: str
    name: str
    media_type: str
    created_at: float
    status: str = STATUS_QUEUED
    progress: ExportProgress = field(default_factory=ExportProgress)
    started_at: float = 0.0
    finished_at: float = 0.0
    finished_ts: float = 0.0
    size: int = 0
    error: str = ""
    data: bytes = b""
    task: Any = None

    def view(self, now: float, ttl: float) -> dict:
        """任务对外的状态字段。

        :param now: [float] 当前单调时钟读数
        :param ttl: [float] 成品保留秒数
        :return: [dict] 状态字段；运行中附带预计剩余秒数，已完成附带过期时刻（Unix 秒）
        """
        state = self.progress
        eta: float | None = None
        if self.status == STATUS_RUNNING:
            elapsed = max(0.0, now - self.started_at)
            if state.progress >= EXPORT_MEASURED_ETA_PROGRESS:
                eta = elapsed * (1.0 - state.progress) / state.progress
            elif state.eta_total is not None:
                eta = max(0.0, state.eta_total - elapsed)
        return {
            "id": self.id,
            "name": self.name,
            "media_type": self.media_type,
            "status": self.status,
            "stage": state.stage,
            "progress": round(state.progress, 3),
            "eta_secs": round(eta, 1) if eta is not None else None,
            "files": state.files,
            "bytes": state.bytes,
            "size": self.size,
            "error": self.error,
            "created_at": self.created_at,
            "expires_at": self.finished_ts + ttl if self.status == STATUS_DONE else 0.0,
        }


class ExportJobs:
    """导出任务运行器：一次执行一个任务，成品在保留期内可领取。

    :param ttl: [float] 成品保留秒数
    :param max_keep: [int] 保留的已结束任务数上限
    :param spawn: [Callable[[Awaitable], Any]] 创建后台任务的方式，返回任务句柄
    :param clock: [Callable[[], float]] 单调时钟
    """

    def __init__(
        self,
        *,
        ttl: float,
        max_keep: int,
        spawn: Callable[[Awaitable[Any]], Any] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl = ttl
        self._max_keep = max_keep
        self._spawn = spawn or asyncio.ensure_future
        self._clock = clock
        self._jobs: dict[str, ExportJob] = {}
        self._lock = asyncio.Lock()

    def view(self, job_id: str) -> dict | None:
        """单个任务的状态；不存在或已清理返回 None。

        :param job_id: [str] 任务号
        :return: dict | None 状态字段
        """
        self._prune()
        job = self._jobs.get(job_id)
        return job.view(self._clock(), self._ttl) if job is not None else None

    def views(self) -> list[dict]:
        """未结束的任务在前，其余按创建时间倒序。

        :return: list[dict] 全部任务的状态字段
        """
        self._prune()
        now = self._clock()
        ordered = sorted(
            self._jobs.values(),
            key=lambda item: (item.status in ACTIVE_STATUSES, item.created_at),
            reverse=True,
        )
        return [job.view(now, self._ttl) for job in ordered]

    def take(self, job_id: str) -> ExportJob | None:
        """领取成品。

        :param job_id: [str] 任务号
        :return: ExportJob | None 任务对象（data 为成品字节）；任务未完成或已过保留期返回 None
        """
        job = self._jobs.get(job_id)
        if job is None or job.status != STATUS_DONE:
            return None
        if self._clock() - job.finished_at > self._ttl:
            return None
        return job

    async def submit(self, name: str, media_type: str, work: Callable[[ExportProgress], Awaitable[bytes]]) -> dict:
        """登记并启动一个导出任务。

        :param name: [str] 下载文件名
        :param media_type: [str] 成品 MIME 类型
        :param work: [Callable[[ExportProgress], Awaitable[bytes]] 产出成品字节的工作协程
        :return: [dict] 任务状态
        """
        self._prune()
        job = ExportJob(
            id=uuid.uuid4().hex[:12], name=name, media_type=media_type, created_at=time.time()
        )
        self._jobs[job.id] = job
        job.task = self._spawn(self._run(job, work))
        return self.view(job.id) or {}

    def cancel(self, job_id: str) -> bool:
        """取消未结束的任务，或丢弃已完成任务的成品。

        :param job_id: [str] 任务号
        :return: [bool] 任务存在时为 True
        """
        job = self._jobs.get(job_id)
        if job is None:
            return False
        if job.status not in ACTIVE_STATUSES:
            self._jobs.pop(job_id, None)
            return True
        job.progress.cancelled.set()
        self._finish(job, STATUS_CANCELLED)
        if job.task is not None:
            job.task.cancel()
        return True

    def _prune(self) -> None:
        now = self._clock()
        for job_id, job in list(self._jobs.items()):
            if job.status not in ACTIVE_STATUSES and job.finished_at and now - job.finished_at > self._ttl:
                self._jobs.pop(job_id, None)
        finished = sorted(
            (job for job in self._jobs.values() if job.status not in ACTIVE_STATUSES), key=lambda item: item.finished_at
        )
        for job in finished[: max(0, len(finished) - self._max_keep)]:
            self._jobs.pop(job.id, None)

    def _finish(self, job: ExportJob, status: str, error: str = "") -> None:
        job.status = status
        job.error = error
        job.finished_at = self._clock()
        job.finished_ts = time.time()

    async def _run(self, job: ExportJob, work: Callable[[ExportProgress], Awaitable[bytes]]) -> None:
        try:
            async with self._lock:
                if job.status != STATUS_QUEUED:
                    return
                job.status = STATUS_RUNNING
                job.started_at = self._clock()
                try:
                    job.data = await work(job.progress)
                except Exception as e:
                    self._finish(job, STATUS_FAILED, str(e) or type(e).__name__)
                    return
                job.size = len(job.data)
                self._finish(job, STATUS_DONE)
                job.progress.report("done", 1.0)
        except asyncio.CancelledError:
            if job.status in ACTIVE_STATUSES:
                self._finish(job, STATUS_CANCELLED)
            raise
