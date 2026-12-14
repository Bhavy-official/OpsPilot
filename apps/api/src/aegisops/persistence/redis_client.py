"""Redis abstraction for deduplication, rate limiting, and event coordination."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import redis

from aegisops.config import get_settings


class CoordinationStore(Protocol):
    """Protocol for deduplication and rate limiting backends."""

    @property
    def backend_name(self) -> str: ...

    def get(self, key: str) -> str | None: ...

    def set_if_absent(self, key: str, value: str, ttl_seconds: int) -> bool: ...

    def check_rate_limit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]: ...

    def flush_prefix(self, prefix: str) -> int: ...


@dataclass
class _Entry:
    value: str
    expires_at: float


class InMemoryCoordinationStore:
    """Thread-safe in-memory store used when REDIS_URL=memory:// or in unit tests."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._kv: dict[str, _Entry] = {}
        self._counters: dict[str, tuple[int, float]] = {}

    @property
    def backend_name(self) -> str:
        return "memory"

    def _purge_if_expired(self, key: str, now: float) -> None:
        entry = self._kv.get(key)
        if entry and entry.expires_at <= now:
            del self._kv[key]

    def get(self, key: str) -> str | None:
        now = time.monotonic()
        with self._lock:
            self._purge_if_expired(key, now)
            entry = self._kv.get(key)
            return entry.value if entry else None

    def set_if_absent(self, key: str, value: str, ttl_seconds: int) -> bool:
        now = time.monotonic()
        with self._lock:
            self._purge_if_expired(key, now)
            if key in self._kv:
                return False
            self._kv[key] = _Entry(value=value, expires_at=now + ttl_seconds)
            return True

    def check_rate_limit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        with self._lock:
            count, reset_at = self._counters.get(key, (0, now + window_seconds))
            if now >= reset_at:
                count = 0
                reset_at = now + window_seconds
            count += 1
            self._counters[key] = (count, reset_at)
            remaining = max(0, limit - count)
            return count <= limit, remaining

    def flush_prefix(self, prefix: str) -> int:
        with self._lock:
            kv_keys = [k for k in self._kv if k.startswith(prefix)]
            for k in kv_keys:
                del self._kv[k]
            ctr_keys = [k for k in self._counters if k.startswith(prefix)]
            for k in ctr_keys:
                del self._counters[k]
            return len(kv_keys) + len(ctr_keys)


class RedisCoordinationStore:
    """Real Redis backend using redis-py."""

    def __init__(self, redis_url: str) -> None:
        self._client = redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=2.0)

    @property
    def backend_name(self) -> str:
        return "redis"

    def ping(self) -> bool:
        return bool(self._client.ping())

    def get(self, key: str) -> str | None:
        val = self._client.get(key)
        return str(val) if val is not None else None

    def set_if_absent(self, key: str, value: str, ttl_seconds: int) -> bool:
        return bool(self._client.set(key, value, ex=ttl_seconds, nx=True))

    def check_rate_limit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        pipe = self._client.pipeline()
        pipe.incr(key)
        pipe.expire(key, window_seconds, nx=True)
        count, _ = pipe.execute()
        count_int = int(count)
        return count_int <= limit, max(0, limit - count_int)

    def flush_prefix(self, prefix: str) -> int:
        keys = list(self._client.scan_iter(match=f"{prefix}*"))
        if not keys:
            return 0
        return int(self._client.delete(*keys))


@lru_cache(maxsize=2)
def get_coordination_store(redis_url: str | None = None) -> CoordinationStore:
    url = redis_url or get_settings().redis_url
    if not url or url.startswith("memory://"):
        return InMemoryCoordinationStore()
    store = RedisCoordinationStore(url)
    try:
        store.ping()
        return store
    except redis.RedisError:
        # Graceful fallback in local dev if Redis is temporarily unavailable
        return InMemoryCoordinationStore()
