"""Synthetic FastAPI-style router definitions for ingestion/parsing validation."""

from __future__ import annotations

from app.auth import get_current_user, require_tenant_access
from app.services import OrderService, OrderStatus


class FakeRouter:
    def post(self, path: str):  # type: ignore[no-untyped-def]
        return lambda fn: fn

    def get(self, path: str):  # type: ignore[no-untyped-def]
        return lambda fn: fn


router = FakeRouter()
_svc = OrderService()


@router.post("/orders/{order_id}/confirm")
def post_confirm_order(order_id: str, sku: str, qty: int, resource_tenant: str) -> str:
    actor = get_current_user()
    require_tenant_access(actor, resource_tenant)
    status = _svc.confirm_order(order_id, sku, qty)
    return status.value


@router.post("/payments/{tx_key}/refund")
def post_refund(tx_key: str, captured: int, refund: int) -> dict[str, int]:
    remaining = _svc.apply_transaction(tx_key, captured, refund)
    return {"remaining": remaining}


@router.get("/orders/{order_id}/ship")
def ship_order(order_id: str) -> OrderStatus:
    return _svc.transition_order(order_id, OrderStatus.SHIPPED)
