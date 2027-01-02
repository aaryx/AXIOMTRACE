# Component 4f — Bounded Forward & Backward Program Slicing

> **Status:** Implemented in [`src/axiomtrace/pdg/slicing.py`](../../src/axiomtrace/pdg/slicing.py) (Mission 04: `M04.6`).

## 1. Purpose & Responsibility

Extracts bounded, cycle-safe, deterministically ordered cross-file forward or backward subgraphs (`ProgramSlice`, `axiomtrace.slice.v1`) from `ProgramDependenceGraph` to support localized verification and minimal context packing without exposing full repositories.

## 2. Multi-Mode Slicing Criteria (`SlicingCriterion`)

Supports matching by:
1. `node_id` (canonical PDG node)
2. `relative_path` + `line` (smallest non-envelope node enclosing the requested source line)
3. `symbol_id`
4. `function_symbol_id` / `function_qualified_name`
5. `call_ir_node_id`
6. `statement_id`
7. `variable_name`

## 3. Traversal Guarantees & Completeness Semantics

- **Directions:** `SliceDirection.BACKWARD` (reverse PDG edges) and `SliceDirection.FORWARD` (forward PDG edges).
- **Cycle Safety & Determinism:** Iterative BFS with `visited_nodes` and canonically sorted edge queues guarantees termination across mutually recursive cycles and loop-carried dependencies, producing identical `selected_nodes`, `selected_edges`, and `source_locations`.
- **Dependency Filtering:** Arbitrary `frozenset[PDGEdgeKind]` inclusion filters record omitted kinds explicitly in `excluded_dependency_kinds`.
- **Boundary & Bound Transparency (`SliceLimits`: `max_nodes=256`, `max_depth=16`, `max_edges=1024`):**
  - Encountering `UNRESOLVED_BOUNDARY` nodes or `UNKNOWN_DEPENDENCY` edges sets `has_unresolved_boundaries=True` and prevents `"COMPLETE"` claims (`"PARTIAL"`).
  - Exceeding `max_nodes`, `max_depth`, or `max_edges` sets `is_truncated=True`, records `truncation_reasons`, and sets `completeness="INCOMPLETE"`.
  - Reports `slice_to_graph_node_ratio = len(selected_nodes) / max(1, len(pdg.nodes))` (measured at `0.1763` down to `0.0364` across `10 -> 50` FastAPI modules).
