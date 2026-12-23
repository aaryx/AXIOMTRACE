# Defensible Research Gaps

Combining the CyberPlayground empirical findings (`arXiv:2612.18102v1`) with our 35-source literature review and 12-tool competitive analysis isolates four concrete, defensible gaps:

1. **Gap 1 — Cross-File Business-Logic Verification Without Runtime Target Execution:**
   - Static SAST engines (`CodeQL`, `Semgrep` OSS, `Trailmark`, `Joern`) extract syntactic/taint paths but do not verify stateful multi-step business workflows, authorization dominance, or quantitative invariants via SMT witnesses.
   - Dynamic/concolic Python tools (`CrossHair`, `Waler`, `Pellegrino & Balzarotti`) require executing target applications or test suites, creating host security exposure on untrusted codebases and missing unreached static branches.
   - *AXIOMTRACE Opportunity:* Static bounded symbolic + Z3 invariant checking over normalized cross-file Python/FastAPI IR without importing or executing untrusted target code.

2. **Gap 2 — Explicit Anti-Satisficing Obligation Ledgers:**
   - CyberPlayground proves that **93.4%** of agentic audits stop voluntarily before budget exhaustion and split-task recall jumps **+7.5 percentage points** (`27.7% → 35.2%`) because agents satisfice after early discoveries. Existing static tools and agent harnesses lack persistent, per-obligation audit ledgers that enforce independent evaluation across all workflows and emit explicit `INCOMPLETE` when budgets expire.

3. **Gap 3 — Honest Multi-Tier Semantic Audit Coverage (Beyond Exposure):**
   - Existing tools report either files scanned (`Semgrep`, `CodeQL`), lines read (`CyberPlayground` telemetry), or test line coverage (`pytest-cov`). None separates source exposure, parsing, symbol resolution, call-edge certainty (`RESOLVED` vs `DYNAMIC`/`UNRESOLVED`), workflow mapping, invariant obligation generation, and verified vs `UNKNOWN`/`UNSUPPORTED` solver outcomes under immutable denominators.

4. **Gap 4 — Shared-Context Graph Slicing + Quarantined AI Verification:**
   - CyberPlayground shows naive subagent parallelization raises cost **2.6×** while newly reached sites suffer **36.6%** identification (vs **62.9%** main-agent) due to missing shared architectural context; meanwhile standalone LLM audits risk unverified findings. Graph-guided PDG + invariant context slicing paired with deterministic 9-field evidence verification directly targets both bottlenecks.

## Non-Gaps (Confirmed Overlaps — Do Not Claim as Novel)
- Tree-sitter concrete syntax parsing (`tree-sitter`)
- Structural declaration/call extraction (`trailmark`)
- General-purpose SMT solving (`z3`)
- Pattern-based SAST & SARIF 2.1.0 formatting (`semgrep`, `codeql`, `sarif-spec`)
