# Graph Correctness & Exceptional Flow Checklist

1. **Exceptional Paths:** Every call inside a `try` block must carry an exceptional edge to matching `except` handlers and `finally` blocks—missing rollback paths hide transactional bugs!
2. **Conservative Missing Edges:** If an interprocedural callee is `UNRESOLVED` or `DYNAMIC`, dataflow must NOT assume parameters are unmodified or non-escaping.
3. **Slice Provenance:** Every slice must carry `{criterion, included_nodes, boundary_unresolved_calls, truncated: bool}`.
