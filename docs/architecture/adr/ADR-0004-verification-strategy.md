---
title: "ADR-0004: Hybrid Deterministic-First Bounded Symbolic and SMT Verification Strategy"
status: "Accepted"
date: "2026-12-23"
authors: "AXIOMTRACE Architecture Team"
tags: ["architecture", "verification", "z3", "smt", "ai-quarantine"]
supersedes: ""
superseded_by: ""
---

# ADR-0004: Hybrid Deterministic-First Bounded Symbolic and SMT Verification Strategy

## Status

**Accepted**

## Context

CyberPlayground and prior hybrid verification research (IRIS, Lemur, Clover) show that pure LLM auditing suffers from satisficing, cross-file reasoning collapse (web L2 `23.2%`), and unverified hallucinations, while pure syntactic SAST cannot synthesize concrete counterexamples for domain-specific quantitative or state-machine violations. Conversely, dynamic symbolic execution (`CrossHair`) executes untrusted target code.

## Decision

Adopt a **deterministic-first, static bounded symbolic + Z3 SMT verification strategy** enforcing the **7-state verdict lattice** (`PROVEN`, `COUNTEREXAMPLE_FOUND`, `NOT_VIOLATED_WITHIN_BOUND`, `UNKNOWN`, `UNSUPPORTED`, `NOT_EVALUATED`, `ERROR`). Optional LLM reasoning operates solely on bounded PDG slices (`ContextSlicePacket`), emits quarantined `AI_HYPOTHESIS` records, and can never bypass deterministic 9-field evidence verification.

## Consequences

### Positive

- **POS-001**: Runs 100% offline/locally with zero LLM keys and zero execution of untrusted target code.
- **POS-002**: Produces reproducible concrete counterexamples via `z3-solver` while preventing `UNKNOWN` or bounded checks from masquerading as universal proofs.
- **POS-003**: Eliminates unverified LLM findings from confirmed audit outputs.

### Negative

- **NEG-001**: Static Z3 encoding over bounded IR slices cannot automatically reason through unmodeled external DBs, arbitrary reflection, or nonlinear/string theory timeouts (yielding `UNKNOWN`/`UNSUPPORTED`).
- **NEG-002**: Path/type feasibility validation is required to suppress spurious counterexamples from coarse external summaries.

## Alternatives Considered

### Standalone LLM Verification

- **ALT-001**: **Description**: Use an LLM agent to inspect code and self-certify violations without formal graph/SMT verification.
- **ALT-002**: **Rejection Reason**: Fails determinism, offline-first operation, and unverified-finding prevention (`AGENTS.md` #4, #5, #17).

### Dynamic Concolic Execution by Default (CrossHair / Fuzzing)

- **ALT-003**: **Description**: Execute target Python modules directly with symbolic/fuzzing inputs.
- **ALT-004**: **Rejection Reason**: Violates security boundary on untrusted repositories; dynamic replay is deferred to explicitly authorized isolated sandboxes.

## Implementation Notes & Reconsideration Triggers

- **IMP-001**: Enforce strict `timeout_ms`, `loop_unroll_k`, and `max_call_depth` bounds on every Z3 solver call.
- **IMP-002**: **Reconsideration Trigger:** If `UNKNOWN` rate from external ORM/DB semantics exceeds 30% on FastAPI benchmarks, add curated read-only SQLAlchemy/Pydantic semantic summaries or sandboxed witness replay.

## References

- **REF-001**: `docs/architecture/VERIFICATION_SEMANTICS.md`
- **REF-002**: `docs/research/BASELINE_AND_OVERLAP.md`
