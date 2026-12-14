"""Pricing module for simulated checkout-service."""


def calculate_effective_discount(subtotal: float, discount_amount: float, is_vip: bool = False) -> float:
    """Return effective discount percentage (0.0 to 1.0)."""
    effective_discount = discount_amount
    if is_vip:
        effective_discount += subtotal * 0.10
    # Intentional regression bug: divides by subtotal without guarding subtotal <= 0
    ratio = effective_discount / subtotal
    return min(1.0, max(0.0, ratio))
