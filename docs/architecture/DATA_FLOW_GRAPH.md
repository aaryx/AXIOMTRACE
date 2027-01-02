# Component 4c — Intraprocedural Data Flow Graph (DFG)

> **Status:** Implemented in [`src/axiomtrace/dfg/`](../../src/axiomtrace/dfg/) (Mission 04: `M04.3`).

## 1. Purpose & Responsibility

Computes conservative intraprocedural reaching definitions and def-use dependencies (`FunctionDFG`, `RepositoryDFGSet`) over M04.1/M04.2 CFGs without suppressing aliasing, mutable containers, or unresolved side effects.

## 2. Monotone Fixpoint & Conservative Semantics

- **Lattice & Transfer:** Forward subset lattice over `def_id` sets ordered by $\subseteq$ with join operator $\sqcup = \cup$:
  $$OUT[B] = (IN[B] \setminus KILL[B]) \cup GEN[B], \qquad IN[B] = \bigcup_{P \in \mathrm{preds}(B)} OUT[P]$$
- **Entry Unbound Sentinel:** Entry `IN` seeds parameter definitions plus `UNBOUND_SENTINEL:<var>` per referenced local variable. Unconditional scalar assignment kills `UNBOUND_SENTINEL`; branch-only definitions preserve the sentinel into merges, flagging `is_potentially_unbound` / `is_definitely_unbound`.
- **Order Inside Statements:** RHS uses (`used_names`) are evaluated against `cur_reach` strictly *before* LHS writes (`defined_names`), preserving self-updates (`total = total + item`) and loop-carried dependencies.
- **Explicit Dependency Taxonomy (`DataFlowEdgeKind`):**
  1. `DEFINITE_DEPENDENCY` (single non-sentinel scalar reaching def with zero conservative side effects on that name)
  2. `POSSIBLE_DEPENDENCY` (branch merges, loops, aliasing, container/attribute mutation, or non-converged worklist)
  3. `UNRESOLVED_DEPENDENCY` (definitely unbound read / missing definition)
  4. `UNSUPPORTED_OPERATION` (uses anchored inside `CFGBlockKind.UNSUPPORTED`)
- **Unknown Side-Effect Records (`UnknownEffectKind`):** `ALIASING`, `MUTABLE_CONTAINER` (`x[i] = ...`, `.append(...)`), `ATTRIBUTE_MUTATION`, `DYNAMIC_DISPATCH`, `EXTERNAL_CALL`, `REFLECTION` (`getattr`/`eval`/`exec`), `GLOBAL_STATE`, `CLOSURE_MUTATION` (`nonlocal`), and `UNSUPPORTED_CONSTRUCT`. Affected targets never strongly kill prior definitions.

## 3. Bounded Convergence

Worklist iterations are bounded (`max_worklist_iterations`, defaulting to `max(64, len(blocks) * 20)`). Exceeding the bound sets `converged = False`, emits `DiagnosticCode.RESOURCE_LIMIT_EXCEEDED`, marks `completeness = "INCOMPLETE"`, and downgrades affected edges to `POSSIBLE_DEPENDENCY`.
