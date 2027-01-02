# Component 7 — Static FastAPI Workflow Discovery & Tier 5 Coverage

> **Status:** Implemented in [`src/axiomtrace/workflows/`](../../src/axiomtrace/workflows/), [`src/axiomtrace/coverage/graph_symbol_coverage.py`](../../src/axiomtrace/coverage/graph_symbol_coverage.py), and [`src/axiomtrace/pipeline.py`](../../src/axiomtrace/pipeline.py) (Mission 04: `M04.7`).

## 1. Purpose & Responsibility

Statically discovers FastAPI applications (`FastAPI`), modular routers (`APIRouter`, `include_router`), HTTP route decorators, literal/dynamic paths, `Depends(...)` dependency guards, and cross-file downstream service call chains without importing, starting, or executing target web apps.

## 2. Static Extraction & Uncertainty Preservation

- **Supported Constructs:**
  - Direct/aliased `fastapi` imports (`FastAPI`, `APIRouter`, `Depends`, `import fastapi`, `from fastapi import *`)
  - Static literal `prefix="..."` and route `path="..."` decoded via safe `ast.literal_eval` (f-strings/expressions are flagged non-literal without evaluation)
  - Decorator methods: `get`, `post`, `put`, `delete`, `patch`, `options`, `head`, `trace`, `api_route`, `websocket`
  - Parameter-level, decorator-level, router-level, and `include_router` `Depends(...)` extraction + bounded cross-file `CallResolutionResult` reachability
- **Explicit Uncertainty (`WorkflowUncertaintyKind`):**
  - `DYNAMIC_ROUTE_PATH`, `DYNAMIC_DECORATOR`, `DYNAMIC_ROUTER`
  - `UNRESOLVED_DEPENDENCY`
  - `MIDDLEWARE_UNMODELED` (`add_middleware` / `@app.middleware`)
  - `EXTERNAL_OR_DB_EFFECT` (external HTTP/DB module calls)
  - `INCOMPLETE_CALL_GRAPH` (`max_call_depth` cap reached)
- **Strict Non-Verification Disclaimer:** Every `WorkflowEntrypoint` enforces `invariant_verified=False` (`"Static workflow discovery only; business invariants not yet verified"`). Discovering `get_current_user` never counts as proof of authorization enforcement.

## 3. Tier 5 Workflow Coverage Semantics (`Tier5WorkflowCoverage`)

- Enabled (`implemented=True`) inside `run_graph_pipeline` via `compute_tier5_workflow_coverage(workflow_result, ...)`.
- Calling `compute_tier5_workflow_coverage()` with `workflow_result=None` returns `NOT_IMPLEMENTED` transparently.
- Repositories with 0 FastAPI entrypoints and 0 dynamic uncertainties report `EMPTY_DENOMINATOR` (never `100%`). Dynamic route paths/decorators/routers force `denominator_uncertain=True` and `CoverageStatus.DENOMINATOR_UNCERTAIN`.
