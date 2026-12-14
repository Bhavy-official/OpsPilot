"""Connection pool configuration for simulated order-service."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PoolSettings:
    max_pool_size: int
    wait_timeout_ms: int
    recycle_on_error: bool


def get_pool_settings() -> PoolSettings:
    # Intentional misconfiguration causing pool exhaustion under burst traffic
    return PoolSettings(max_pool_size=2, wait_timeout_ms=500, recycle_on_error=False)
