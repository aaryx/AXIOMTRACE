# Component 4b — Exceptional Control Flow & Abrupt Unwinding

> **Status:** Implemented in [`src/axiomtrace/cfg/builder.py`](../../src/axiomtrace/cfg/builder.py) (Mission 04: `M04.2`).

## 1. Purpose & Responsibility

Models Python exception dispatch and `finally` cleanup unwinding accurately across `raise`, `try`, `except [Type [as err]]`, `else`, and `finally` blocks—including abrupt `return`, `break`, and `continue` transfers escaping enclosing `try` blocks.

## 2. Exception Dispatch & Unwinding Topology

```mermaid
flowchart TD
    TRY["try body blocks (may_raise / raise)"] -->|EXCEPTION| ED["MERGE: except_dispatch"]
    TRY -->|NORMAL| EL["else clause"]
    ED -->|EXCEPTION| EX1["except Handler"]
    ED -->|EXCEPTION unmatched| FEX["finally_exc_entry (Lazy)"]
    EX1 -->|NORMAL| FN["finally normal path"]
    EL -->|NORMAL| FN
    EX1 -->|ABRUPT return| FA["finally abrupt return copy"]
    FA -->|RETURN| EXIT["EXIT"]
    FEX -->|EXCEPTION unwind| OUTER["Outer Handler / EXIT"]
    FN -->|NORMAL| NEXT["Post-try statements"]
```

## 3. Core Engineering Decisions

- **Distinct Abrupt `finally` Unwinding Chains:** Abrupt transfers (`return`, `break`, `continue`) inside an active `try`/`except`/`else` scope unwind through active innermost-to-outermost `finally` frames matching `loop_depth >= target_loop_depth` via `CFGEdgeKind.RETURN`/`BREAK`/`CONTINUE`, preventing false control-flow merging between `break` and normal post-`finally` fallthrough.
- **Per-Occurrence `statement_id`:** Unwound `finally` copies assign unique deterministic `CFGStatement.statement_id` values (`_stable_id("cfgst", cfg_id, node_id, seq)`) so downstream DFG/PDG graphs maintain distinct statement identities per execution context.
- **Bounded Recursion Guard:** `_MAX_FINALLY_UNWIND_DEPTH = 6` bounds nested unwinding duplication; exceeding the cap records `finally_unwind_depth_exceeded:<ir_node_id>`, marks `PARTIAL`, and falls back to `CFGEdgeKind.UNKNOWN`.

## 4. Explicit Limitations

- Python exception subclass matching (`except OSError` vs `FileNotFoundError`) is treated conservatively without assuming static exclusivity unless a bare `except:` is present.
- Context-manager `__enter__`/`__exit__` exception suppression (`with ...`) and asynchronous task cancellation (`await`) emit explicit `UNSUPPORTED` / `PARTIAL` uncertainty.
