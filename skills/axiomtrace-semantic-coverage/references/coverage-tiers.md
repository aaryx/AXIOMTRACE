# Eight-Tier Semantic Coverage Definitions

| Tier | Numerator | Denominator | Must NOT Be Confused With |
| :--- | :--- | :--- | :--- |
| 1. Source Exposure | Files/bytes opened & indexed | All in-scope repository files/bytes | Logic verified |
| 2. Parsed Source | Valid lowered AST nodes/bytes | Total CST nodes/bytes in exposed files | Symbol/flow resolution |
| 3. Symbol Resolution | References resolved to canonical `SymbolId` | Total identifier/call/attr references | Semantic correctness |
| 4. Call Edge | `RESOLVED` call edges | Total call sites (`RESOLVED`+`CANDIDATE`+`DYNAMIC`+`UNRESOLVED`) | Path feasibility |
| 5. Workflow | Entrypoints mapped to complete state/call workflows | Total discovered entrypoints | Invariant checking |
| 6. Invariant Obligation | Entrypoint-invariant pairs registered in ledger | All applicable `(workflow, invariant)` pairs | Solver verdict |
| 7. Verified Obligation | Obligations with `PROVEN` or `COUNTEREXAMPLE FOUND` | Total registered obligations (incl. `UNKNOWN`/`UNSUPPORTED`) | Overall bug absence |
| 8. Unsupported / Unresolved Paths | Explicit count of `UNSUPPORTED`, `DYNAMIC`, `UNKNOWN`, `TIMED_OUT` paths | Total candidate paths/obligations | Clean bill of health |
