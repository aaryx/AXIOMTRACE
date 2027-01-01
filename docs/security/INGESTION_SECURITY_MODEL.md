# Ingestion Security Model

AXIOMTRACE treats every target repository, directory entry, filename, symlink, `.git/` structure, and file byte sequence as **untrusted hostile input**.

## Enforced Security Invariants

1. **Zero Target Code Execution:** No Python `import`, `exec`, `eval`, `setup.py`, `conftest.py`, `.git/hooks`, or `.git/config` commands are executed. Git `HEAD` revision resolution uses bounded pure-Python file reads strictly confined to `.git/`.
2. **Containment & Link Rejection:** `PathSecurityPolicy` rejects `..` traversal, absolute paths, drive-letter changes, UNC paths (`\\server\share`), extended-length paths (`\\?\`), Alternate Data Streams (`:`), Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1..9`, `LPT1..9`), control chars, symlinks, Windows junctions, and Windows `FILE_ATTRIBUTE_REPARSE_POINT` directories/files.
3. **Bounded Memory & CPU:** Directory traversal uses an explicit bounded `deque` (`max_dir_depth`, `max_file_count`, `max_total_bytes`, `deadline_seconds`), file reads stream in `<=64 KiB` chunks capped at `max_file_bytes`, and CST/IR walks are iterative (`max_ast_depth`, `max_ir_nodes`).
4. **No Secret / Full-Source Leakage:** Diagnostics emit only structured codes, relative paths, and byte/line spans—never full source payloads or environment secrets.
