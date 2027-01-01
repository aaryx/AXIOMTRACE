# Mission 03 Implementation Plan: Cross-File Symbol Resolution, Program Graph Providers & CFG/DFG/PDG Slicing

> **Goal:** Implement `5. Symbol Resolution`, `6. Program Graph Providers` (`rustworkx` native + optional `trailmark` adapter per ADR-0002), `7. FastAPI Workflow Extraction`, and **Semantic Coverage Tiers 3–5**.

**Primary Skills:** `axiomtrace-symbol-and-callgraph`, `axiomtrace-cfg-dfg-pdg-slicing`, `trailmark`, `slicing-code-context`, `test-driven-development`, `property-based-testing`, `verification-before-completion`.

## Planned Scope

1. **Cross-File Symbol Table (`src/axiomtrace/symbols/`):** Lexical scoping, module import/re-export resolution, class/method bindings, and static FastAPI `APIRouter`/`Depends` extraction.
2. **Typed Edge Call Graph (`src/axiomtrace/graphs/call_graph.py`):** Explicit `RESOLVED`, `CANDIDATE`, `DYNAMIC`, `UNRESOLVED`, and `EXTERNAL_DEPENDENCY` edges; zero dropped callsites; optional version-gated `trailmark` adapter implementing `ProgramGraphProvider`.
3. **Intraprocedural & Interprocedural CFG/DFG/PDG (`src/axiomtrace/graphs/`):** Basic-block CFG with explicit exceptional flow (`try`/`except`/`finally`/`raise`), def-use DFG chains, PDG construction, and deterministic backward/forward slicing with truncation flags.
4. **Semantic Coverage Tiers 3–5:** Symbol resolution, graph edge certainty, and workflow discovery coverage denominators.
5. **Verification:** Differential tests comparing Python call edges against `trailmark` (optional extra) on `valid_commerce_app`, Hypothesis graph invariants, and `>=90%` branch coverage.
