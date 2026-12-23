---
name: axiomtrace-symbolic-and-smt
description: >-
  Guides bounded symbolic execution, Z3 SMT constraint encoding, 6-state
  verification verdicts, and concrete counterexample generation in AXIOMTRACE.
  Use when proving invariants or synthesizing witness inputs for violations.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "symbolic-execution, smt-verification, counterexample-generation"
---

# AXIOMTRACE Symbolic Execution & SMT Verification

Encode path conditions and business invariants into Z3 SMT constraints, enforce strict 6-state verification semantics, and extract reproducible counterexamples.

## Scope and Prerequisites

- **Use when:** Translating CFG paths and Invariant DSL predicates into Z3 formulas, checking reachability/satisfiability, or producing concrete counterexamples.
- **Prerequisites:** Requires `CFG`/`PDG` slice (`axiomtrace-cfg-dfg-pdg-slicing`) and typed invariants (`axiomtrace-business-invariants`).
- **Reference:** See [references/verdict-semantics.md](references/verdict-semantics.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Declare verification model & bounds:** Specify path-unrolling/loop depth `k`, bitvector/integer/string theory abstractions, and external-call summaries before solving.
2. **Encode path condition & negated invariant:** Build symbolic path constraints `PC(path)` along the slice and assert `PC(path) AND NOT(Invariant)` in an isolated `z3.Solver()` with explicit timeout and memory limit.
3. **Classify solver outcome strictly into the 6-state lattice:**
   - `PROVEN` (only when path space is exhaustively covered within the declared model and `unsat` holds)
   - `COUNTEREXAMPLE FOUND` (when `sat` yields a concrete model)
   - `NOT VIOLATED WITHIN BOUND` (when `unsat` holds only up to bound `k` or partial path slice)
   - `UNKNOWN` (solver `unknown`, timeout, nonlinear/uninterpreted theory gap)
   - `UNSUPPORTED` (language construct or theory outside encoder scope)
   - `NOT EVALUATED` (obligation skipped or blocked before solving)
4. **Extract & validate counterexamples:** On `sat`, extract concrete input values, validate them against the original path guard/types (filtering spurious over-approximations), and package a reproducible witness trace.
5. **Never equate `UNKNOWN` or bounded `unsat` with `PASS`:** Propagate the exact verdict and declared model assumptions to the obligation ledger.

## Expected Inputs and Outputs

- **Inputs:** Sliced CFG/DFG paths, Invariant DSL spec, solver bounds (`timeout_ms`, `loop_bound_k`).
- **Outputs:** Strict 6-state verdict, solver statistics, declared assumptions, and concrete counterexample witness (if `sat`).

## Acceptance Criteria

- Zero cases where `UNKNOWN`, `UNSUPPORTED`, or `NOT VIOLATED WITHIN BOUND` is reported as `PROVEN` or `PASS`.
- Every `COUNTEREXAMPLE FOUND` includes concrete variable assignments traceable to source inputs and validated against actual path feasibility.
- Solver calls always enforce deterministic timeouts and resource bounds.

## Failure-Handling Procedure

- **Z3 returns `unknown` or times out:** Emit `UNKNOWN` with solver reason (`timeout`, `incomplete_theory`) and record remaining unexplored paths.
- **Spurious counterexample due to coarse external summary:** Refine summary or mark `UNKNOWN_SPURIOUS_MODEL`—never report an unvalidated spurious model as a confirmed bug.

## Security Constraints

- Never feed untrusted target expressions to Python `eval` during symbolic encoding; parse IR nodes strictly through typed AST-to-Z3 visitors.

## Verification Procedure

1. Test encoder on known-valid invariants (`PROVEN` / `NOT VIOLATED WITHIN BOUND`), known-buggy invariants (`COUNTEREXAMPLE FOUND`), and undecidable/timed-out formulas (`UNKNOWN`).
2. Verify witness replay reproduces the invariant violation on a test harness when executable.
