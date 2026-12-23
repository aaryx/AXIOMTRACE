---
name: axiomtrace-architecture-and-adrs
description: >-
  Defines AXIOMTRACE system architecture, adapter boundaries, dependency
  minimization, and Architecture Decision Records (ADRs). Use when designing
  core modules, integrating external analyzers (Tree-sitter, Trailmark, Z3,
  Semgrep, CodeQL), or documenting irreversible architectural decisions.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "system-architecture, architecture-decisions, competitor-benchmarking"
---

# AXIOMTRACE System Architecture & ADRs

Design a local-first, deterministic-core verification engine where LLM orchestration is strictly optional/auxiliary and never a single point of truth.

## Scope and Prerequisites

- **Use when:** Defining module boundaries, data schemas, analyzer adapters, or recording major design trade-offs.
- **Prerequisites:** Pair with `create-architectural-decision-record` for ADR formatting and `axiomtrace-research-and-novelty` for overlap validation.
- **Reference:** See [references/adapter-boundaries.md](references/adapter-boundaries.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Enforce deterministic-first boundary:** Partition every pipeline stage into *Deterministic Core* (parsing, AST/IR, symbol/call/CFG/DFG/PDG, invariant checks, Z3 solving, obligation ledger) and *Optional AI Layer* (invariant suggestion, semantic slicing hints, hypothesis generation).
2. **Define adapter interfaces:** Wrap external engines (`tree-sitter`, `trailmark`, `rustworkx`, `z3`, `semgrep`, `codeql`, `sarif`) behind narrow typed protocols so core algorithms never leak tool-specific schemas.
3. **Declare explicit assumptions:** Document language subsets, soundness/completeness bounds, dynamic-dispatch approximations, and memory/time caps in the module spec.
4. **Author ADR before implementation:** Record context, considered options, reuse vs build justification, security impact, and reversibility cost in `docs/architecture/`.
5. **Plan competitor benchmark alignment:** Define clean input/output equivalence (e.g., SARIF 2.1.0) for apples-to-apples comparison against CodeQL, Semgrep, CrossHair, and Trailmark.

## Expected Inputs and Outputs

- **Inputs:** Subsystem requirements, target language/analysis scope, dependency candidates.
- **Outputs:** Architecture spec + numbered ADR in `docs/architecture/` + typed interface contract.

## Acceptance Criteria

- Core verification path runs 100% offline/locally without any LLM API key.
- Every external dependency has a justified license, minimal footprint, and fallback/timeout policy.
- No architectural assumption is hidden inside undocumented heuristics.

## Failure-Handling Procedure

- **LLM unavailable or offline environment:** Pipeline completes deterministic parsing, graph construction, invariant checking, SMT solving, and coverage reporting with AI-assisted steps marked `NOT EXECUTED`.
- **Adapter schema mismatch:** Fail fast with structured schema error; never coerce or silently drop unparsed edges.

## Security Constraints

- Isolate untrusted target repositories from host execution; prohibit dynamic `import` or `exec` of analyzed target code during static/symbolic stages.

## Verification Procedure

1. Verify ADR covers context, alternatives, assumptions, security, and exit criteria.
2. Confirm deterministic pipeline dependency graph has zero mandatory runtime dependency on LLM clients.
3. Review against [references/evaluation-scenarios.md](references/evaluation-scenarios.md).
