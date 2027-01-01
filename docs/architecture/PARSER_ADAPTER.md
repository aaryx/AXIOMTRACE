# Component 3: Tree-sitter Python Parser Adapter

**Module:** `src/axiomtrace/parsing/` (`protocol.py`, `registry.py`, `diagnostics.py`, `python_parser.py`)

## Responsibilities
- Provide `ParserAdapter` protocol and `ParserRegistry` decoupling downstream IR from parser backends.
- Parse eligible Python byte buffers statically via locked `tree-sitter==0.27.0` and `tree-sitter-python==0.25.0` (never calling `importlib` on target code or executing target modules).
- Inspect CSTs iteratively (stack-safe) bounded by `max_parse_bytes` and `max_ast_depth`, extracting `ERROR` and `MISSING` nodes into structured `Diagnostic` records.
- Classify outcomes strictly into `PARSED_FULL`, `PARSED_PARTIAL`, `FAILED`, `UNSUPPORTED_ENCODING`, `RESOURCE_LIMIT_EXCEEDED`, or `NOT_ATTEMPTED`.

## Parser Adapter Flow

```mermaid
flowchart LR
    Bytes["Eligible Python Bytes"] --> SizeCap{"<= max_parse_bytes?"}
    SizeCap -->|No| ResLim["RESOURCE_LIMIT_EXCEEDED"]
    SizeCap -->|Yes| EncCheck{"Valid UTF-8 and No NUL?"}
    EncCheck -->|No| BadEnc["UNSUPPORTED_ENCODING"]
    EncCheck -->|Yes| TS["tree-sitter-python Parse"]
    TS --> Walk["Iterative CST Walk (depth <= max_ast_depth)"]
    Walk -->|Depth Exceeded| ResLim
    Walk --> Classify{"Errors / Missing Nodes?"}
    Classify -->|0 Errors| Full["PARSED_FULL"]
    Classify -->|Partial Valid| Partial["PARSED_PARTIAL"]
    Classify -->|All Error| Failed["FAILED"]
```
