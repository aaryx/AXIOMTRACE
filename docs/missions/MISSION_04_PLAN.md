# Mission 04 Implementation Plan: CFG/DFG/PDG Slicing, FastAPI Workflows & Obligation Generation

> **Goal:** Implement intraprocedural & interprocedural CFG (with explicit exceptional flow), DFG/PDG program slicing, **Component 7 (FastAPI Workflow Modeling)**, **Component 8 (YAML Invariant Specification Validator)**, and **Component 9 (Verification Obligation Generation)**, turning Semantic Coverage **Tier 5 (`Workflow Discovery`)** and **Tier 6 (`Invariant Obligations`)** live.

**Primary Skills:** `axiomtrace-cfg-dfg-pdg-slicing`, `axiomtrace-business-invariants`, `test-driven-development`, `property-based-testing`, `verification-before-completion`.

## Planned Scope

1. **CFG/DFG/PDG & Deterministic Slicing (`src/axiomtrace/graphs/slicing.py`):**
   - Basic-block CFG per callable with explicit exceptional control edges (`try` / `except` / `finally` / `raise`).
   - Def-use DFG chains and PDG backward/forward slicing behind the existing `ProgramGraphProvider` abstraction.
   - Explicit truncation and uncertain-edge propagation flags (`TraversalResult` / `SliceResult`).
2. **Component 7 — FastAPI Workflow Modeling (`src/axiomtrace/workflows/`):**
   - Static detection of `@router.<method>(...)` / `APIRouter` / `Depends(...)` routes, handler parameters, state transitions, and cross-file call chains built atop Mission 03's `ProgramGraphDocument`.
   - Live **Semantic Coverage Tier 5** replacing Mission 03's `NOT_IMPLEMENTED` placeholder while preserving explicit unmapped route denominators.
3. **Components 8 & 9 — YAML Invariant Spec Validator & Obligation Generator (`src/axiomtrace/invariants/`):**
   - Strict Pydantic schema validation over declarative YAML invariant specs (zero Python `eval`).
   - Deterministic `(workflow, invariant_id)` obligation pairing (`AuditObligationLedger` schema prep for Mission 05 Z3 SMT verification).
   - Live **Semantic Coverage Tier 6** without shrinking unresolved/unmodeled denominators.
4. **Verification Targets:**
   - Multi-file FastAPI defective vs fixed commerce fixtures, Hypothesis CFG/slice soundness invariants, zero target execution, and `>=90%` branch coverage on all new modules across Windows and Ubuntu CI.
