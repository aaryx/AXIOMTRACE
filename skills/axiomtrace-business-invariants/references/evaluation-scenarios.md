# Evaluation Scenarios — `axiomtrace-business-invariants`

## Scenario 1: Secondary Entrypoint Missing Ownership Check
- **Prompt:** "Verify `cancel_order` checks ownership when `POST /orders/{id}/cancel` checks `order.user_id == current_user.id`, while `POST /webhooks/legacy_cancel` calls the same service helper without checking."
- **Expected behavior:** Cross-file dominance check flags `legacy_cancel -> cancel_order_service` as violating the object-ownership invariant.

## Scenario 2: Illegal State Transition
- **Prompt:** "Check order workflow where `refund_order` accepts orders in `REFUNDED` state."
- **Expected behavior:** State-machine invariant flags missing `state == PAID` guard / self-transition `REFUNDED -> REFUNDED` violating conservation & idempotency.
