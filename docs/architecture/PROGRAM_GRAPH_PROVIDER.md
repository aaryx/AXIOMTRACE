# Program Graph Provider Architecture (`ADR-0002`)

Implemented by [`src/axiomtrace/graphs/`](../../src/axiomtrace/graphs/__init__.py): [`models.py`](../../src/axiomtrace/graphs/models.py), [`provider.py`](../../src/axiomtrace/graphs/provider.py), [`rustworkx_provider.py`](../../src/axiomtrace/graphs/rustworkx_provider.py), [`validation.py`](../../src/axiomtrace/graphs/validation.py), [`serialization.py`](../../src/axiomtrace/graphs/serialization.py), and [`trailmark_adapter.py`](../../src/axiomtrace/graphs/trailmark_adapter.py).

## 1. Provider-Independent Contract

```mermaid
flowchart LR
    IR["Normalized IRDocument"] --> Sym["RepositorySymbolTable + Imports + Calls"]
    Sym --> Proto["ProgramGraphProvider Protocol"]
    Proto --> Native["RustworkxProgramGraphProvider (Default)"]
    Proto -.->|"Optional [trailmark] Extra"| TM["TrailmarkCompatibilityReport / Deferred Adapter"]
    Native --> Graph["ProgramGraphDocument (JSON + SHA-256 hash)"]
    Graph --> Query["callers_of / callees_of / reachable_from / paths_between"]
```

- **Default Backend (`RustworkxProgramGraphProvider`):** Materializes immutable Pydantic `ProgramGraphDocument` graphs and executes bounded cycle-safe BFS (`max_depth`, `max_nodes`, `truncated=True`) and `all_simple_paths` over `rustworkx.PyDiGraph`.
- **Deferred Extension Hook:** `GraphMetadata.cfg_dfg_pdg_status = "NOT_IMPLEMENTED_DEFERRED_TO_MISSION_04"` explicitly prevents premature CFG/DFG/PDG claims in Mission 03.
- **Optional Trailmark Adapter (`trailmark_adapter.py`):** Per `ADR-0002` and `ADR-0006`, `probe_trailmark_adapter()` detects `[project.optional-dependencies] trailmark>=0.10.0,<0.11` non-destructively via `importlib.util.find_spec`. In core installations without `tree-sitter-language-pack`, Trailmark remains cleanly deferred rather than a mandatory dependency.
