# Component 4: Normalized Intermediate Representation (IR)

**Module:** `src/axiomtrace/ir/` (`source_span.py`, `nodes.py`, `normalization.py`, `validation.py`, `serialization.py`)

## Responsibilities
- Lower Tree-sitter CSTs iteratively (non-recursive) into typed, language-agnostic `IRNode` trees (`IRNodeKind`, `NormalizationStatus`) with deterministic `node_id`s.
- Preserve `ERROR`, `MISSING`, and unrecognized Python constructs (`global`, `nonlocal`, `yield`, `delete`, etc.) explicitly as `SYNTAX_ERROR`, `MISSING_CST`, or `UNSUPPORTED` + `UnsupportedConstruct` records.
- Make **zero** unestablished cross-file symbol resolution, call-target, or dataflow claims (deferred to Mission 03).
- Validate structural integrity (`validate_ir_document`) and serialize deterministically to canonical JSON (`ir_to_json` / `ir_from_json`) with `content_hash` separated from optional runtime telemetry.

## Normalized IR Structure & End-to-End Interaction

```mermaid
flowchart TD
    Ing["1. Ingestion (RepoIngestionResult)"] --> Inv["2. Inventory (SourceInventoryManifest)"]
    Inv -->|"Eligible Python"| Parse["3. PythonTreeSitterParser (ParseResult)"]
    Parse --> Norm["4. Iterative CST->IR Lowerer (IRModule)"]
    Norm --> Val["validate_ir_document (Cycles, Spans, Parents)"]
    Val --> Ser["Canonical JSON + content_hash (No pickle)"]
    Inv --> T1["Tier 1: Source Inventory Coverage"]
    Parse --> T2["Tier 2: Parsing Coverage (Full vs Partial)"]
```
