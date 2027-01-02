# Component 4e — Program Dependence Graph (PDG)

> **Status:** Implemented in [`src/axiomtrace/pdg/`](../../src/axiomtrace/pdg/) (Mission 04: `M04.5`).

## 1. Purpose & Responsibility

Unifies intraprocedural control dependencies (derived via Ferrante et al. 1987 post-dominance frontiers), intraprocedural DFG edges, cross-file interprocedural call/return edges, and unresolved/unknown effect boundaries into a single evidence-backed `ProgramDependenceGraph`.

## 2. Dominator & Post-Dominator Formulation

1. Restrict dominator computation (`_compute_idom`) to CFG-reachable blocks (`is_reachable_from_entry == True`); unreachable dead blocks never enter PDG control/data edges.
2. Augment reverse CFG with a **synthetic exit node (`__SYNTHETIC_PDG_EXIT__`)** linked from both `cfg.exit_block_id`, virtual `ENTRY -> EXIT` edge, **and** any reachable non-terminating blocks/SCCs that cannot reach `cfg.exit_block_id` (e.g., exit-less infinite `while True:` loops).
3. Compute post-dominator frontiers cleanly (`ProcedureDominanceSummary.used_synthetic_exit = True`, recording `had_non_terminating_nodes` and `non_terminating_block_ids`).

```mermaid
flowchart LR
    ENT["ENTRY / PARAMETER"] -->|CONTROL_DEPENDENCY| STMT["STATEMENT / PREDICATE / LOOP_HEADER"]
    STMT -->|DATA_DEPENDENCY / POSSIBLE_DEPENDENCY| USE["Consumer STATEMENT"]
    CALL["Caller STATEMENT"] -->|CALL_DEPENDENCY| CALLEE["Callee PARAMETER / ENTRY"]
    RET["Callee RETURN"] -->|RETURN_DEPENDENCY| CALL
    CALL -->|UNKNOWN_DEPENDENCY| UNK["UNRESOLVED_BOUNDARY"]
```

## 3. Dependency Edge Taxonomy (`PDGEdgeKind`)

- `CONTROL_DEPENDENCY`
- `DATA_DEPENDENCY` (`DEFINITE_DEPENDENCY`)
- `POSSIBLE_DEPENDENCY` (`POSSIBLE_DEPENDENCY` / merges / aliasing)
- `CALL_DEPENDENCY` (argument-to-parameter across call sites)
- `RETURN_DEPENDENCY` (callee return back to call site)
- `UNKNOWN_DEPENDENCY` (`UNRESOLVED_DEPENDENCY`, `UNSUPPORTED_OPERATION`, `UnknownEffectRecord`, `UnresolvedFlowBoundary`)

All PDG edges set `is_fabricated: bool = False`, serialize deterministically (`axiomtrace.pdg.v1`), and pass structural `validate_pdg` checks (zero duplicate IDs, zero dangling endpoints).
