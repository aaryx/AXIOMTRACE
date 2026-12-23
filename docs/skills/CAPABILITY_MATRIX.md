# AXIOMTRACE Skill Capability Matrix

Maps every proposed AXIOMTRACE capability (Section 9, items 1–43) and core engineering category (A–M) to its owning project-local skill(s) and notes residual gaps for future implementation missions.

## 1. Mapping of Section 9 Capabilities (1–43)

| ID | Proposed Capability | Owning AXIOMTRACE Skill | Supporting Imported Skill(s) | Status |
| ---: | :--- | :--- | :--- | :--- |
| 1 | `research-methodology` | `axiomtrace-research-and-novelty` | `create-technical-spike` | Covered (Consolidated) |
| 2 | `literature-review` | `axiomtrace-research-and-novelty` | — | Covered (Consolidated) |
| 3 | `novelty-validation` | `axiomtrace-research-and-novelty` | — | Covered (Consolidated) |
| 4 | `system-architecture` | `axiomtrace-architecture-and-adrs` | `writing-plans`, `diagramming-code` | Covered (Consolidated) |
| 5 | `architecture-decisions` | `axiomtrace-architecture-and-adrs` | `create-architectural-decision-record`, `create-specification` | Covered (Consolidated) |
| 6 | `competitor-benchmarking` | `axiomtrace-architecture-and-adrs`, `axiomtrace-benchmarking-and-eval` | `trailmark`, `codeql`, `semgrep` | Covered (Consolidated) |
| 7 | `tree-sitter-engineering` | `axiomtrace-parsing-and-ast` | `modern-python` | Covered (Consolidated) |
| 8 | `ast-normalization` | `axiomtrace-parsing-and-ast` | `property-based-testing` | Covered (Consolidated) |
| 9 | `symbol-resolution` | `axiomtrace-symbol-and-callgraph` | `trailmark`, `trailmark-summary` | Covered (Consolidated) |
| 10 | `cross-file-call-graphs` | `axiomtrace-symbol-and-callgraph` | `trailmark`, `trailmark-structural` | Covered (Consolidated) |
| 11 | `control-flow-analysis` | `axiomtrace-cfg-dfg-pdg-slicing` | `audit-context-building` | Covered (Consolidated) |
| 12 | `data-flow-analysis` | `axiomtrace-cfg-dfg-pdg-slicing` | `codeql`, `semgrep` | Covered (Consolidated) |
| 13 | `program-dependence-graphs` | `axiomtrace-cfg-dfg-pdg-slicing` | — | Covered (Consolidated) |
| 14 | `interprocedural-analysis` | `axiomtrace-symbol-and-callgraph`, `axiomtrace-cfg-dfg-pdg-slicing` | `trailmark-variant-neighborhood` | Covered (Consolidated) |
| 15 | `program-slicing` | `axiomtrace-cfg-dfg-pdg-slicing` | `slicing-code-context` | Covered (Consolidated) |
| 16 | `business-invariant-modeling` | `axiomtrace-business-invariants` | `spec-to-code-compliance`, `dimensional-analysis` | Covered (Consolidated) |
| 17 | `invariant-dsl` | `axiomtrace-business-invariants` | `create-specification` | Covered (Consolidated) |
| 18 | `state-machine-verification` | `axiomtrace-business-invariants` | `spec-to-code-compliance` | Covered (Consolidated) |
| 19 | `workflow-analysis` | `axiomtrace-business-invariants` | `trailmark-structural` | Covered (Consolidated) |
| 20 | `symbolic-execution` | `axiomtrace-symbolic-and-smt` | `property-based-testing` | Covered (Consolidated) |
| 21 | `smt-verification` | `axiomtrace-symbolic-and-smt` | — | Covered (Consolidated) |
| 22 | `counterexample-generation` | `axiomtrace-symbolic-and-smt` | `reproduce-bug`, `fp-check` | Covered (Consolidated) |
| 23 | `transaction-integrity` | `axiomtrace-business-invariants` | `dimensional-analysis` | Covered (Consolidated) |
| 24 | `authorization-invariants` | `axiomtrace-business-invariants` | `security-review`, `sharp-edges` | Covered (Consolidated) |
| 25 | `semantic-audit-coverage` | `axiomtrace-semantic-coverage` | `coverage-analysis` | Covered (Consolidated) |
| 26 | `audit-obligation-scheduling` | `axiomtrace-anti-satisficing-scheduler` | — | Covered (Consolidated) |
| 27 | `anti-satisficing` | `axiomtrace-anti-satisficing-scheduler` | `audit-integrity` | Covered (Consolidated) |
| 28 | `graph-guided-context-slicing` | `axiomtrace-context-slicing-and-budget` | `slicing-code-context` | Covered (Consolidated) |
| 29 | `llm-budget-optimization` | `axiomtrace-context-slicing-and-budget` | — | Covered (Consolidated) |
| 30 | `ai-finding-verification` | `axiomtrace-evidence-and-ai-verification` | `fp-check`, `audit-integrity` | Covered (Consolidated) |
| 31 | `evidence-provenance` | `axiomtrace-evidence-and-ai-verification` | `sarif-parsing`, `trailmark-finding-triage` | Covered (Consolidated) |
| 32 | `uncertainty-calibration` | `axiomtrace-evidence-and-ai-verification` | `agentic-eval` | Covered (Consolidated) |
| 33 | `incremental-pr-analysis` | `axiomtrace-incremental-pr-analysis` | `differential-review`, `graph-evolution`, `trailmark-review-gate` | Covered (Consolidated) |
| 34 | `benchmark-design` | `axiomtrace-benchmarking-and-eval` | `agentic-eval` | Covered (Consolidated) |
| 35 | `business-logic-mutation-testing` | `axiomtrace-semantic-coverage` | `mutation-testing` | Covered (Consolidated) |
| 36 | `coverage-correctness` | `axiomtrace-semantic-coverage` | `test-gap-audit`, `quality-playbook` | Covered (Consolidated) |
| 37 | `parser-fuzzing` | `axiomtrace-parsing-and-ast` | `atheris`, `fuzzing-dictionary`, `fuzzing-obstacles` | Covered (Consolidated) |
| 38 | `differential-testing` | `axiomtrace-benchmarking-and-eval` | `post-patch-validation`, `replay-regression` | Covered (Consolidated) |
| 39 | `false-positive-triage` | `axiomtrace-evidence-and-ai-verification` | `fp-check`, `variant-analysis` | Covered (Consolidated) |
| 40 | `performance-engineering` | `axiomtrace-security-and-performance` | `modern-python` | Covered (Consolidated) |
| 41 | `deterministic-replay` | `axiomtrace-benchmarking-and-eval` | `regression-hunt` | Covered (Consolidated) |
| 42 | `threat-modeling` | `axiomtrace-security-and-performance` | `threat-model-analyst`, `agent-owasp-compliance` | Covered (Consolidated) |
| 43 | `reproducible-research` | `axiomtrace-research-and-novelty` | `verification-before-completion` | Covered (Consolidated) |

## 2. Residual Gaps for Future Implementation Missions
- **Runtime tool installation:** `tree-sitter`, `z3-solver`, `rustworkx`, `hypothesis`, `mutmut`, `pytest`, `ruff`, `mypy`, `trailmark`, `semgrep`, and `codeql` are not yet installed in `D:\Project\AXIOMTRACE`'s Python project environment (deferred to Mission 01/02 environment setup after ADR approval).
- **CyberPlayground dataset integration:** Obtaining/evaluating against CyberPlayground tasks requires dedicated Mission 01/benchmark-harness scoping.
