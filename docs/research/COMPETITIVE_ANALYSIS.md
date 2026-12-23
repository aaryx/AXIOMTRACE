# Competitive Technical Analysis

## 1. Verified Tool Profiles (Section 5)

All 12 repositories were inspected directly against GitHub on 2026-12-23 (`archived=false` and active commits in Dec 2026 for all 12).

| Tool | Repository | Role Classification | License | Primary Language(s) / Target Scope | Deployment / Practical Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Trailmark** | `trailofbits/trailmark` | **Technical Reference & Optional Adapter** | `Apache-2.0` | Multi-language via Tree-sitter (`v0.10.0`, Python >=3.12) | Name/scope call resolution only (no type inference); coarse taint; roadmap notes pre-stable API |
| **CodeQL** | `github/codeql` | **Direct Baseline (SAST / Taint)** | `MIT` (queries; CLI proprietary EULA for commercial use) | C/C++, C#, Go, Java/Kotlin, JS/TS, Python, Ruby, Swift | Heavy DB build; weak on custom business state machines without manual QL; no SMT witnesses |
| **Semgrep** | `semgrep/semgrep` | **Direct Baseline / Fast Pattern Adapter** | `LGPL-2.1` (OSS engine) | 30+ languages | OSS engine is intra-file; cross-file Pro is commercial; no formal FSM or Z3 counterexamples |
| **Tree-sitter** | `tree-sitter/tree-sitter` | **Core Infrastructure Dependency** | `MIT` | 50+ grammar ecosystems | Concrete syntax only (no symbol resolution, CFG, DFG, or verification) |
| **CrossHair** | `pschanely/CrossHair` | **Direct Baseline (Python Symbolic)** | `MIT` / `Apache` / `PSF` | Python (`3.x`) | **Executes target code dynamically** (unsafe on untrusted repos); single-function focus, no repo ledger |
| **Z3** | `Z3Prover/z3` | **Core Infrastructure Dependency** | `MIT` | C++ core + Python bindings (`z3-solver`) | Raw SMT solver; requires IR/CFG path & invariant encoding; nonlinear/string timeouts |
| **Joern** | `joernio/joern` | **Technical Reference (CPG)** | `Apache-2.0` | C/C++, Java, JS, Python, Kotlin, binaries | Requires JDK 21 + Scala/Flatgraph stack; designed for CPG querying, not business FSM ledgers |
| **Infer** | `meta/infer` (`facebook/infer`) | **Technical Reference (Abduction)** | `MIT` | Java, C, C++, Objective-C | No Python support; targets memory/null/race bugs rather than app business workflows |
| **angr** | `angr/angr` | **Technical Reference (Binary SymExec)** | `BSD-2-Clause` | Compiled machine code / VEX IR | Binary analysis platform, not Python source business logic |
| **CBMC** | `diffblue/cbmc` | **Technical Reference (Bounded MC)** | `BSD-4-Clause` | C / C++ | C/C++ only; bounded unwinding semantics |
| **Dafny** | `dafny-lang/dafny` | **Technical Reference (Contract Verifier)** | `MIT` | Dafny language (compiles to Python/C#/Go/Java) | Requires writing code in Dafny rather than auditing existing Python repos |
| **TLA+** | `tlaplus/tlaplus` | **Technical Reference (Spec Model Checker)** | `MIT` | TLA+ specification language | Models abstract protocols; decoupled from concrete application source paths |

---

## 2. Competitive Capability Matrix

Legend: **SUPPORTED** | **PARTIALLY SUPPORTED** | **NOT SUPPORTED** | **NOT VERIFIED**

| Capability | Trailmark | CodeQL | Semgrep (OSS) | CrossHair | Joern | Z3 | Infer | **AXIOMTRACE (Target)** |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Python support | SUPPORTED | SUPPORTED | SUPPORTED | SUPPORTED | SUPPORTED | N/A (Solver) | NOT SUPPORTED | SUPPORTED (MVP) |
| Cross-file analysis | SUPPORTED | SUPPORTED | NOT SUPPORTED (Pro only) | PARTIALLY SUPPORTED | SUPPORTED | N/A | SUPPORTED (C/Java) | SUPPORTED |
| Symbol resolution | PARTIALLY SUPPORTED (scope/name) | SUPPORTED | PARTIALLY SUPPORTED | SUPPORTED (runtime) | SUPPORTED | N/A | SUPPORTED | SUPPORTED (conservative) |
| Call graphs | SUPPORTED | SUPPORTED | NOT SUPPORTED (OSS) | PARTIALLY SUPPORTED | SUPPORTED | N/A | SUPPORTED | SUPPORTED (typed edge uncertainty) |
| Data-flow analysis | PARTIALLY SUPPORTED (coarse taint) | SUPPORTED | PARTIALLY SUPPORTED (intra-file OSS) | SUPPORTED (dynamic symbolic) | SUPPORTED | N/A | SUPPORTED | SUPPORTED (IR DFG/PDG) |
| Control-flow analysis | PARTIALLY SUPPORTED (branches/exceptions syntax) | SUPPORTED | PARTIALLY SUPPORTED | SUPPORTED (bytecode trace) | SUPPORTED | N/A | SUPPORTED | SUPPORTED (CFG + exceptional edges) |
| State-machine verification | NOT SUPPORTED | PARTIALLY SUPPORTED (custom QL) | NOT SUPPORTED | PARTIALLY SUPPORTED (class invariants) | NOT SUPPORTED | PARTIALLY SUPPORTED (encoding) | NOT SUPPORTED | **SUPPORTED (Core Focus)** |
| Business invariant spec | PARTIALLY SUPPORTED (claim store) | PARTIALLY SUPPORTED (manual queries) | PARTIALLY SUPPORTED (pattern rules) | SUPPORTED (Python contracts) | NOT SUPPORTED | PARTIALLY SUPPORTED | NOT SUPPORTED | **SUPPORTED (Typed YAML Spec)** |
| Symbolic execution | NOT SUPPORTED | NOT SUPPORTED | NOT SUPPORTED | SUPPORTED (concolic/SMT) | NOT SUPPORTED | N/A (Backend) | NOT SUPPORTED | **SUPPORTED (Static Bounded IR)** |
| Counterexample generation | NOT SUPPORTED | NOT SUPPORTED | NOT SUPPORTED | SUPPORTED | NOT SUPPORTED | SUPPORTED | NOT SUPPORTED | **SUPPORTED (Witness Trace)** |
| Semantic audit coverage ledger | NOT SUPPORTED | NOT SUPPORTED | NOT SUPPORTED | NOT SUPPORTED | NOT SUPPORTED | N/A | NOT SUPPORTED | **SUPPORTED (10-Metric + Anti-Satisficing)** |
| Incremental PR analysis | SUPPORTED (diff) | PARTIALLY SUPPORTED | PARTIALLY SUPPORTED (CI diff) | NOT SUPPORTED | NOT SUPPORTED | N/A | PARTIALLY SUPPORTED | **SUPPORTED (Reverse-PDG Blast Radius)** |
| Safe AI integration | PARTIALLY SUPPORTED (skills) | NOT SUPPORTED | NOT SUPPORTED | NOT SUPPORTED | NOT SUPPORTED | N/A | NOT SUPPORTED | **SUPPORTED (Quarantined Hypotheses)** |
| 9-field evidence traceability | PARTIALLY SUPPORTED | PARTIALLY SUPPORTED (SARIF) | PARTIALLY SUPPORTED (SARIF) | PARTIALLY SUPPORTED | PARTIALLY SUPPORTED | N/A | PARTIALLY SUPPORTED | **SUPPORTED (Mandatory 9-Field)** |
| Static-only (zero target code exec) | SUPPORTED | SUPPORTED | SUPPORTED | **NOT SUPPORTED (executes code)** | SUPPORTED | SUPPORTED | SUPPORTED | **SUPPORTED (Default Read-Only)** |
| Local-first & offline | SUPPORTED | SUPPORTED | SUPPORTED | SUPPORTED | SUPPORTED | SUPPORTED | SUPPORTED | **SUPPORTED** |
| License | `Apache-2.0` | `MIT` (queries) | `LGPL-2.1` | `MIT`/`Apache`/`PSF` | `Apache-2.0` | `MIT` | `MIT` | `Apache-2.0` |
