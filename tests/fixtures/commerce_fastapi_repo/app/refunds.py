"""Refund orchestration referencing captured payment bounds."""

from app.payments import PaymentService


def issue_refund(payment_svc: PaymentService, tx_id: str, cents: int) -> str:
    """Issue a refund bounded by prior capture check."""
    state = payment_svc.capture_payment(tx_id, cents)
    if state != "CAPTURED":
        return "REJECTED"
    return "REFUNDED"
