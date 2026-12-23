# AXIOMTRACE Invariant Specification & Preliminary DSL Design

## 1. Comparative Evaluation of Specification Formats

| Approach | Strengths | Weaknesses | Verdict |
| :--- | :--- | :--- | :--- |
| **A. YAML Declarative Spec** | Human-readable, diff-friendly in Git PRs, strict Pydantic/JSON-Schema validation, zero code execution | Requires disciplined expression grammar for predicates | **SELECTED (Primary Format)** |
| **B. Dedicated Textual DSL** | Compact syntax for formal researchers | High tooling/IDE friction, custom parser maintenance before proving value | Deferred (can compile to identical AST later) |
| **C. Typed JSON Spec** | Trivial machine validation & IDE schema autocomplete | Poor human readability/commenting in PR reviews | **Supported as Canonical Serialized Form** (1:1 YAML↔JSON) |
| **D. Python Invariant Contracts** | Familiar to Python devs | **Security Violation:** Parsing/evaluating Python contracts risks code execution on untrusted repos | **REJECTED for Untrusted Input** |

## 2. Candidate Specification Model & Preliminary Grammar

Every invariant file conforms to `schema_version: 1` and is validated statically into Pydantic models. **No parser code is implemented in Mission 01.**

```ebnf
SpecFile        := "schema_version:" "1" EntityBlock* InvariantBlock+
Invariant       := id kind severity scope bounds assumptions rule evidence
Kind            := "precondition" | "postcondition" | "state_transition"
                 | "ordering" | "authorization" | "ownership"
                 | "uniqueness" | "quantitative"
Rule            := StateTransitionRule | AuthRule | OrderingRule | QuantitativeRule | UniquenessRule
Expr            := Ident | Literal | AttrAccess | BinOp | UnaryOp | CallExpr
```

*(Expressions are restricted to a safe, side-effect-free typed AST subset—no arbitrary Python `eval`, imports, or lambdas.)*

## 3. Five Representative Business Invariants (Canonical YAML Spec)

```yaml
schema_version: 1
target_framework: fastapi

invariants:
  # 1. Ordering / Workflow Precondition: Order confirmation requires inventory reservation
  - id: INV-ORD-001
    title: "Order confirmation requires inventory reservation"
    kind: ordering
    severity: HIGH
    scope:
      entrypoints: ["POST /orders/{order_id}/confirm"]
      target_symbols: ["services.orders.confirm_order"]
      entity: Order
    bounds:
      max_call_depth: 6
      loop_unroll_k: 3
      solver_timeout_ms: 5000
    rule:
      before_action: "services.inventory.reserve_inventory(order_id=order.id)"
      requires_state: "inventory.reserved == true"
      target_action: "services.orders.confirm_order(order_id=order.id)"
    assumptions:
      - "Inventory reservation status is persisted atomically before confirmation."
    evidence_requirements:
      require_dominance_proof: true
      require_counterexample_witness: true

  # 2. Quantitative Constraint: Refund must not exceed captured payment
  - id: INV-PAY-002
    title: "Refund must not exceed captured payment"
    kind: quantitative
    severity: CRITICAL
    scope:
      entrypoints: ["POST /payments/{payment_id}/refund"]
      target_symbols: ["services.payments.issue_refund"]
      entity: Payment
    bounds:
      max_call_depth: 5
      loop_unroll_k: 2
      solver_timeout_ms: 5000
    rule:
      precondition: "refund.amount > 0 and payment.captured_amount >= 0"
      postcondition: "payment.refunded_total + refund.amount <= payment.captured_amount"
    assumptions:
      - "Amounts are represented in integer minor currency units (cents)."
    evidence_requirements:
      require_counterexample_witness: true

  # 3. Authorization & Resource Ownership: Tenant isolation
  - id: INV-AUTH-003
    title: "User must not access another tenant's resources"
    kind: ownership
    severity: CRITICAL
    scope:
      entrypoints: ["* /tenants/{tenant_id}/*", "* /orders/{order_id}*"]
      target_symbols: ["services.*.get_*", "services.*.update_*", "services.*.delete_*"]
      entity: TenantResource
    bounds:
      max_call_depth: 8
      loop_unroll_k: 2
      solver_timeout_ms: 5000
    rule:
      actor_expr: "current_user.tenant_id"
      resource_expr: "resource.tenant_id"
      predicate: "actor.tenant_id == resource.tenant_id or actor.is_platform_admin == true"
      must_dominate_mutation_and_read: true
    assumptions:
      - "current_user is populated from verified server-side session/JWT dependency."
    evidence_requirements:
      require_dominance_proof: true

  # 4. State Transition: Cancelled order cannot transition to SHIPPED
  - id: INV-FSM-004
    title: "Cancelled order cannot transition to SHIPPED"
    kind: state_transition
    severity: HIGH
    scope:
      target_symbols: ["services.orders.*"]
      entity: Order
      state_field: "order.status"
    bounds:
      max_call_depth: 6
      loop_unroll_k: 3
      solver_timeout_ms: 5000
    rule:
      forbidden_transitions:
        - from: "CANCELLED"
          to: "SHIPPED"
      allowed_predecessors:
        SHIPPED: ["PAID", "PACKED"]
    assumptions:
      - "Order.status mutations occur through Python attributes or declared ORM update calls."
    evidence_requirements:
      require_counterexample_witness: true

  # 5. Transaction Uniqueness / Idempotency: Transaction must not be applied twice
  - id: INV-TXN-005
    title: "Transaction must not be applied twice"
    kind: uniqueness
    severity: CRITICAL
    scope:
      entrypoints: ["POST /webhooks/payment", "POST /transactions/{tx_id}/apply"]
      target_symbols: ["services.ledger.apply_transaction"]
      entity: LedgerTransaction
    bounds:
      max_call_depth: 6
      loop_unroll_k: 2
      solver_timeout_ms: 5000
    rule:
      idempotency_key: "tx.idempotency_key"
      guard_predicate: "not ledger.has_applied(tx.idempotency_key)"
      post_effect: "ledger.mark_applied(tx.idempotency_key)"
      atomic_within_unit_of_work: true
    assumptions:
      - "Single-request static analysis assumes DB uniqueness constraint enforces cross-request concurrency."
    evidence_requirements:
      require_dominance_proof: true
```

## 4. Plain-English Conversion Policy
Future optional LLM translation from prose requirements to YAML specs MUST emit `status: CANDIDATE_UNREVIEWED`. An invariant cannot drive `CONFIRMED_FINDING` verdicts or pass CI gates until a human reviewer validates and promotes it to `status: APPROVED` with an explicit Git-tracked signature/diff.
