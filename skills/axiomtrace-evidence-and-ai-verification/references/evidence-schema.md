# Mandatory 9-Field Evidence Provenance Schema

Every confirmed finding MUST carry:
1. `repo_revision`: Git commit SHA (or content-tree digest if uncommitted)
2. `file_path`: Repo-relative POSIX path
3. `symbol`: Canonical `SymbolId`
4. `location`: `{start_line, start_col, end_line, end_col}`
5. `invariant_id`: Identifier of violated invariant or rule
6. `execution_path`: Ordered list of `(symbol, file_path, line, edge_kind)` hops
7. `verification_method`: Deterministic/reproducible verifier identifier (never `"LLM_ONLY"`)
8. `supporting_evidence`: Concrete witness values, trace, or failing test reference
9. `assumptions_and_limitations`: Explicit list of solver bounds, external stubs, or unresolved edges
