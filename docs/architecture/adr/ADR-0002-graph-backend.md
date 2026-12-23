---
title: "ADR-0002: Provider-Independent Graph Interface with Optional Trailmark Adapter"
status: "Accepted"
date: "2026-12-23"
authors: "AXIOMTRACE Architecture Team"
tags: ["architecture", "program-graphs", "trailmark", "rustworkx"]
supersedes: ""
superseded_by: ""
---

# ADR-0002: Provider-Independent Graph Interface with Optional Trailmark Adapter

## Status

**Accepted**

## Context

AXIOMTRACE requires high-fidelity cross-file Call Graphs, CFGs (including exceptional flow), DFGs, PDGs, and program slicing, while retaining conservative tracking of unresolved/dynamic calls. Direct inspection of `trailofbits/trailmark` (`v0.10.0`, `Apache-2.0`) shows strong structural graph extraction (`tree-sitter` + `rustworkx`, explicit `proxy.unresolved:` nodes), alongside explicit documented limits: name/scope call resolution without type inference (`docs/call-resolution.md`), no full DFG/PDG or runtime exception propagation (`docs/parser-coverage.md`), and a pre-1.0 roadmap noting unstabilized APIs (`docs/roadmap.md`).

## Decision

Implement a **provider-independent `ProgramGraphProvider` interface** backed by AXIOMTRACE's native normalized IR and `rustworkx`-based CFG/DFG/PDG engine, while supporting **`trailmark` as an optional, version-gated adapter** (`[project.optional-dependencies] trailmark`) for structural baselines, multi-language prototyping, and differential graph validation.

## Consequences

### Positive

- **POS-001**: Insulates AXIOMTRACE's core DFG/PDG/workflow/SMT pipeline from `trailmark` pre-1.0 schema churn and heavy multi-language grammar pack dependencies (`tree-sitter-language-pack`).
- **POS-002**: Preserves Trailmark's rigorous `proxy.unresolved:` philosophy inside AXIOMTRACE's 5-edge taxonomy (`RESOLVED`, `CANDIDATE`, `DYNAMIC`, `UNRESOLVED`, `EXTERNAL_DEPENDENCY`).
- **POS-003**: Enables differential testing of AXIOMTRACE's Python call graph & entrypoint extraction against Trailmark outputs.

### Negative

- **NEG-001**: Requires maintaining AXIOMTRACE's own Python CST→IR→CFG/DFG/PDG lowerer rather than outsourcing all graph code.
- **NEG-002**: Optional Trailmark adapter requires version-gating tests when enabled.

## Alternatives Considered

### Option A: Pure Custom Graph Engine (No Trailmark Integration)

- **ALT-001**: **Description**: Build everything from scratch without any Trailmark interoperability or differential comparison.
- **ALT-002**: **Rejection Reason**: Discards a strong `Apache-2.0` differential oracle and multi-language structural onboarding path.

### Option B: Trailmark as Sole Internal Graph Backend

- **ALT-003**: **Description**: Hard-couple AXIOMTRACE's workflow, slicing, and SMT layers directly to Trailmark's `CodeGraph` / `QueryEngine`.
- **ALT-004**: **Rejection Reason**: Trailmark lacks path-sensitive CFG/DFG/PDG and type-aware Python dispatch, and explicitly disclaims API stability pre-1.0.

## Implementation Notes & Reconsideration Triggers

- **IMP-001**: `ProgramGraphProvider` must expose deterministic node/edge IDs, byte spans, and explicit edge-confidence enums.
- **IMP-002**: **Reconsideration Trigger:** If `trailmark` stabilizes >=1.0 with native full Python CFG/DFG/PDG and type resolution, revisit delegating lower-level graph construction directly to the Trailmark adapter.

## References

- **REF-001**: `docs/architecture/GRAPH_BACKEND_EVALUATION.md`
- **REF-002**: `https://github.com/trailofbits/trailmark` (`docs/graph-model.md`, `docs/call-resolution.md`, `docs/roadmap.md`)
