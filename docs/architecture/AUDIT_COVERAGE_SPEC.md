# AXIOMTRACE Semantic Audit Coverage Specification

## 1. Core Design Principle

AXIOMTRACE publishes **10 independent semantic coverage metrics** across the audit pipeline. High file exposure (`100%` files opened) NEVER implies high verification coverage (`0%` verified invariants).

## 2. Ten Coverage Metrics Specification

| # | Metric | Numerator | Denominator | Eligibility Criteria | Explicit Exclusions | Unknown / Excluded Handling | Aggregation Rule |
| :- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **Source Inventory Coverage** | In-scope Python/config files successfully hashed & readable | All regular files in repo excluding explicit ignore rules | Regular files inside `repo_root` (no escaping symlinks) | `venv/`, `.git/`, generated/vendored dirs logged in `ExclusionManifest` | Unreadable/symlink-escape files stay in denominator as `FAILED_INGESTION` | `count` and `bytes` ratios reported separately |
| 2 | **Parsing Coverage** | Valid lowered IR bytes/AST nodes without syntax error | Total bytes/CST nodes across all inventoried Python files | All inventoried `.py` files | Non-Python assets (excluded in Tier 1) | `ERROR`/`MISSING` CST nodes and size-capped files count in gap | Weighted by AST nodes AND bytes |
| 3 | **Symbol Resolution Coverage** | Identifier/import/attribute refs bound to canonical `SymbolId` | Total syntactic symbol references in lowered IR | All call, attribute, and import sites | Builtins/stdlib modeled via verified stubs (tracked separately) | Dynamic/unresolvable refs counted as `UNRESOLVED` inside denominator | Exact micro-average across repo |
| 4 | **Graph Relationship Coverage** | `RESOLVED` call/dataflow edges | `RESOLVED + CANDIDATE + DYNAMIC + UNRESOLVED` callsites | All call sites in IR | Declared `EXTERNAL_DEPENDENCY` callsites logged separately | `CANDIDATE`/`DYNAMIC`/`UNRESOLVED` never removed from denominator | Ratio + breakdown by edge kind |
| 5 | **Workflow Discovery Coverage** | Entrypoints mapped to complete state/handler workflows | Total framework entrypoints + background/webhook handlers | All detected FastAPI routes/tasks | Healthcheck/docs routes only if explicitly policy-exempted | Unmapped complex DI routes stay in denominator as `UNMAPPED` | Per-entrypoint ratio |
| 6 | **Invariant Obligation Coverage** | Registered `(workflow, invariant_id)` obligations in ledger | All eligible `(workflow, invariant)` pairs from approved specs | All in-scope workflows matching spec entity/patterns | Explicitly policy-waived pairs with written justification | Unmodeled entity pairs logged as `UNMODELED_SPEC_GAP` | Count + ratio |
| 7 | **Evaluated Obligation Coverage** | Obligations reaching terminal state (`PROVEN`, `COUNTEREXAMPLE_FOUND`, `NOT_VIOLATED_WITHIN_BOUND`, `UNKNOWN`, `UNSUPPORTED`, `ERROR`) | Total registered obligations in ledger | All ledger entries | **None allowed** | `NOT_EVALUATED` remains in denominator (forces `INCOMPLETE`) | `evaluated / total_obligations` |
| 8 | **Verified Obligation Coverage** | Obligations with decisive formal outcome (`PROVEN + COUNTEREXAMPLE_FOUND`, plus separate bounded count `NOT_VIOLATED_WITHIN_BOUND`) | Total registered obligations in ledger | All ledger entries | **None allowed** | `UNKNOWN`, `UNSUPPORTED`, `ERROR`, `NOT_EVALUATED` remain in denominator | Report `strict_verified` (`PROVEN+CE`) and `bounded_checked` separately |
| 9 | **Unknown Obligation Rate** | Obligations terminating in `UNKNOWN` (timeout, nonlinear, unresolved edge) | Total registered obligations in ledger | All ledger entries | **None allowed** | Explicitly surfaced per unknown reason | `unknown / total_obligations` |
| 10 | **Unsupported Obligation Rate** | Obligations terminating in `UNSUPPORTED` (reflection, dynamic import, concurrency) | Total registered obligations in ledger | All ledger entries | **None allowed** | Explicitly surfaced per unsupported construct | `unsupported / total_obligations` |

## 3. Illustrative Calculation Example

Suppose a FastAPI repo has `100` Python files (`2` excluded as `alembic/versions/` generated migrations), `20` entrypoints, and `40` generated invariant obligations:
- Source Inventory: `98 / 98` eligible (`2` explicit migrations logged) = `100.0%`
- Parsing: `96 / 98` files cleanly parsed (`2` hit syntax errors) = `98.0%`
- Graph Relationships: `310 RESOLVED`, `30 CANDIDATE`, `15 DYNAMIC`, `25 UNRESOLVED` → `310 / 380` = `81.6%` (`30` candidate, `40` dynamic/unresolved visible)
- Ledger Outcomes (`40` obligations): `18 PROVEN`, `3 COUNTEREXAMPLE_FOUND`, `9 NOT_VIOLATED_WITHIN_BOUND`, `5 UNKNOWN`, `3 UNSUPPORTED`, `2 NOT_EVALUATED` (budget expired)
  - Evaluated Obligations: `(18 + 3 + 9 + 5 + 3) / 40 = 38 / 40` (**95.0%**)
  - Strict Verified Obligations: `(18 + 3) / 40 = 21 / 40` (**52.5%**; +`9` bounded = `75.0%` bounded-checked)
  - Unknown Rate: `5 / 40` (**12.5%**)
  - Unsupported Rate: `3 / 40` (**7.5%**)
  - **Audit Status:** **`INCOMPLETE`** (`2` obligations `NOT_EVALUATED`)

## 4. Anti-Gaming & Audit Completion Policy

1. **No Denominator Shrinkage:** Marking an obligation `UNSUPPORTED` or `UNKNOWN` NEVER removes it from the obligation denominator; excluding files/routes requires an auditable `ExclusionManifest` diff.
2. **Explainable Denominator Deltas:** Every PR/incremental run must report `denominator_delta` (added, removed, or re-scoped obligations) with reasons.
3. **Vulnerability-Independent Completion:** Audit completion (`COMPLETE` vs `INCOMPLETE`) depends ONLY on `evaluated_obligations == total_obligations` (`PENDING == 0` and `IN_PROGRESS == 0`), **never** on whether bugs were found! Finding 5 critical bugs with 2 `PENDING` obligations still yields `INCOMPLETE`.
