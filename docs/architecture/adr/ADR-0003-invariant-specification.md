---
title: "ADR-0003: Typed YAML Declarative Invariant Specification"
status: "Accepted"
date: "2026-12-23"
authors: "AXIOMTRACE Architecture Team"
tags: ["architecture", "invariants", "dsl", "security"]
supersedes: ""
superseded_by: ""
---

# ADR-0003: Typed YAML Declarative Invariant Specification

## Status

**Accepted**

## Context

AXIOMTRACE must verify cross-file business invariants (preconditions, postconditions, state transitions, workflow ordering, ownership/authorization dominance, quantitative conservation, and idempotency) on untrusted repositories without executing arbitrary specification code or inventing fragile syntax early.

## Decision

Adopt a **typed YAML declarative specification** (`schema_version: 1`, validated strictly via `yaml.safe_load` and Pydantic models with a restricted side-effect-free expression grammar), with canonical 1:1 JSON interoperability. Plain-English LLM translation may later emit `CANDIDATE_UNREVIEWED` YAML specs, which require explicit human approval before becoming authoritative.

## Consequences

### Positive

- **POS-001**: Zero code execution risk on untrusted repositories (unlike Python-embedded invariant contracts).
- **POS-002**: Clean Git PR diffs, schema autocomplete via JSON Schema, and direct validation via existing `pydantic` + `pyyaml`.
- **POS-003**: Supports all 5 canonical business-logic invariant classes cleanly with explicit bounds and assumptions.

### Negative

- **NEG-001**: More verbose than a custom textual DSL for deeply nested temporal formulas.
- **NEG-002**: Requires designing and testing a safe restricted expression parser in a future mission.

## Alternatives Considered

### Dedicated Textual DSL

- **ALT-001**: **Description**: Build a bespoke grammar and lexer/parser from scratch before validating invariant expressiveness.
- **ALT-002**: **Rejection Reason**: Premature tooling overhead in MVP; a textual front-end can later compile cleanly to the same Pydantic IR.

### Python-Based Invariant Contracts

- **ALT-003**: **Description**: Author invariants as Python functions/decorators (`@invariant`, CrossHair/icontract style).
- **ALT-004**: **Rejection Reason**: Importing target/spec Python files violates read-only untrusted-input security constraints.

## Implementation Notes & Reconsideration Triggers

- **IMP-001**: No DSL parser code is implemented in Mission 01; schema lives in `docs/architecture/INVARIANT_DSL_SPEC.md`.
- **IMP-002**: **Reconsideration Trigger:** If enterprise users write >50 complex temporal/state invariants per repo and find YAML verbosity prohibitive, add a compact textual frontend targeting the identical Pydantic schema.

## References

- **REF-001**: `docs/architecture/INVARIANT_DSL_SPEC.md`
- **REF-002**: `docs/architecture/THREAT_MODEL.md`
