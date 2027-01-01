# Component 2: Deterministic Source Inventory

**Module:** `src/axiomtrace/inventory/` (`exclusions.py`, `models.py`, `manifest.py`, `scanner.py`)

## Responsibilities
- Classify every ingested entry into explicit `FileStatus` categories without silently omitting unsupported, unreadable, or unsafe files.
- Detect Python source files (`.py`, `.pyi`), UTF-8 / UTF-8-BOM / binary-null / invalid-encoding states, and `LF`/`CRLF`/`MIXED`/`NONE` line endings.
- Apply configurable `ExclusionPolicy` (`.git`, `.venv`, `venv`, `__pycache__`, `build`, `dist`, `node_modules`, caches) separately from unsupported/unknown files.
- Produce deterministic `SourceInventoryManifest` JSON sorted by `relative_path` with content-derived `file_id` and `snapshot_id` (free of host paths and timestamps).

> **Gitignore Policy:** `.gitignore` inside untrusted repositories is NOT executed or automatically treated as a silent exclusion filter.

## Inventory Status Transitions

```mermaid
stateDiagram-v2
    [*] --> DISCOVERED : Ingested by Component 1
    DISCOVERED --> EXCLUDED_BY_POLICY : Matches ExclusionPolicy
    DISCOVERED --> UNSAFE_PATH : Failed PathGuard / Reparse check
    DISCOVERED --> OVERSIZED : Exceeds max_file_bytes
    DISCOVERED --> UNREADABLE : Open / Permission error
    DISCOVERED --> CHANGED_DURING_ANALYSIS : Post-open fstat mismatch
    DISCOVERED --> RESOURCE_LIMIT_BLOCKED : Global file/byte/depth/deadline cap
    DISCOVERED --> ELIGIBLE : Detected Python (.py/.pyi)
    DISCOVERED --> UNSUPPORTED_LANGUAGE : Non-Python regular file
```
