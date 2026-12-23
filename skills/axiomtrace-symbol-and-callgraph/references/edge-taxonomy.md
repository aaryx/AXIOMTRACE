# Call Graph Edge Taxonomy (Conservative Modeling)

| Edge Kind | Meaning | Reachability Interpretation | Coverage Impact |
| :--- | :--- | :--- | :--- |
| `RESOLVED` | Unique static target proven by lexical/import/type resolution | Definite edge | Counts toward resolved edge coverage |
| `CANDIDATE` | Bounded set of plausible targets (e.g., virtual/interface/union dispatch) | May-reach any candidate | Tracked separately; expands blast radius |
| `DYNAMIC` | Reflective or computed target (`getattr`, `eval`, dynamic registry) | Conservative unknown target | Marks downstream path `UNCERTAIN` |
| `UNRESOLVED` | Target cannot be determined statically (missing file, parse error) | Cannot prove non-existence | Must NEVER be treated as unreachable |
| `EXTERNAL_DEPENDENCY` | Call crosses into unanalyzed stdlib or third-party package | Modeled via summary/stub or unknown | Requires summary assumption record |
