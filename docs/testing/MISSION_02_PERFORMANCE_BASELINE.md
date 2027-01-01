# Mission 02 Engineering Performance Baseline

**Purpose:** Baseline engineering throughput and memory measurements for Components 1–4 (`tools/benchmarks/measure_foundation_baseline.py`). *Not a validation of research hypotheses H1–H4.*

## Environment Specification
- **OS:** `Windows-11-10.0.26300-SP0`
- **Processor / Architecture:** `AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD | AMD64`
- **Python:** `3.12.16 (main, Dec 15 2026, 20:46:48) [MSC v.1944 64 bit (AMD64)]`
- **Key Library Versions:** `tree-sitter==0.27.0`, `tree-sitter-python==0.25.0`, `pydantic==2.14.4`
- **Methodology:** Deterministic synthetic Python repository generator (`seed=20270101`), 3 repeated runs per scale tier, `tracemalloc` peak Python heap measurement.

## Measured Results (Mean of 3 Runs)

| Files (`N`) | Source Bytes | Generated IR Nodes | Ingest (ms) | Inventory (ms) | Parse (ms) | IR Norm (ms) | Throughput | Peak Traced Memory |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- | ---: |
| `25` | `5,463` | `1,025` | `43.50` | `1.33` | `19.31` | `77.46` | `176.5 files/s` (`37.7 KiB/s`) | `527.5 KiB` |
| `100` | `21,874` | `4,100` | `157.62` | `4.97` | `79.60` | `304.33` | `183.0 files/s` (`39.1 KiB/s`) | `1,376.1 KiB` |
| `250` | `54,847` | `10,250` | `376.07` | `12.86` | `206.30` | `787.82` | `180.8 files/s` (`38.7 KiB/s`) | `3,078.9 KiB` |

## Observations
- Throughput remains stable (`~176–183 files/s`) from `25` to `250` files with linear memory growth (`~3 MiB` traced at `10,250` IR nodes).
- IR normalization (`Pydantic` model instantiation per node) dominates CPU cost (`~57%` of pipeline time) and is the primary optimization candidate if large-repo latency becomes a bottleneck in Mission 03+.
