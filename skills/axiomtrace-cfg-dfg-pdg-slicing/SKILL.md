---
name: axiomtrace-cfg-dfg-pdg-slicing
description: >-
  Guides intra- and interprocedural Control Flow Graph (CFG), Data Flow Graph
  (DFG), Program Dependence Graph (PDG), and deterministic program slicing in
  AXIOMTRACE. Use when building flow graphs, modeling exceptions, or slicing code.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "control-flow-analysis, data-flow-analysis, program-dependence-graphs, program-slicing"
---

# AXIOMTRACE CFG, DFG, PDG & Program Slicing

Build sound intra- and interprocedural CFG, DFG, and PDG structures—including exceptional control flow and aliasing assumptions—to power deterministic backward/forward program slicing.

## Scope and Prerequisites

- **Use when:** Implementing basic-block CFGs, reaching definitions/def-use DFGs, control+data dependence PDGs, or backward/forward slices.
- **Prerequisites:** Requires normalized AST IR and cross-file symbol/call graph (`axiomtrace-symbol-and-callgraph`).
- **Reference:** See [references/graph-correctness.md](references/graph-correctness.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Construct intraprocedural CFG:** Partition statements into basic blocks; explicitly model conditional branches, loops, short-circuit operators, `return`/`yield`, `finally`, and exceptional edges (`try`/`except`/`raise`).
2. **Construct DFG (Def-Use / SSA-like chains):** Track variable/field definitions and uses; explicitly document heap/aliasing/container approximations (`field-sensitive`, `flow-sensitive`, or `conservative-may-alias`).
3. **Construct PDG:** Combine CFG post-dominator control-dependence edges with DFG data-dependence edges inside each procedure, linked across procedures via call/return/parameter-binding edges.
4. **Implement deterministic slicing:** Given a slicing criterion `(node_id, variable_or_state)`, compute reproducible backward/forward PDG slices bounded by declared depth/node limits; record truncation if bounds trigger.
5. **Validate graph invariants:** Assert entry/exit reachability, no dangling edges, exceptional-path presence, and slice minimality/soundness on test fixtures.

## Expected Inputs and Outputs

- **Inputs:** Normalized AST IR, `CallGraph`, slicing criterion or target invariant node.
- **Outputs:** `CFG`, `DFG`, `PDG` graph artifacts (`rustworkx`/`networkx`), slice subgraphs with truncation metadata.

## Acceptance Criteria

- Exceptional control flow (`try`/`except`/`finally`, early returns, rollback paths) is explicitly represented.
- Slice output is deterministic and records explicit `is_truncated` / `unresolved_edges_encountered` flags.
- Aliasing and interprocedural summary assumptions are explicitly recorded on the graph metadata.

## Failure-Handling Procedure

- **Unbounded fixpoint / cycle explosion:** Enforce iteration cap, widen/over-approximate to conservative `TOP`, and mark affected dataflow facts `OVER_APPROXIMATED`.
- **Encountered `UNRESOLVED` call during interprocedural slice:** Halt optimistic pruning, flag `INCOMPLETE_SLICE_EXTERNAL_OR_DYNAMIC`, and expose the boundary node.

## Security Constraints

- Bound graph size and fixpoint iterations against pathological inputs to prevent memory/CPU exhaustion.

## Verification Procedure

1. Run structural graph-invariant checks (valid node IDs, connected entry/exit, post-dominator sanity).
2. Test backward slices across multi-file calls and `try/except/finally` rollback defects.
3. Verify determinism across repeated runs.
