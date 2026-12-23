---
title: "ADR-0005: Ten-Metric Semantic Coverage and Anti-Satisficing Obligation Ledger"
status: "Accepted"
date: "2026-12-23"
authors: "AXIOMTRACE Architecture Team"
tags: ["architecture", "coverage", "anti-satisficing", "ledger"]
supersedes: ""
superseded_by: ""
---

# ADR-0005: Ten-Metric Semantic Coverage and Anti-Satisficing Obligation Ledger

## Status

**Accepted**

## Context

CyberPlayground shows that **93.4%** of agentic runs stop voluntarily before budget limits (`libtiff-t03`: *"Do we have enough findings? 4 solid. We could finalize now"*), and agents inspect only **3.7%** of >=300k LOC codebases while maintaining high apparent confidence. Reporting a single file-exposure or line-coverage metric obscures unexplored surfaces and unresolved obligations.

## Decision

Mandate **10 independent semantic coverage metrics** (source inventory, parsing, symbol resolution, graph relationships, workflow discovery, invariant obligations, evaluated obligations, verified obligations, unknown obligations, unsupported obligations) driven by a persistent, checkpointed **Audit Obligation Ledger** whose completion policy (`COMPLETE` vs `INCOMPLETE`) depends strictly on obligation evaluation exhaustiveness—never on whether bugs were discovered.

## Consequences

### Positive

- **POS-001**: Makes satisficing structurally impossible to hide: early bug discoveries leave remaining obligations `PENDING` until evaluated or explicitly flagged `INCOMPLETE`.
- **POS-002**: Prevents denominator gaming (`UNKNOWN` and `UNSUPPORTED` remain inside obligation denominators; exclusions require auditable justification).
- **POS-003**: Enables direct empirical testing of Hypothesis H2.

### Negative

- **NEG-001**: Higher upfront orchestration complexity (persistent ledger checkpointing and resume reconciliation).
- **NEG-002**: Audits of dynamic/large repos will honestly surface partial/incomplete coverage numbers rather than flattering 100% badges.

## Alternatives Considered

### Single Aggregate Coverage Score or File-Exposure Tracking

- **ALT-001**: **Description**: Report only `% files parsed` or a single composite audit score.
- **ALT-002**: **Rejection Reason**: Conflates reading code with proving invariants, violating `AGENTS.md` #12 and CyberPlayground Recommendation #5.

### Prompt-Only Anti-Satisficing

- **ALT-003**: **Description**: Rely on system prompts telling the agent not to stop early.
- **ALT-004**: **Rejection Reason**: Empirically falsified by CyberPlayground §6.3 (prompt explicitly instructed *"Do not stop after the first finding"* yet 93.4% still stopped early).

## Implementation Notes & Reconsideration Triggers

- **IMP-001**: Ledger state transitions must persist atomically so interrupted runs resume cleanly from last checkpoint.
- **IMP-002**: **Reconsideration Trigger:** If obligation generation creates combinatorial explosion on large multi-tenant apps, introduce deterministic equivalence-class grouping that preserves explicit per-route denominators.

## References

- **REF-001**: `docs/architecture/AUDIT_COVERAGE_SPEC.md`
- **REF-002**: `docs/research/RESEARCH_HYPOTHESES.md` (H2)
