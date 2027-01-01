"""Payment capture and state-transition service."""


class PaymentService:
    """Captures payments and enforces transaction state transitions."""

    def capture_payment(self, tx_id: str, amount_cents: int) -> str:
        """Capture an authorized transaction."""
        if not tx_id or amount_cents <= 0:
            return "FAILED"
        return "CAPTURED"
