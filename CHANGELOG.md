# Changelog

All notable changes to AXIOMTRACE are documented in this file.

## [0.3.0-dev] - 2027-01-02 (Mission 04)

### Added
- **Control Flow & Exceptional Control Flow (`src/axiomtrace/cfg/`):**
  - Intraprocedural `FunctionCFG` / `RepositoryCFGSet` supporting basic blocks, `if`/`elif`/`else`, `while`/`for` zero-iteration escape & `else` clauses, `break`/`continue`/`return`/`raise`, short-circuit Boolean & ternary expressions, impossible fallthrough suppression, and JSON validation (`axiomtrace.cfg.v1`).
  - Exceptional control flow (`try`/`except [as err]`/`else`/`finally`), distinct abrupt `finally` unwinding paths for `return`/`break`/`continue`, per-occurrence statement IDs, bounded `_MAX_FINALLY_UNWIND_DEPTH`, and conservative `with`/`async`/`yield` uncertainty.
- **Data Flow & Bounded Interprocedural Analysis (`src/axiomtrace/dfg/`):**
  - Monotone worklist reaching definitions with entry `UNBOUND_SENTINEL`, conservative non-killing tracking across aliasing, mutable containers, attributes, globals, closures, reflection, and external/unresolved calls, plus `axiomtrace.dfg.v1` JSON roundtrip and validation.
  - Bounded cross-file `interprocedural.py` (`CalleeSummary`, positional/keyword arg binding, mutually recursive summary fixpoint, `*args`/`**kwargs` & candidate/external boundaries, hard `InterproceduralLimits` emitting `INCOMPLETE`).
- **Evidence-Backed PDG & Program Slicing (`src/axiomtrace/pdg/`):**
  - Ferrante post-dominance frontier `ProgramDependenceGraph` using synthetic-exit augmentation (`__SYNTHETIC_PDG_EXIT__`) handling exit-less infinite loops, unreachable exclusion, and all 6 dependency kinds (`CONTROL_DEPENDENCY`, `DATA_DEPENDENCY`, `POSSIBLE_DEPENDENCY`, `CALL_DEPENDENCY`, `RETURN_DEPENDENCY`, `UNKNOWN_DEPENDENCY`).
  - Bounded cycle-safe forward/backward slicing (`slicing.py`) supporting 7 selector criteria, dependency-kind filtering, unresolved-boundary transparency, truncation flags, and slice-to-graph ratio reporting.
- **Static FastAPI Workflow Discovery & Tier 5 Coverage (`src/axiomtrace/workflows/`, `coverage/`, `pipeline.py`):**
  - Purely static `FastAPI` / `APIRouter` / `include_router` / `Depends(...)` / cross-file service chain extractor enforcing `invariant_verified=False` and recording dynamic route, middleware, and DB/external uncertainty.
  - Enabled live `Tier5WorkflowCoverage` (`implemented=True`) inside `run_graph_pipeline` with honest `EMPTY_DENOMINATOR` / `DENOMINATOR_UNCERTAIN` / `INCOMPLETE_COVERAGE` / `COMPLETE_COVERAGE` states.
- **Hardening & Baseline (`tools/benchmarks/measure_m04_baseline.py`):** `128 passed, 1 skipped` locally (`129` total including Unix symlink test on Ubuntu), `93%` branch coverage across M04 modules, expanded `call_resolver.py` tests (`91%`), hostile-repo non-execution & deep-nesting security tests, Hypothesis end-to-end properties, and seeded 10/25/50-module benchmarks.

## [0.2.0-dev] - 2027-01-01 (Mission 03)

### Added
- **Component 5 (`src/axiomtrace/symbols/`):**
  - Static Python lexical scope & deterministic symbol tables (`MODULE`, `CLASS`, `FUNCTION`, `ASYNC_FUNCTION`, `COMPREHENSION`, `LAMBDA`), LEGB class-scope skip semantics, `global`/`nonlocal`/closure captures, shadowing, dynamic construct flags, canonical JSON roundtrip, and validation.
  - Cross-file static import resolution (`RESOLVED_INTERNAL`, `RESOLVED_EXTERNAL`, `AMBIGUOUS`, `UNRESOLVED`, `DYNAMIC`, `UNSUPPORTED`) with relative/package/`src/`/namespace support, bounded re-export chains, iterative cycle detection, and safe `pyproject.toml` dependency manifest parsing via `tomllib`.
  - Conservative interprocedural call-target resolution accounting for 100% of IR call sites with explicit `RESOLVED`, `MULTIPLE_CANDIDATES`, `EXTERNAL`, `UNSUPPORTED`, and `UNRESOLVED` classifications.
- **Component 6 (`src/axiomtrace/graphs/`):**
  - Provider-independent `ProgramGraphProvider` protocol, canonical `ProgramGraphDocument` node/edge schema with explicit `EdgeCertainty`, `rustworkx.PyDiGraph`-backed bounded cyclic traversal & path queries, structural validator, and optional deferred `trailmark` probe (`ADR-0002`).
- **Semantic Coverage Tiers 3–5 (`src/axiomtrace/coverage/` & `pipeline.py`):**
  - `Tier3SymbolCoverage`, `Tier4GraphCoverage`, `Tier5WorkflowCoverage` (`NOT_IMPLEMENTED`), and `run_graph_pipeline`.
- **Verification & Benchmarks:** `92`-test suite (`91 passed, 1 skipped` locally on Windows; `92 passed` on Ubuntu CI), `92%` repo-wide branch coverage, cross-file FastAPI commerce fixture, Hypothesis graph properties, zero-execution security tests, and seeded Mission 03 performance baseline.

## [0.1.0-dev] - 2027-01-01 (Mission 02)

### Added
- **Components 1–4 (`src/axiomtrace/`):**
  - Read-only `ingestion` subsystem with path/symlink/junction/reparse containment, bounded BFS traversal, pure-Python `.git/HEAD` resolution, and concurrent-change `fstat` guards.
  - Deterministic `inventory` engine classifying files (`ELIGIBLE`, `EXCLUDED_BY_POLICY`, `UNSUPPORTED_LANGUAGE`, `UNREADABLE`, `OVERSIZED`, `UNSAFE_PATH`, `CHANGED_DURING_ANALYSIS`, `RESOURCE_LIMIT_BLOCKED`) with UTF-8/BOM/CRLF/LF inspection.
  - `parsing` subsystem with `ParserAdapter` protocol, `ParserRegistry`, and iterative `PythonTreeSitterParser` (`tree-sitter==0.27.0`, `tree-sitter-python==0.25.0`) distinguishing full, partial, failed, encoding, and resource-limit outcomes.
  - Versioned `ir` subsystem with byte-offset `SourceSpan`, iterative CST-to-IR lowering preserving `UNSUPPORTED` constructs, cycle/span/parent validation, and canonical JSON serialization.
  - Semantic Coverage Tiers 1 & 2 (`coverage/`) with explicit denominators and zero-denominator guards.
- **Verification & Governance:** 65-test suite (`64 passed, 1 skipped` on Windows unprivileged symlink), `92%` branch coverage, seeded performance baseline, GitHub Actions CI (`ubuntu-latest` + `windows-latest`), Dependabot, and repository security policies.

## [0.0.2] - 2026-12-23 (Mission 01)

### Added
- CyberPlayground (`arXiv:2612.18102v1`) primary analysis, 35-source verified literature review, 12-tool competitive matrix, and `H1`–`H4` research hypotheses.
- System architecture specs, preliminary YAML Invariant DSL schema, 7-state verification semantics, 10-metric coverage specification, and threat model.
- Six accepted ADRs (`ADR-0001` through `ADR-0006`) and reproducible Python `3.12` + `uv` lockfile.

## [0.0.1] - 2026-12-23 (Mission 00)

### Added
- Project-scoped 90-skill ecosystem (`76` vetted imported + `14` AXIOMTRACE-native skills), SHA-256 lockfile (`skills.lock.json`), validation/sync utilities, and `AGENTS.md` governance.
