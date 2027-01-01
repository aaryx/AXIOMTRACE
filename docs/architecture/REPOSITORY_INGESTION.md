# Component 1: Secure Repository Ingestion

**Module:** `src/axiomtrace/ingestion/` (`policies.py`, `path_guard.py`, `filesystem.py`, `repository.py`)

## Responsibilities
- Validate local source directory roots (`ingest_repository`) in strictly read-only mode.
- Enforce `PathSecurityPolicy` against path traversal, UNC/extended-length/drive escapes, Alternate Data Streams, Windows reserved device names, control characters, symlinks, Windows directory junctions, and Windows reparse points (`FILE_ATTRIBUTE_REPARSE_POINT`).
- Perform iterative breadth-first traversal bounded by `ResourceLimits` (`max_dir_depth`, `max_file_count`, `max_total_bytes`, `max_file_bytes`, `deadline_seconds`), emitting explicit `incomplete=True` diagnostics on exhaustion.
- Extract optional `.git/HEAD` revision metadata in pure Python without running `git` subprocesses or `.git/hooks` / `.git/config`.

## Ingestion Lifecycle

```mermaid
flowchart TD
    Root["Local Path Input"] --> CheckRoot{"Exists, Directory, Not Link?"}
    CheckRoot -->|No| Err["Raise IngestionError"]
    CheckRoot -->|Yes| GitMeta["Pure-Python .git/HEAD Inspection"]
    GitMeta --> Queue["BFS Traversal Queue (depth <= max_dir_depth)"]
    Queue --> LinkCheck{"Reparse / Symlink / Junction?"}
    LinkCheck -->|Yes| Unsafe["Record UNSAFE_PATH + Diagnostic"]
    LinkCheck -->|No| PathGuard["Validate Relative Path + Containment"]
    PathGuard -->|Invalid| Unsafe
    PathGuard -->|Valid| CapCheck{"File Count / Total Bytes / Deadline OK?"}
    CapCheck -->|Exceeded| Incomplete["Mark incomplete=True + RESOURCE_LIMIT_BLOCKED"]
    CapCheck -->|OK| BoundedRead["O_RDONLY Bounded Chunk Read + fstat Check"]
    BoundedRead --> Record["IngestedFileRecord (SHA-256 + Status)"]
```
