# Normalized AST IR Invariants

1. **Span Monotonicity:** Every child node's byte span MUST lie within its parent's span (`parent.start <= child.start <= child.end <= parent.end`).
2. **No Silent Omission:** Any CST node not lowered to a typed IR construct MUST emit an `UnsupportedConstruct(node_type, span)` record and decrement `parsed_source_coverage`.
3. **Deterministic IDs:** Node IDs MUST derive deterministically from `(rel_path, kind, start_byte, end_byte)` rather than memory addresses or iteration order over unordered sets.
