# Program Graph Node & Edge Uncertainty Semantics

Aligned with [`edge-taxonomy.md`](../../skills/axiomtrace-symbol-and-callgraph/references/edge-taxonomy.md) and [`models.py`](../../src/axiomtrace/graphs/models.py).

| Category | Enum Values | Semantics & Coverage Accounting |
| :--- | :--- | :--- |
| **Node Kinds (`GraphNodeKind`)** | `MODULE`, `SCOPE`, `FUNCTION`, `CLASS`, `SYMBOL`, `CALL_SITE`, `UNRESOLVED_REFERENCE` | `UNRESOLVED_REFERENCE` acts as an explicit proxy node for unverified external, dynamic, or missing references/calls so uncertainty remains inspectable. |
| **Edge Kinds (`GraphEdgeKind`)** | `DECLARES`, `CONTAINS`, `IMPORTS`, `REFERENCES`, `CALLS`, `POSSIBLE_CALL`, `UNRESOLVED_REFERENCE` | `CALL_SITE` nodes separate caller containment (`CONTAINS`) from interprocedural target dispatch (`CALLS` / `POSSIBLE_CALL`). |
| **Edge Certainty (`EdgeCertainty`)** | `RESOLVED`, `CANDIDATE`, `DYNAMIC`, `UNRESOLVED`, `EXTERNAL_DEPENDENCY` | Missing edges are NEVER interpreted as unreachable paths. `validate_program_graph` forbids `POSSIBLE_CALL` or `UNRESOLVED_REFERENCE` from claiming `RESOLVED`. |
| **Traversal Flags (`TraversalResult`)** | `truncated`, `encountered_uncertain_edges` | Bounded BFS (`max_depth`, `max_nodes`) flags truncation and any traversed `CANDIDATE`/`DYNAMIC`/`UNRESOLVED` edges cleanly. |
