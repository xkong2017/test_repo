import asyncio
import time
from collections import deque
from threading import Lock


class RateLimiter:
    """Token-bucket rate limiter for async and sync contexts."""

    def __init__(self, calls_per_minute: int = 60):
        self.calls_per_minute = calls_per_minute
        self._interval = 60.0 / calls_per_minute
        self._timestamps: deque = deque()
        self._lock = Lock()

    def _cleanup(self):
        cutoff = time.monotonic() - 60.0
        while self._timestamps and self._timestamps[0] < cutoff:
            self._timestamps.popleft()

    def acquire_sync(self):
        while True:
            with self._lock:
                self._cleanup()
                if len(self._timestamps) < self.calls_per_minute:
                    self._timestamps.append(time.monotonic())
                    return
                wait = 60.0 - (time.monotonic() - self._timestamps[0])
            time.sleep(max(wait, 0.05))

    async def acquire(self):
        while True:
            with self._lock:
                self._cleanup()
                if len(self._timestamps) < self.calls_per_minute:
                    self._timestamps.append(time.monotonic())
                    return
                wait = 60.0 - (time.monotonic() - self._timestamps[0])
            await asyncio.sleep(max(wait, 0.05))


class SemaphorePool:
    """Limits concurrent async tasks."""

    def __init__(self, max_concurrent: int):
        self._sem = asyncio.Semaphore(max_concurrent)

    async def __aenter__(self):
        await self._sem.acquire()
        return self

    async def __aexit__(self, *_):
        self._sem.release()
