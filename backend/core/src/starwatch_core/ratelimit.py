"""进程内滑动窗口限流。足够挡住误操作，不替代网关。"""

from __future__ import annotations

import asyncio
import time
from collections import deque

_PRUNE_INTERVAL_OPS = 256


class RateLimiter:
    """按键统计一个时间窗内的请求次数，并定期清理过期键避免内存泄漏。"""

    def __init__(self, limit: int, window_seconds: int) -> None:
        """创建限流器。

        Args:
            limit: 窗口内允许的请求数。小于等于 0 时不限制。
            window_seconds: 窗口长度，单位秒。
        """
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()
        self._ops = 0

    async def allow(self, key: str) -> bool:
        """记录一次访问。返回是否放行。"""
        if self.limit <= 0:
            return True
        now = time.monotonic()
        cutoff = now - self.window_seconds
        async with self._lock:
            self._ops += 1
            if self._ops >= _PRUNE_INTERVAL_OPS:
                self._ops = 0
                self._prune(cutoff)
            bucket = self._hits.get(key)
            if bucket is None:
                bucket = deque()
                self._hits[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                return False
            bucket.append(now)
            return True

    def _prune(self, cutoff: float) -> None:
        """删除所有窗口内已无记录的键。"""
        stale = [k for k, bucket in self._hits.items() if not bucket or bucket[-1] <= cutoff]
        for key in stale:
            del self._hits[key]
