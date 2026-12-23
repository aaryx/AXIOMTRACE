# AXIOMTRACE Adapter Boundaries

| Capability | Reuse via Adapter | AXIOMTRACE Core Contribution |
| :--- | :--- | :--- |
| Concrete Syntax Parsing | `tree-sitter` | Language-agnostic normalized IR + unparsed span accounting |
| Structural Code Graph | `trailmark` / `rustworkx` | Business workflow graphs, explicit edge-uncertainty model, PDG slicing |
| Pattern Rules / SAST | `semgrep`, `codeql`, `bandit` | Cross-file invariant violation correlation & SARIF ingestion |
| Symbolic / SMT Solving | `z3-solver` (plus `CrossHair` baseline) | Business-logic state-machine & authorization constraint encoding |
| Findings Exchange | `sarif-spec` (SARIF 2.1.0) | Evidence-provenance & uncertainty-calibrated audit ledger |
