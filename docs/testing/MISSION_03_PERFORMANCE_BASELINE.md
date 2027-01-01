# Mission 03 Engineering Performance Baseline

**Purpose:** Reproducible baseline timings and peak memory for Mission 03 Components 5–6 (`tools/benchmarks/measure_graph_baseline.py`). *Engineering baseline only — not validation of research hypotheses H1–H4.*

## Environment & Methodology
- **OS:** `Windows-11-10.0.26300-SP0`
- **Processor / Architecture:** `AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD | AMD64`
- **Python:** `3.12.16 (main, Dec 15 2026, 20:46:48) [MSC v.1944 64 bit (AMD64)]`
- **Locked Library Versions:** `tree-sitter==0.27.0`, `tree-sitter-python==0.25.0`, `pydantic==2.14.4`, `rustworkx==0.18.1`
- **Methodology:** Deterministic synthetic cross-file package generator (`seed=20270101`), `N = 25, 100, 250` linked modules (`+1` `__init__.py`), 3 repeated runs per tier, `tracemalloc` peak Python heap measurement.

## Measured Results (Mean Timing / Max Peak Traced Heap over 3 Runs)

| Modules (`N` / Files) | Source Bytes | Symbols / Refs | Symbol Table (ms) | Imports (ms) | Calls (ms) | Graph Build (ms) | Graph Nodes / Edges | Unresolved Refs | Peak Traced Heap |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `25` (`26`) | `6,495` | `300 / 351` | `135.17` | `6.75` | `17.28` | `97.97` | `552 / 872` | `0` | `5,958.5 KiB` |
| `100` (`101`) | `26,140` | `1,200 / 1,401` | `530.69` | `27.86` | `73.74` | `441.93` | `2,202 / 3,497` | `0` | `24,582.6 KiB` |
| `250` (`251`) | `66,475` | `3,000 / 3,501` | `1,398.87` | `70.45` | `249.85` | `1,245.02` | `5,502 / 8,747` | `0` | `60,255.1 KiB` |

## Cross-Stage Notes
- Compare proportionally rather than equating stages with Mission 02 (`N=250`: `54.8 KiB` in `~1.38 s` for ingestion+inventory+parse+IR vs `66.5 KiB` in `~2.96 s` total for symbol table + import/call resolution + `rustworkx` graph export).
- Growth from `N=25` to `N=250` (10× files) remains roughly linear across symbol indexing (`~10.3×`), import resolution (`~10.4×`), graph assembly (`~12.7×`), and traced heap (`~10.1×`, `~58.8 MiB` at `8,747` edges).
