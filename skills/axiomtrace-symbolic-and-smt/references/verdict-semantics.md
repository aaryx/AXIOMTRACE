# Six-State Verification Verdict Lattice

| Verdict | Mathematical Meaning | Allowed UI / Report Label |
| :--- | :--- | :--- |
| `PROVEN` | `unsat(PC /\ ~Inv)` across ALL feasible paths under declared model | `PROVEN (within declared model)` |
| `COUNTEREXAMPLE FOUND` | `sat(PC /\ ~Inv)` with validated concrete witness input | `COUNTEREXAMPLE FOUND` |
| `NOT VIOLATED WITHIN BOUND` | `unsat` up to loop/call depth `k`; deeper paths unexplored | `BOUNDED PASS (k=...)` |
| `UNKNOWN` | Solver timeout, resource cap, or incomplete decision procedure | `UNKNOWN (INCOMPLETE)` |
| `UNSUPPORTED` | Construct/theory outside current SMT encoder scope | `UNSUPPORTED` |
| `NOT EVALUATED` | Obligation queued or aborted prior to solver invocation | `NOT EVALUATED` |

**Invariant:** `UNKNOWN`, `UNSUPPORTED`, and `NOT EVALUATED` MUST NEVER be collapsed into `PROVEN` or `PASS`.
