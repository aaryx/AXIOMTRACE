"""FastAPI checkout & refund route handlers linking cross-file domain services."""

from fastapi import APIRouter

from app.auth import verify_session_and_tenant
from app.inventory import InventoryService
from app.payments import PaymentService
from app.refunds import issue_refund

router = APIRouter()


@router.post("/orders/confirm")
def confirm_order(
    actor_tenant: str,
    owner_tenant: str,
    sku: str,
    qty: int,
    tx_id: str,
    inv_svc: InventoryService,
    pay_svc: PaymentService,
) -> str:
    """Confirm order after tenant verification, inventory reservation, and payment capture."""
    if not verify_session_and_tenant(actor_tenant, owner_tenant):
        return "FORBIDDEN"
    if not inv_svc.reserve_stock(sku, qty):
        return "OUT_OF_STOCK"
    return pay_svc.capture_payment(tx_id, qty * 100)


@router.post("/orders/refund")
def refund_order(
    actor_tenant: str,
    owner_tenant: str,
    tx_id: str,
    cents: int,
    pay_svc: PaymentService,
) -> str:
    """Issue order refund after tenant check."""
    if not verify_session_and_tenant(actor_tenant, owner_tenant):
        return "FORBIDDEN"
    return issue_refund(pay_svc, tx_id, cents)
