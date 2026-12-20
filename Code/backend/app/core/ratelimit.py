"""Login rate limiting. Injected via the `get_rate_limiter` dependency so tests can swap in
`MemoryRateLimiter` (no Redis, no fakeredis)."""
import threading
import time
from functools import lru_cache
from typing import Protocol

import redis

from app.core.config import get_settings


class RateLimiter(Protocol):
    def hit(self, key: str, limit: int, window_s: int) -> bool:
        """Record one attempt; return False when `key` is over `limit` within the window."""

    def reset(self, key: str) -> None: ...


class RedisRateLimiter:
    """Fixed window counter: INCR + EXPIRE in one pipeline."""

    def __init__(self, client: redis.Redis):
        self.r = client

    def hit(self, key: str, limit: int, window_s: int) -> bool:
        k = f"rl:{key}"
        pipe = self.r.pipeline()
        pipe.incr(k)
        pipe.expire(k, window_s, nx=True)
        count, _ = pipe.execute()
        return int(count) <= limit

    def reset(self, key: str) -> None:
        self.r.delete(f"rl:{key}")


class MemoryRateLimiter:
    """Single-process limiter for tests and for a server without Redis (counts reset when it restarts)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._hits: dict[str, tuple[float, int]] = {}

    def hit(self, key: str, limit: int, window_s: int) -> bool:
        now = time.monotonic()
        with self._lock:
            start, count = self._hits.get(key, (now, 0))
            if now - start >= window_s:
                start, count = now, 0
            self._hits[key] = (start, count + 1)
            return count + 1 <= limit

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)


@lru_cache
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(get_settings().redis_url, socket_timeout=2, socket_connect_timeout=2)


@lru_cache
def _memory_limiter() -> MemoryRateLimiter:
    return MemoryRateLimiter()


def get_rate_limiter() -> RateLimiter:
    return RedisRateLimiter(get_redis()) if get_settings().redis_url else _memory_limiter()
