---
name: axiomtrace-business-invariants
description: >-
  Models cross-file business workflows, finite state machines, authorization
  invariants, transactional integrity, and typed Invariant DSL specs in
  AXIOMTRACE. Use when specifying or verifying business-logic properties.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "business-invariant-modeling, invariant-dsl, state-machine-verification, workflow-analysis, transaction-integrity, authorization-invariants"
---

# AXIOMTRACE Business-Logic Invariant & Workflow Modeling

Model multi-step business workflows, state machines, authorization guards, and transactional atomicity as machine-checkable specifications in a typed Invariant DSL.

## Scope and Prerequisites

- **Use when:** Extracting or authoring business-logic invariants (state transitions, RBAC/ABAC/ownership checks, idempotency, balance/inventory conservation, workflow ordering).
- **Prerequisites:** Requires `CallGraph`, `CFG`/`PDG` (`axiomtrace-cfg-dfg-pdg-slicing`). Pair with `spec-to-code-compliance` when specs exist in prose.
- **Reference:** See [references/invariant-taxonomy.md](references/invariant-taxonomy.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Extract business workflow graph:** Identify entrypoints, state variables/DB entities, persistence boundaries, external side-effect calls, and multi-file handler chains.
2. **Formalize state machine:** Enumerate valid states, allowed `(state_before, action, guard) -> state_after` transitions, and explicitly forbidden transitions (e.g., `CANCELLED -> SHIPPED`, `UNPAID -> FULFILLED`).
3. **Specify authorization invariants:** Bind every sensitive action/resource mutation to required authentication, role, tenant isolation, and object-ownership predicates prior to side effects.
4. **Specify transactional integrity invariants:** Express atomicity, double-spend/race-free balance updates, idempotency keys, and rollback-on-failure constraints.
5. **Encode in typed Invariant DSL:** Emit structured invariant objects (`id`, `kind`, `scope`, `preconditions`, `postconditions`, `temporal_order`, `assumptions`) ready for static checking and Z3 SMT translation.

## Expected Inputs and Outputs

- **Inputs:** Workflow slice, domain entities/routes, optional prose requirements or OpenAPI specs.
- **Outputs:** Business Workflow Graph, State Machine model, and typed Invariant DSL specifications.

## Acceptance Criteria

- Every invariant has a unique identifier, explicit target symbols, formal precondition/postcondition or temporal predicate, and declared domain assumptions.
- Authorization checks distinguish route-level auth from object-level/tenant ownership checks across helper files.
- DSL specs parse and validate strictly without free-text ambiguity on critical predicates.

## Failure-Handling Procedure

- **Ambiguous business rule in source/docs:** Emit `CANDIDATE_INVARIANT` tagged `REQUIRES_CONFIRMATION` rather than silently asserting a false constraint.
- **Cross-service external workflow boundary:** Record `EXTERNAL_SYSTEM_ASSUMPTION` explicitly on the workflow edge.

## Security Constraints

- Never auto-trust client-supplied state transitions or role claims; verify server-side guard dominance on all CFG paths to the sink.

## Verification Procedure

1. Validate all generated Invariant DSL specs against schema and type rules.
2. Check CFG dominance of every authorization guard over its protected state mutation across all entrypoints (including batch/admin/webhook/retry routes).
3. Test against [references/evaluation-scenarios.md](references/evaluation-scenarios.md).
