# Source Location Convention

All AXIOMTRACE `SourceSpan` and `DiagnosticSpan` objects follow Tree-sitter byte-offset semantics consistently across Windows and Linux:

| Field | Indexing Base | Unit | Bound Semantics |
| :--- | :--- | :--- | :--- |
| `start_byte` | `0`-indexed | Raw UTF-8 bytes | Inclusive start offset (`0 <= start_byte`) |
| `end_byte` | `0`-indexed | Raw UTF-8 bytes | Exclusive end offset (`start_byte <= end_byte <= file_byte_length`) |
| `start_line` | `1`-indexed | Lines (`\n` delimited) | Inclusive starting line (`>= 1`) |
| `start_column` | `0`-indexed | UTF-8 bytes from line start | Matches Tree-sitter `Point.column` |
| `end_line` | `1`-indexed | Lines | Inclusive ending line (`>= start_line`) |
| `end_column` | `0`-indexed | UTF-8 bytes from `end_line` start | Matches Tree-sitter `Point.column` |

## Cross-Platform Guarantees
- **CRLF / LF:** Raw byte offsets match exact on-disk file bytes without newline rewriting; `end_byte - start_byte` accounts for `\r\n` vs `\n` accurately.
- **Multibyte Unicode & UTF-8 BOM:** Byte offsets preserve exact raw positions in multibyte UTF-8 strings (e.g., `'☕'` = 3 bytes) and files beginning with UTF-8 BOM (`\xef\xbb\xbf`).
- **Containment Invariant:** Every child IR node satisfies `parent.span.start_byte <= child.span.start_byte <= child.span.end_byte <= parent.span.end_byte`.
- **Identifier Stability Limitation:** `compute_ir_node_id` hashes `(file_id, kind, start_byte, end_byte, ordinal)`. Any byte edit shifts `file_id` (content SHA-256) and offsets; cross-revision symbol matching belongs to Mission 03/incremental analysis, not raw snapshot node IDs.
