# Static Cross-File Import Resolution Specification

Implemented by [`src/axiomtrace/symbols/import_resolver.py`](../../src/axiomtrace/symbols/import_resolver.py).

## 1. Static Resolution Guarantees

- **Zero Target Execution:** Never invokes `importlib` on target code, `setup.py`, or package initializers. External third-party roots are validated via `extract_declared_dependencies()` (bounded non-symlink `tomllib` read of `[project.dependencies]`, `[project.optional-dependencies]`, `[dependency-groups]`) and compile-time `sys.stdlib_module_names`.
- **Resolution States (`ImportResolutionStatus`):**
  - `RESOLVED_INTERNAL`: Internal modules, `pkg/__init__.py` packages, repo namespace packages (`ns_only/`), relative imports (`.core`, `..pkg`), and bounded multi-hop re-exports (`max_reexport_hops=8`).
  - `RESOLVED_EXTERNAL`: Python stdlib or dependencies explicitly declared in the target repository manifest (host-installed packages absent from the target manifest remain `UNRESOLVED`).
  - `AMBIGUOUS`: Multiple internal module candidates (e.g., colliding `dup.py` and `src/dup.py`) or circular re-export cycles.
  - `UNRESOLVED`: Missing internal modules/symbols, unverified external packages, relative imports escaping top-level package bounds, or re-export depth limit exceeded.
  - `DYNAMIC`: `importlib.import_module(...)` and `__import__(...)` invocations.
  - `UNSUPPORTED`: Wildcard imports (`from mod import *`).
- **Cycle Safety:** Internal module import cycles are detected via bounded iterative DFS (`ImportCycleRecord`) without infinite recursion.
