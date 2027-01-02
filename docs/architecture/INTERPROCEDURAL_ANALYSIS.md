# Component 4d — Bounded Interprocedural Data Flow Analysis

> **Status:** Implemented in [`src/axiomtrace/dfg/interprocedural.py`](../../src/axiomtrace/dfg/interprocedural.py) (Mission 04: `M04.4`).

## 1. Purpose & Responsibility

Extends intraprocedural reaching definitions across resolved repository call sites via context-insensitive parameter-to-return callee summaries, argument bindings, and conservative unresolved/external boundaries.

## 2. Data-Flow Propagation & Uncertainty Classification

- **Flow Kinds (`InterproceduralFlowKind`):** `ARGUMENT_TO_PARAMETER`, `RETURN_TO_CALLER`, `UNRESOLVED_CALL_FLOW`
- **Certainty Levels (`FlowCertainty`):** `DEFINITE_RESOLVED`, `CANDIDATE_AMBIGUOUS`, `CONTEXT_INSENSITIVE_APPROXIMATION`, `UNRESOLVED`, `EXTERNAL`, `UNSUPPORTED`
- **Callee Summaries (`CalleeSummary`):** Computed via bounded backward DFG trace from `return` blocks plus worklist fixpoint propagation across mutually recursive call chains. Every summary sets `is_context_insensitive = True` so callers never equate summary propagation with exact path-sensitive runtime behavior.
- **Unresolved & Unsupported Boundaries (`UnresolvedFlowBoundary`):** External calls, unresolved calls, multi-candidate ambiguity, and splat arguments (`*args` / `**kwargs` in `list_splat`/`dictionary_splat`) emit explicit boundary records instead of silent drops.

## 3. Hard Resource Bounds (`InterproceduralLimits`)

| Bound Field | Default | Overflow Outcome |
| :--- | ---: | :--- |
| `max_call_depth` | `8` | Halts cycle/call DFS expansion; `bounds_exceeded=True`, `completeness="INCOMPLETE"` |
| `max_contexts` | `512` | Stops processing further call-site contexts cleanly with `INCOMPLETE` |
| `max_summaries` | `512` | Caps summary materialization and flags `max_summaries_exceeded` |
| `max_edges` | `4096` | Caps interprocedural edge growth and flags `max_edges_exceeded` |
| `max_worklist_iterations` | `512` | Halts summary propagation cleanly with `converged=False`, `completeness="INCOMPLETE"` |
