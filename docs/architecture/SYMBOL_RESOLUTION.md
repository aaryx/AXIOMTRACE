# Python Lexical Scope & Symbol Resolution Specification

Implemented by [`src/axiomtrace/symbols/scope_builder.py`](../../src/axiomtrace/symbols/scope_builder.py), [`models.py`](../../src/axiomtrace/symbols/models.py), [`validation.py`](../../src/axiomtrace/symbols/validation.py), and [`serialization.py`](../../src/axiomtrace/symbols/serialization.py).

## 1. Scope & Lexical Rules

`build_repository_symbol_table` operates statically over normalized `IRDocument` modules and passive `bytes` slices without ever importing or executing target code:

- **Supported Scopes (`ScopeKind`):** `MODULE`, `CLASS`, `FUNCTION`, `ASYNC_FUNCTION`, `COMPREHENSION`, `LAMBDA`.
- **Python LEGB + Class-Scope Skip Rule:** Nested functions/comprehensions/lambdas inside a `CLASS` body skip enclosing `CLASS` scopes during free-variable lookup and search enclosing non-class scopes then `MODULE`.
- **Directives & Captures:** Explicit `global` declarations bind module-level variables without synthesizing false local bindings; `nonlocal` declarations resolve strictly against enclosing function/lambda scopes and emit `ClosureCaptureRecord` edges (`is_nonlocal=True` / `False`).
- **Shadowing & Separation:** `SymbolRecord` declarations (`declaration_span`, `shadows_symbol_id`) remain strictly distinct from usage `ReferenceRecord`s (`READ`, `WRITE`, `CALL`, `ATTRIBUTE_BASE`, `BASE_CLASS`, `TYPE_ANNOTATION`, `DECORATOR`).
- **Unsupported & Dynamic Constructs:** `eval`, `exec`, `globals`, `locals`, `setattr`, `delattr`, `getattr`, `__import__`, wildcard imports, and unresolved `nonlocal` targets emit explicit `UnsupportedSymbolConstruct` records (`construct_kind`) and diagnostics.

## 2. Deterministic Identity & Validation

- Content-derived SHA-256 IDs (`scope_`, `sym_`, `ref_`) depend solely on `(snapshot_id, file_id, qualified_name, kind, byte_span)` — independent of host paths or wall-clock time.
- `validate_symbol_table` rejects duplicate IDs, dangling parent/child scopes, orphaned symbols, `RESOLVED` references with `null` targets, and invalid closure captures.
