from pool_config import get_pool_settings


def test_pool_settings_support_concurrency() -> None:
    cfg = get_pool_settings()
    assert cfg.max_pool_size >= 16
    assert cfg.wait_timeout_ms >= 2000
    assert cfg.recycle_on_error is True


def test_pool_settings_positive_values() -> None:
    cfg = get_pool_settings()
    assert cfg.max_pool_size > 0
    assert cfg.wait_timeout_ms > 0
