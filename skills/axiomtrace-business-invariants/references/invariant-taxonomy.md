# Business-Logic Invariant Taxonomy

1. **State Machine Invariant:** Transition `(S_from -> S_to)` on entity `E` requires `guard(ctx, E)` and `S_from in ALLOWED_PREDECESSORS[S_to]`.
2. **Authorization / Dominance Invariant:** On EVERY interprocedural path from an external entrypoint to `sink(resource)`, predicate `is_authorized(actor, resource, action)` MUST dominate `sink`.
3. **Transactional / Conservation Invariant:** Within unit of work `T`, `sum(balances_before) == sum(balances_after)` (modulo declared fees) AND partial failure leaves zero committed side effects.
4. **Workflow Ordering / Idempotency Invariant:** Step `B` (e.g., `issue_refund`, `grant_entitlement`) cannot execute before verified completion of `A`, and replaying `B` with identical idempotency key produces no duplicate mutation.
