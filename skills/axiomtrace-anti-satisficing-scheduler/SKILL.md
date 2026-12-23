---
name: axiomtrace-anti-satisficing-scheduler
description: >-
  Implements persistent Audit Obligation Ledgers, priority scheduling, and
  anti-satisficing guarantees so audits never terminate prematurely after early
  findings or silent budget cuts. Use when building audit schedulers or queues.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "audit-obligation-scheduling, anti-satisficing"
---

# AXIOMTRACE Audit Obligation Scheduling & Anti-Satisficing

Prevent premature audit termination and agent satisficing by maintaining an immutable, checkpointed ledger of every independent verification obligation.

## Scope and Prerequisites

- **Use when:** Designing the audit task scheduler, obligation queue, budget allocator, or stop-condition logic.
- **Prerequisites:** Pair with `audit-integrity` and `axiomtrace-semantic-coverage`.
- **Reference:** See [references/ledger-state-machine.md](references/ledger-state-machine.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Populate the Obligation Ledger upfront:** Before running deep checks or LLM calls, enumerate every `(entrypoint, workflow, invariant_id, slice_id)` obligation with status `PENDING`.
2. **Schedule deterministically by risk & dependency:** Prioritize high-impact/unverified obligations (auth mutations, state transitions, financial/transactional paths, cross-file entrypoints) while ensuring low-priority tiers remain queued.
3. **Enforce strict anti-satisficing rule:** Discovering a critical finding on obligation `O_1` MUST NEVER mark `O_2..O_n` complete, skip them, or allow early exit unless the operator explicitly cancels.
4. **Checkpoint every transition:** Persist state updates (`PENDING -> IN_PROGRESS -> TERMINAL_STATE`) with timestamps, resource usage, and provenance so interrupted runs resume without re-dropping obligations.
5. **Surface budget/time exhaustion honestly:** If token, time, or solver budgets expire with `PENDING` or `IN_PROGRESS` obligations remaining, emit overall audit status `INCOMPLETE (BUDGET_EXHAUSTED)` and export the exact unverified obligation list.

## Expected Inputs and Outputs

- **Inputs:** Workflow/invariant obligation list, resource budgets (wall time, solver timeout, LLM tokens).
- **Outputs:** Checkpointed `ObligationLedger`, execution schedule, final audit completion status (`COMPLETE` vs `INCOMPLETE`).

## Acceptance Criteria

- Finding `N` bugs early never reduces the count of remaining obligations evaluated.
- Overall run status can only be `COMPLETE` when zero obligations remain `PENDING` or `IN_PROGRESS`.
- Resuming a checkpointed ledger preserves exact prior verdicts and runs only unfinished items.

## Failure-Handling Procedure

- **Worker/solver crash on one obligation:** Transition only that obligation to `ERROR_UNVERIFIED` with stack/context, isolate failure, and continue scheduling remaining independent obligations.
- **Budget exhausted:** Freeze queue, write `INCOMPLETE` manifest, and list remaining obligations by priority.

## Security Constraints

- Do not allow target repository size or deeply nested code in one module to starve obligations in other modules (use per-obligation resource caps + fair scheduling).

## Verification Procedure

1. Simulate discovering a high-severity bug on the 1st of 20 obligations; verify obligations 2–20 still execute.
2. Simulate mid-run token/time exhaustion at obligation 12; verify status is `INCOMPLETE` with 8 obligations listed `PENDING`.
