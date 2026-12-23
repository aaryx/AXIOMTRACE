---
name: axiomtrace-symbol-and-callgraph
description: >-
  Guides cross-file symbol resolution, call graph construction, interprocedural
  dispatch modeling, and conservative edge-uncertainty tracking. Use when
  resolving imports, building call graphs, or handling dynamic/unresolved calls.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "symbol-resolution, cross-file-call-graphs, interprocedural-analysis"
---

# AXIOMTRACE Symbol Resolution & Cross-File Call Graphs

Construct sound, uncertainty-aware cross-file symbol tables and call graphs where ambiguity and unresolved dynamic calls remain first-class graph objects.

## Scope and Prerequisites

- **Use when:** Implementing cross-file import/module resolution, class hierarchy/MRO dispatch, callback/higher-order resolution, or Trailmark graph adapters.
- **Prerequisites:** Requires normalized AST IR (`axiomtrace-parsing-and-ast`). Pair with `trailmark` when comparing against Trailmark graphs.
- **Reference:** See [references/edge-taxonomy.md](references/edge-taxonomy.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Build scoped symbol tables:** Track lexical scopes, module exports, imports (relative, aliased, wildcard, re-exported), class inheritance, and shadowed bindings per file.
2. **Resolve cross-file references deterministically:** Link call sites, attribute accesses, and type annotations to canonical `SymbolId` targets across project boundaries.
3. **Classify every call edge explicitly:** Tag every edge as `RESOLVED`, `CANDIDATE` (polymorphic/overloaded/heuristic set), `DYNAMIC` (reflection, `getattr`, function pointer, eval), `UNRESOLVED`, or `EXTERNAL_DEPENDENCY`.
4. **Model interprocedural entrypoints & callbacks:** Identify framework-registered routes, decorators, middleware, hooks, and async tasks as explicit entrypoint/dispatch edges with confidence metadata.
5. **Enforce conservative uncertainty rules:** Never treat a missing edge or `UNRESOLVED` call as proof of unreachability. Propagate uncertainty flags into downstream reachability and coverage metrics.

## Expected Inputs and Outputs

- **Inputs:** Normalized AST IR across repository files, dependency manifests, framework binding rules.
- **Outputs:** Cross-file `SymbolTable`, typed `CallGraph` with edge-confidence taxonomy, and `symbol_resolution_coverage` / `call_edge_coverage` metrics.

## Acceptance Criteria

- Every call site in the AST maps to at least one typed graph edge (including `UNRESOLVED` or `EXTERNAL`—zero dropped call sites).
- Dynamic dispatch (`getattr`, dynamic imports, monkeypatching) explicitly lowers to `DYNAMIC` / `CANDIDATE` edges rather than vanishing.
- Graph export preserves provenance (`callsite_span`, `resolution_rule`, `confidence`).

## Failure-Handling Procedure

- **Ambiguous multi-target resolution:** Emit `CANDIDATE` edges to all plausible targets up to a configured bound; if bound exceeded, emit `UNRESOLVED_OVERFLOW` and flag coverage gap.
- **Circular imports or missing third-party stubs:** Record cycle/missing-stub diagnostics and treat external callees as conservative `EXTERNAL_DEPENDENCY` nodes.

## Security Constraints

- Never execute target modules (`importlib.import_module` on analyzed target code) to resolve symbols; perform purely static resolution.

## Verification Procedure

1. Assert `len(all_ast_callsites) == len(call_sites_accounted_in_graph)`.
2. Run cross-file resolution tests covering re-exports, aliasing, inheritance overrides, decorators, and dynamic dispatch.
3. Differentially compare resolved/unresolved edge counts against `trailmark` on reference fixtures.
