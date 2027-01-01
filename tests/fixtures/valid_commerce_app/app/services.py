"""Synthetic inventory, checkout, payment, refund, and idempotency workflow services."""

from __future__ import annotations

from enum import StrEnum


class OrderStatus(StrEnum):
    CREATED = "CREATED"
    RESERVED = "RESERVED"
    CONFIRMED = "CONFIRMED"
    PAID = "PAID"
    SHIPPED = "SHIPPED"
    CANCELLED = "CANCELLED"


class OrderService:
    def __init__(self) -> None:
        self.inventory: dict[str, int] = {"sku-1": 10}
        self.orders: dict[str, OrderStatus] = {}
        self.applied_txs: set[str] = set()

    def reserve_inventory(self, sku: str, qty: int) -> bool:
        available = self.inventory.get(sku, 0)
        if qty <= 0 or available < qty:
            return False
        self.inventory[sku] = available - qty
        return True

    def confirm_order(self, order_id: str, sku: str, qty: int) -> OrderStatus:
        if not self.reserve_inventory(sku, qty):
            raise ValueError("Inventory reservation required")
        self.orders[order_id] = OrderStatus.CONFIRMED
        return OrderStatus.CONFIRMED

    def transition_order(self, order_id: str, target: OrderStatus) -> OrderStatus:
        current = self.orders.get(order_id, OrderStatus.CREATED)
        if current == OrderStatus.CANCELLED and target == OrderStatus.SHIPPED:
            raise ValueError("Cancelled order cannot transition to SHIPPED")
        self.orders[order_id] = target
        return target

    def apply_transaction(self, tx_key: str, captured: int, refund: int) -> int:
        if tx_key in self.applied_txs:
            raise ValueError("Duplicate transaction")
        if refund < 0 or refund > captured:
            raise ValueError("Refund exceeds captured payment")
        self.applied_txs.add(tx_key)
        return captured - refund
