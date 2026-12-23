---
title: "ADR-0001: Python-First MVP Language and FastAPI Framework Scope"
status: "Accepted"
date: "2026-12-23"
authors: "AXIOMTRACE Architecture Team"
tags: ["architecture", "mvp-scope", "python", "fastapi"]
supersedes: ""
superseded_by: ""
---

# ADR-0001: Python-First MVP Language and FastAPI Framework Scope

## Status

**Accepted**

## Context

CyberPlayground (`arXiv:2612.18102v1`) demonstrates that non-crashing web-application logic vulnerabilities suffer sharp identification drops as context spans multiple files (L0 `63.6%` → L1 `43.3%` → L2 `23.2%`). Building deep cross-file CFG/DFG/PDG, workflow extraction, and Z3 SMT verification simultaneously across 5+ programming languages before validating core research hypotheses (`H1`–`H4`) would dilute engineering focus and risk shallow syntactic heuristics.

## Decision

Adopt a **Python-first MVP** targeting **FastAPI** applications (explicit imports/calls, supported branches, declared state fields, Pydantic models, and FastAPI `APIRouter`/`Depends` workflows) while enforcing explicit `UNSUPPORTED`/`UNKNOWN` accounting for unsupported Python dynamic constructs (`getattr`, `importlib`, monkey patching, arbitrary concurrency, unbounded loops).

## Consequences

### Positive

- **POS-001**: Enables deep semantic IR, exceptional CFG edges, DFG/PDG slicing, and Z3 encoding on a single well-defined language subset before horizontal expansion.
- **POS-002**: FastAPI's explicit decorator routing and Pydantic models provide clean static entrypoint and schema signals without executing target code.
- **POS-003**: Aligns directly with AXIOMTRACE's Python `tree-sitter-python` + `z3-solver` + `rustworkx` stack.

### Negative

- **NEG-001**: Initial MVP cannot directly verify Django/Flask-specific patterns or TypeScript/Go repositories.
- **NEG-002**: Dynamic Python idioms (`**kwargs` forwarding, `getattr`, runtime decorators) produce `UNSUPPORTED`/`UNKNOWN` rather than full proofs in v1.

## Alternatives Considered

### Multi-Language MVP (Python + TypeScript + Go simultaneously)

- **ALT-001**: **Description**: Build IR lowerers, symbol tables, and framework extractors for three languages in parallel.
- **ALT-002**: **Rejection Reason**: Multiplies parser/semantic edge cases 3× before proving H1–H4; `tree-sitter` and `trailmark` adapters keep future multi-language extension clean without early sprawl.

### Arbitrary Whole-Python Verification

- **ALT-003**: **Description**: Attempt sound verification across all dynamic Python features via runtime execution (`CrossHair`-style).
- **ALT-004**: **Rejection Reason**: Violates static-only read-only security boundary against untrusted repositories.

## Implementation Notes & Reconsideration Triggers

- **IMP-001**: Keep `ParserAdapter` and `FrameworkExtractor` interfaces language- and framework-agnostic (`docs/architecture/MVP_SCOPE.md`).
- **IMP-002**: **Reconsideration Trigger:** Re-evaluate expanding to Django/Flask or TypeScript/Go once Python/FastAPI H1–H4 ablations achieve stable cross-file accuracy and zero silent coverage gaps.

## References

- **REF-001**: `docs/architecture/MVP_SCOPE.md`
- **REF-002**: `docs/research/RESEARCH_PROBLEM.md` (`arXiv:2612.18102v1`)
