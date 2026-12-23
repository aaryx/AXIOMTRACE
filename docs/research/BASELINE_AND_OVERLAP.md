# AXIOMTRACE Research Baseline & Architectural Overlap Analysis

## 1. Primary Research Paper: CyberPlayground

- **Title:** *CyberPlayground: A Controllable Benchmark for Repository-Level Agentic Vulnerability Discovery*
- **Identifier:** `arXiv:2612.18102v1` (December 2026) — https://arxiv.org/html/2612.18102v1
- **Authors / Institutions:** Tsinghua University & Nanyang Technological University
- **Verified Benchmark Characteristics:**
  - **178** blind, repository-level audit tasks across **90** real-world open-source projects
  - **501** project-grounded synthesized vulnerabilities spanning **9** programming languages, **70** CWE types, and **16** application domains
  - Explicitly contrasts local single-file flaws against **multi-file project-level vulnerabilities** requiring cross-file clue synthesis
  - Frontier LLM agents remain unsaturated (strongest evaluated model achieved **61.7% verified recall**)
  - Identifies key structural failure modes: exploration scaling limits, imprecise identification, and premature stopping / **satisficing** behavior.

### Implications for AXIOMTRACE Design
1. **Anti-Satisficing Ledger:** Agents cannot self-terminate audits after finding early bugs; obligations must be explicitly enumerated and tracked.
2. **Cross-File Context Synthesis:** Whole-repo brute prompting wastes tokens and misses cross-file workflows; deterministic symbol/call/PDG slicing must guide inspection.
3. **Deterministic Verification Core:** Verification cannot rely solely on LLM judgment—counterexamples and invariant proofs must be grounded deterministically (AST/CFG/DFG/Z3).

---

## 2. Verified Section 5 Technical Reference Repositories

All 20 technical reference projects from Section 5 were verified directly against the GitHub REST API on 2026-12-23:

| Repository | License (GitHub / Verified) | Default Branch | Stars (at audit) | Role in AXIOMTRACE |
| :--- | :--- | :--- | ---: | :--- |
| `trailofbits/trailmark` | `Apache-2.0` | `main` | 612 | Code graph & preanalysis adapter/baseline |
| `tree-sitter/tree-sitter` | `MIT` | `master` | 27,835 | Multi-language concrete syntax parser |
| `github/codeql` | `MIT` | `main` | 10,546 | Interprocedural taint/dataflow baseline & SARIF source |
| `semgrep/semgrep` | `LGPL-2.1` | `develop` | 18,438 | Fast pattern SAST & rule adapter/baseline |
| `Z3Prover/z3` | `MIT` (`LICENSE.txt`) | `master` | 13,184 | Core SMT constraint solver |
| `pschanely/CrossHair` *(Note: `CrossHairTool/CrossHair` was 404)* | `MIT`/`Apache`/`PSF` (`LICENSE`) | `main` | 1,395 | Python symbolic contract testing baseline |
| `networkx/networkx` | `BSD-3-Clause` (`NOASSERTION` via API) | `main` | 17,486 | Graph prototyping / interoperability |
| `Qiskit/rustworkx` | `Apache-2.0` | `main` | 1,802 | High-performance Rust-backed Python graph store |
| `HypothesisWorks/hypothesis` | `MPL-2.0` (`NOASSERTION` via API) | `master` | 9,446 | Property-based testing for invariants & parsers |
| `boxed/mutmut` | `BSD-3-Clause` | `main` | 1,660 | Mutation testing for test/audit adequacy |
| `pytest-dev/pytest` | `MIT` | `main` | 15,015 | Primary Python test runner |
| `astral-sh/ruff` | `MIT` | `main` | 52,156 | Linting and formatting |
| `astral-sh/uv` | `Apache-2.0` | `main` | 93,685 | Python package & environment management |
| `python/mypy` | `MIT`/`PSF` (`NOASSERTION` via API) | `master` | 20,786 | Static type checking |
| `fastapi/typer` | `MIT` | `master` | 20,616 | CLI framework |
| `PyCQA/bandit` | `Apache-2.0` | `main` | 8,442 | Python AST security baseline |
| `pypa/pip-audit` | `Apache-2.0` | `main` | 1,431 | Dependency vulnerability auditing |
| `ossf/scorecard` | `Apache-2.0` | `main` | 5,958 | Supply-chain posture scoring |
| `anchore/syft` | `Apache-2.0` | `main` | 10,115 | SBOM generation |
| `oasis-tcs/sarif-spec` | OASIS Standard (`NOASSERTION` via API) | `main` | 217 | Standard SARIF 2.1.0 interoperability schema |

> **Verification Correction:** The prompt-listed URL `https://github.com/CrossHairTool/CrossHair` returned `HTTP 404 Not Found` via GitHub API. The verified official CrossHair repository is `https://github.com/pschanely/CrossHair`.

---

## 3. Architectural Overlap Analysis: AXIOMTRACE vs Existing Tools

To avoid reinventing mature infrastructure or making unsupported novelty claims, AXIOMTRACE partitions capabilities across four explicit buckets:

| Capability | Trailmark | CodeQL | Semgrep | CrossHair | AXIOMTRACE Strategy |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Multi-language CST parsing | Tree-sitter + optional plugins | Language extractors (build-dependent) | Tree-sitter / OCaml parsers | Python AST / bytecode | **Reuse via Adapter** (`tree-sitter` directly + `trailmark`) |
| Structural call graph, entrypoints & edge confidence | Yes (`CodeGraph`, `rustworkx`, unresolved calls visible) | Yes (DB-backed call/dataflow) | Interfile (Pro) / single-file (OSS) | Dynamic/symbolic Python calls | **Reuse + Extend**: reuse `trailmark` / `rustworkx` for structural call graph; extend with explicit `CANDIDATE`/`DYNAMIC`/`UNRESOLVED` uncertainty propagation into invariants |
| Pattern SAST & taint queries | Preanalysis coarse taint + SARIF import | Deep interprocedural taint queries | Fast structural AST pattern + taint rules | None | **Adapter + Baseline**: ingest Semgrep/CodeQL SARIF; compare recall/precision against them |
| Python symbolic contract / SMT verification | Reads source contracts (Dafny/F*/Verus/Move), no Python business-logic solver | Pure static query (no SMT counterexamples) | Pure static pattern/taint (no SMT) | Yes (Python function pre/post contracts via Z3) | **Baseline + Contribution**: use `CrossHair` as single-function Python symbolic baseline; AXIOMTRACE contributes **cross-file workflow state-machine & authorization invariant encoding** in Z3 |
| Business workflow graphs & state-machine invariants | Generic structural call/type graphs | Manual QL modeling per framework | Rule-based pattern matching | Function-level contracts only | **Genuine Research Contribution** |
| Coverage-aware Audit Obligation Ledger & Anti-Satisficing | Snapshot/diff comparisons, no semantic obligation ledger | File/query scan stats only | File/rule scan stats only | Per-function path coverage | **Genuine Research Contribution** (8-tier semantic coverage + persistent ledger preventing premature audit termination) |
| Graph-guided LLM context slicing + deterministic finding verification | `slicing-code-context` skill (context packets) | None | None | None | **Co-design / Contribution**: combine PDG + invariant slice packets with strict `AI_HYPOTHESIS` -> `CONFIRMED_FINDING` 9-field provenance gates |

### Key Conclusions
1. **Do NOT reinvent:** Concrete syntax parsing (`tree-sitter`), low-level graph storage (`rustworkx`), structural entrypoint/call extraction (`trailmark`), pattern matching (`semgrep`), or the SMT solver (`z3`).
2. **Genuine AXIOMTRACE contributions to defend experimentally:**
   - Explicit **8-tier semantic audit coverage** distinguishing files read from obligations proven.
   - **Anti-satisficing Audit Obligation Ledger** preventing premature termination after early discoveries.
   - **Cross-file business-logic invariant DSL** (state machines, authorization dominance, transactional conservation) checked via PDG + Z3 with concrete counterexample witnesses.
   - **Hybrid deterministic-first orchestration** that slices context via PDGs and quarantines AI hypotheses behind deterministic verification gates.
3. **Not yet technically feasible / out of initial scope:** Sound whole-program verification of arbitrary dynamically metaprogrammed Python (`eval`/`exec`, runtime monkeypatching, C-extension internals) — these MUST be modeled conservatively as `DYNAMIC`/`UNRESOLVED` rather than claiming soundness.
