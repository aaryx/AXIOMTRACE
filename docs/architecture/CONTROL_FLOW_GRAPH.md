# Component 4a — Intraprocedural Control Flow Graph (CFG)

> **Status:** Implemented in [`src/axiomtrace/cfg/`](../../src/axiomtrace/cfg/) (Mission 04: `M04.1` & `M04.2`).

## 1. Purpose & Responsibility

Constructs deterministic, statement-preserving intraprocedural Control Flow Graphs (`FunctionCFG`, bundled in `RepositoryCFGSet`) directly from AXIOMTRACE Normalized IR and lexical symbol tables without importing or executing analyzed Python source code.

## 2. Structural Model & Edge Taxonomy

- **Block Kinds (`CFGBlockKind`):** `ENTRY`, `EXIT`, `BASIC_BLOCK`, `CONDITIONAL`, `LOOP_HEADER`, `MERGE`, `ABRUPT_EXIT`, `UNSUPPORTED`
- **Edge Kinds (`CFGEdgeKind`):** `NORMAL`, `TRUE_BRANCH`, `FALSE_BRANCH`, `LOOP_BACK`, `BREAK`, `CONTINUE`, `RETURN`, `EXCEPTION`, `UNKNOWN`
- **Conservative Reachability Rule:** Every `CFGEdge` explicitly carries `is_feasible_assumed: bool = False`. Syntactic CFG reachability does **not** prove runtime path feasibility.

```mermaid
flowchart TD
    E["ENTRY"] -->|NORMAL| B1["BASIC_BLOCK: pre-stmts"]
    B1 -->|NORMAL| C["CONDITIONAL / LOOP_HEADER"]
    C -->|TRUE_BRANCH| TB["True / Loop Body"]
    C -->|FALSE_BRANCH| FB["Elif / Else / Loop Exit"]
    TB -->|LOOP_BACK / NORMAL| M["MERGE"]
    TB -->|BREAK / CONTINUE| L["Loop Exit / Loop Header"]
    FB -->|NORMAL| M
    TB -->|RETURN| EX["EXIT"]
    U["Dead Post-Return Block (is_reachable_from_entry=False)"] -.-> EX
```

## 3. Supported Constructs & Guarantees

1. Function entry/exit framing, multi-statement basic blocks, sequential assignment defs/uses (`CFGStatement`).
2. Multi-branch conditionals (`if` / `elif` / `else`) with impossible post-return/raise/break/continue fallthrough prevented.
3. Loops (`while`, `for`, zero-iteration escape `FALSE_BRANCH`, `else` clause on normal loop completion, `break`, `continue`).
4. Short-circuit Boolean operators (`and`, `or`) and ternary conditional expressions (`a if c else b`).
5. Separate per-function CFGs for nested `def`, `async def`, and class methods without inlining inner scopes into outer basic blocks.
6. Explicit `validate_function_cfg` invariants (unique block/edge IDs, endpoint validity, no `NORMAL` fallthrough from `ABRUPT_EXIT`, BFS reachability consistency) and deterministic JSON roundtrip (`axiomtrace.cfg.v1`).

## 4. Explicit Unsupported & Conservative Boundaries

- Context managers (`with` / `async with`), structural pattern matching (`match` / `case`), `yield` generators, syntax errors, and `ASYNC_FUNCTION` suspension points lower to explicit `CFGBlockKind.UNSUPPORTED` / `PARTIAL` completeness with `UNKNOWN` continuation rather than silent omission.
- Dynamic `goto`/metaprogramming/AST rewriting at runtime is unmodeled.
