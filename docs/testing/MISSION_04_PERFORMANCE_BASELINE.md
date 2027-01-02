# Mission 04 Engineering Performance Baseline

**Purpose:** Reproducible baseline timings, graph sizes, slice-to-graph reduction ratios, and peak memory for Mission 04 CFG, DFG, Interprocedural DFG, PDG, Program Slicing, and FastAPI Workflow Extraction ([`tools/benchmarks/measure_m04_baseline.py`](../../tools/benchmarks/measure_m04_baseline.py)). *Engineering baseline only — not validation of research hypotheses H1–H4.*

## Environment & Methodology
- **OS:** `Windows-11-10.0.26300-SP0`
- **Processor / Architecture:** `AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD | AMD64`
- **Python:** `3.12.16` (`python_version`)
- **Locked Library Versions:** `pydantic==2.14.4`, `tree-sitter==0.27.0`
- **Methodology:** Deterministic synthetic cross-file FastAPI + `try/except/finally` + branch generator (`seed=20270102`), `N = 10, 25, 50` linked modules (`N+2` Python files including `svc/__init__.py` and `svc/main.py`), 3 repeated runs per scale tier, `tracemalloc` peak Python heap measurement.

## Measured Results (Mean Timing over 3 Runs / Max Peak Traced Heap)

| Modules (`N` / Files) | Source Bytes | CFGs / Blocks | PDG Nodes / Edges | Bwd Slice Nodes (`Ratio`) | Fwd Slice Nodes (`Ratio`) | FastAPI Routes | CFG (ms) | DFG (ms) | Interproc (ms) | PDG (ms) | Bwd Slice (ms) | Fwd Slice (ms) | Workflows (ms) | Peak Traced Heap |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `10` (`12`) | `4,768` | `33 / 219` | `312 / 581` | `55` (`0.1763`) | `53` (`0.1699`) | `10` | `78.385` | `325.052` | `9.432` | `103.607` | `4.010` | `3.007` | `52.460` | `6,136.48 KiB` |
| `25` (`27`) | `11,947` | `78 / 534` | `762 / 1,436` | `55` (`0.0722`) | `53` (`0.0696`) | `25` | `189.184` | `690.973` | `20.768` | `239.161` | `6.640` | `5.452` | `131.719` | `15,142.54 KiB` |
| `50` (`52`) | `23,921` | `153 / 1,059` | `1,512 / 2,861` | `55` (`0.0364`) | `53` (`0.0351`) | `50` | `312.514` | `1,392.658` | `65.544` | `511.692` | `12.523` | `12.781` | `273.235` | `29,959.91 KiB` |

## Scalability Observations
- **Sub-linear slice growth (`O(slice)` vs `O(repo)`):** On chained cross-file service modules, backward slice size remained invariant (`55` nodes) as repository PDG nodes grew `4.85×` (`312 -> 1,512`), shrinking the slice-to-graph ratio from **`17.63%`** down to **`3.64%`** (`12.52 ms` slice latency at `1,512` PDG nodes / `2,861` PDG edges).
- **Stage Scaling (`10 -> 50` modules, 5× modules / 4.85× PDG nodes):**
  - CFG construction scaled `3.99×` (`78.39 ms -> 312.51 ms`)
  - DFG reaching definitions scaled `4.28×` (`325.05 ms -> 1,392.66 ms`)
  - PDG construction scaled `4.94×` (`103.61 ms -> 511.69 ms`)
  - Peak traced memory scaled `4.88×` (`6,136.48 KiB -> 29,959.91 KiB`, `~29.3 MiB`)
