from pricing import calculate_effective_discount


def test_normal_discount() -> None:
    assert round(calculate_effective_discount(100.0, 20.0), 4) == 0.2


def test_vip_discount() -> None:
    assert round(calculate_effective_discount(100.0, 10.0, is_vip=True), 4) == 0.2


def test_zero_subtotal_discount() -> None:
    assert calculate_effective_discount(0.0, 0.0) == 0.0
