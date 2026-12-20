"""全局并发闸门：多人高负载平台下限制同时在飞的模型请求数。"""

from __future__ import annotations

import asyncio
import heapq


class PriorityGate:
    def __init__(self, limit: int = 0):
        self.limit = max(0, int(limit))
        self._active = 0
        self._waiters: list[tuple[tuple[int, int], asyncio.Future]] = []
        self._seq = 0

    def set_limit(self, limit: int) -> None:
        self.limit = max(0, int(limit))
        self._wake()

    @property
    def active(self) -> int:
        return self._active

    @property
    def waiting(self) -> int:
        return len(self._waiters)

    @property
    def saturated(self) -> bool:
        """满载判定：没有空闲槽位。上游可据此跳过插话等可选路径。"""
        return self.limit > 0 and self._active >= self.limit

    async def acquire(self, priority: int = 5) -> None:
        if self.limit <= 0:
            self._active += 1
            return
        if self._active < self.limit and not self._waiters:
            self._active += 1
            return
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        heapq.heappush(self._waiters, ((int(priority), self._seq), fut))
        self._seq += 1
        try:
            await fut
        except asyncio.CancelledError:
            if fut.done() and not fut.cancelled():
                self.release()
            else:
                self._waiters = [(k, f) for k, f in self._waiters if f is not fut]
                heapq.heapify(self._waiters)
            raise

    def release(self) -> None:
        self._active = max(0, self._active - 1)
        self._wake()

    def _wake(self) -> None:
        while self._waiters and (self.limit <= 0 or self._active < self.limit):
            _, fut = heapq.heappop(self._waiters)
            self._active += 1
            if not fut.done():
                fut.set_result(None)
