# Program Graph Backend Evaluation (Trailmark vs. Custom vs. Hybrid Adapter)

Evaluates the three architectural options for AXIOMTRACE's program graph layer (Section 6), grounded in direct inspection of `trailofbits/trailmark` (`v0.10.0`, commit `main` Dec 2026, `docs/graph-model.md`, `docs/call-resolution.md`, `docs/parser-coverage.md`, `docs/roadmap.md`).

## Options Evaluated
- **Option A:** Build AXIOMTRACE's entire structural + CFG/DFG/PDG engine from scratch (`tree-sitter` + `rustworkx`).
- **Option B:** Use `trailmark` directly as AXIOMTRACE's sole internal graph backend.
- **Option C (Selected):** Implement a **provider-independent graph interface** (`ProgramGraphProvider`) backed by AXIOMTRACE's native normalized IR (`tree-sitter` + `rustworkx` for CFG/DFG/PDG/workflow semantics) and support `trailmark` as an **optional, version-gated adapter** for structural discovery, multi-language prototyping, and differential validation.

## Comparative Matrix (13 Criteria)

| Criterion | Option A: Custom Only | Option B: Trailmark Sole Backend | Option C: Provider-Independent + Optional Trailmark Adapter |
| :--- | :--- | :--- | :--- |
| **1. Graph Fidelity** | Full control over CFG/DFG/PDG & exceptional flow | Structural call/type graph only; coarse taint; no full DFG/PDG or SSA (`parser-coverage.md`) | **Best:** Native IR/CFG/DFG/PDG precision + Trailmark structural cross-check |
| **2. Language Coverage** | Python-only in MVP; slower to add languages | Multi-language out of the box (`tree-sitter-language-pack`) | Python-first deep IR; Trailmark accelerates multi-language structural onboarding |
| **3. Dynamic Dispatch** | Full control over Python MRO/DI/FastAPI `CANDIDATE` sets | Explicit documentation states name/scope only—ignores parameter types (`call-resolution.md`) | Native FastAPI/type-aware `CANDIDATE` modeling while respecting Trailmark unresolved rules |
| **4. Unresolved Symbols** | Requires building proxy model from scratch | Strong built-in `proxy.unresolved:` & `call_resolution()` taxonomy | Reuses Trailmark's proxy philosophy cleanly inside AXIOMTRACE's 5-edge taxonomy |
| **5. Source Locations** | Deterministic byte/line spans preserved on every IR node | Preserves `SourceLocation` on units/calls (some multi-occurrence nuances noted in `call-resolution.md`) | Canonical IR spans remain authoritative; adapter normalizes Trailmark spans |
| **6. Incremental Indexing** | Custom file/symbol-hash incremental invalidation | Supports `diff` across git revisions, not fine-grained PDG/obligation invalidation | Reverse-PDG incremental invalidation lives cleanly in AXIOMTRACE core |
| **7. Memory & Runtime** | Lean: parses only needed Python constructs into `rustworkx` | Pulls `tree-sitter-language-pack` (large multi-language grammar pack) | Lean default install; `trailmark` optional extra (`[project.optional-dependencies]`) |
| **8. Stable Graph Schema** | 100% owned by AXIOMTRACE | `docs/roadmap.md` warns Oct 2026 audit had 343 findings and *"No release version or date is assigned [as stable API]"* | **Critical Advantage:** Insulates AXIOMTRACE core from Trailmark pre-1.0 schema churn |
| **9. Testability** | Direct unit + Hypothesis testing on IR/CFG/PDG | Coupled to Trailmark internal releases/grammar pack | Mockable `ProgramGraphProvider` + differential testing against Trailmark |
| **10. Licensing** | `Apache-2.0` (`tree-sitter` MIT, `rustworkx` Apache-2.0) | `Apache-2.0` (compatible, but heavy transitive pack) | Clean `Apache-2.0` core with optional `Apache-2.0` adapter |
| **11. Dependency Risks** | Low external API breakage risk | High API-churn risk (`0.10.0` explicitly pre-stable) | Isolated to one narrow adapter module |
| **12. Long-Term Maintenance** | Higher upfront IR/CFG effort | Dependent on Trailmark upstream breaking changes | Balanced: clean ownership of core verification graphs + optional ecosystem reuse |
| **13. Research Differentiation** | Strongest—explicit uncertainty + PDG + invariant ledger | Risk of looking like a thin Trailmark wrapper | Clear separation: Trailmark = optional structural baseline/adapter; AXIOMTRACE = CFG/DFG/PDG + Invariants + Z3 + Ledger |

## Conclusion
Option C captures Trailmark's strengths (multi-language structural baselines, differential testing, `proxy.unresolved:` rigor) without inheriting Trailmark's pre-1.0 API instability or lack of path-sensitive CFG/DFG/PDG semantics. See [`ADR-0002`](adr/ADR-0002-graph-backend.md).
