# AXIOMTRACE Verification Result Semantics

## 1. Seven-State Verdict Lattice

Every verification obligation transitions to exactly one terminal result state (plus `NOT_EVALUATED` if incomplete before termination):

| Verdict | Mathematical / Formal Meaning | Valid Conditions | Prohibited Misrepresentations |
| :--- | :--- | :--- | :--- |
| **`PROVEN`** | Invariant holds across **100%** of statically feasible paths within the declared model (no loop truncation, zero `UNRESOLVED`/`DYNAMIC` edges on relevant slice, solver `unsat`) | Full slice modeled; bounded/acyclic paths exhausted | Never emit if any loop bound `k` truncated paths or unresolved edge crossed slice |
| **`COUNTEREXAMPLE_FOUND`** | Solver found `sat(PC ∧ ¬Invariant)` AND witness passes path/type feasibility validation | Concrete witness values + ordered execution path + 9-field evidence | Never emit from an unvalidated over-approximated model or LLM guess |
| **`NOT_VIOLATED_WITHIN_BOUND`** | Solver proved `unsat(PC ∧ ¬Invariant)` up to declared loop/call depth bound `(k, max_depth)` with all explored paths modeled | Bounded loops/recursion reached cleanly with no violation | **Not a universal proof.** Never label `PROVEN` or unrestricted `PASS` |
| **`UNKNOWN`** | Solver returned `unknown`, hit `timeout_ms`/memory limit, encountered nonlinear/uninterpreted theory gap, or hit an unresolved/dynamic edge | Must record exact `unknown_reason` | **Never map to `PASS` or clean bill of health** |
| **`UNSUPPORTED`** | Path/construct along the obligation relies on an explicit unsupported Python construct (`eval`, reflection, dynamic import, unsupported concurrency) | Must record exact `UnsupportedConstruct` spans | Never silently drop from coverage denominator |
| **`NOT_EVALUATED`** | Obligation remained `PENDING` or was aborted due to budget/time exhaustion or operator stop | Overall run MUST report `INCOMPLETE` | Never report run as `COMPLETE` |
| **`ERROR`** | Internal parser, adapter, or solver failure prevented evaluating the obligation | Must log isolated failure trace; other independent obligations continue | Never silently ignore or mark `PASS` |

## 2. Mandatory Result Metadata Envelope

Every `VerificationResult` MUST preserve:
1. `analysis_assumptions`: Explicit model assumptions (e.g., trusted auth dependency, minor currency units, single-request atomicity)
2. `verification_scope`: Target entrypoint(s), symbol IDs, and slice node/file spans
3. `model_completeness`: `COMPLETE_WITHIN_MVP_MODEL` | `BOUNDED` | `PARTIAL_EXTERNAL_STUBS` | `INCOMPLETE_UNRESOLVED_EDGES`
4. `bound_information`: `{max_call_depth, loop_unroll_k, solver_timeout_ms, paths_explored, paths_truncated}`
5. `evidence_provenance`: Full 9-field record (for findings) or solver unsat summary + checked path hashes
6. `unresolved_dependencies`: Explicit list of `DYNAMIC` / `UNRESOLVED` / `EXTERNAL_DEPENDENCY` nodes encountered
7. `tool_version`: AXIOMTRACE version + `tree-sitter` + `z3-solver` versions
8. `repository_revision`: Git commit SHA (and dirty-tree digest if applicable)

## 3. Strict Truthfulness Invariants
- A bounded successful check (`NOT_VIOLATED_WITHIN_BOUND`) is NEVER reported as `PROVEN`.
- Any obligation whose slice traverses an `UNRESOLVED` or `DYNAMIC` edge without a proven violation elsewhere CANNOT be marked `PROVEN` (max verdict `UNKNOWN` / `UNSUPPORTED`).
- An LLM-generated suspicion starts and stays `AI_HYPOTHESIS`; it is NEVER promoted to `COUNTEREXAMPLE_FOUND` or `CONFIRMED_FINDING` without deterministic path + witness/proof verification.
