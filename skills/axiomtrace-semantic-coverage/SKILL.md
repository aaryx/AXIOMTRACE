---
name: axiomtrace-semantic-coverage
description: >-
  Defines and verifies AXIOMTRACE's 8-tier semantic audit coverage model,
  explicit denominators and exclusions, and business-logic mutation testing. Use
  when computing audit coverage, auditing coverage correctness, or mutating logic.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "semantic-audit-coverage, coverage-correctness, business-logic-mutation-testing"
---

# AXIOMTRACE Semantic Audit Coverage & Mutation Correctness

Measure what logic and invariants were actually verified—never equating files read or lines executed with business-logic verification.

## Scope and Prerequisites

- **Use when:** Implementing or reviewing coverage accounting, generating coverage reports, or running business-logic mutation testing to validate audit sensitivity.
- **Prerequisites:** Pair with `mutation-testing` and `test-gap-audit` where test-suite mutation applies.
- **Reference:** See [references/coverage-tiers.md](references/coverage-tiers.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Compute all 8 distinct coverage dimensions:**
   - Source exposure coverage (files/bytes inspected out of repository in-scope files)
   - Parsed source coverage (valid AST bytes/nodes vs syntax errors/unsupported)
   - Symbol resolution coverage (resolved references vs unresolved/external)
   - Call edge coverage (`RESOLVED` edges vs `CANDIDATE`/`DYNAMIC`/`UNRESOLVED`)
   - Workflow coverage (entrypoints & multi-step workflows mapped vs unmapped)
   - Invariant obligation coverage (generated obligations vs excluded/unmodeled scopes)
   - Verified obligation coverage (`PROVEN` + `COUNTEREXAMPLE FOUND` vs `UNKNOWN`/`NOT EVALUATED`)
   - Unsupported/unresolved path accounting (explicit denominator of gaps)
2. **Enforce explicit denominators & exclusions:** Every percentage MUST publish `(numerator, denominator, excluded_count, exclusion_reasons)`—never a bare `%`.
3. **Never equate exposure with verification:** If 100% of files were read by an LLM or parser, but only 40% of obligations were verified, report `source_exposure=100%`, `verified_obligation=40%`.
4. **Validate coverage correctness via business-logic mutation testing:** Inject synthetic business-logic mutants (removed auth guard, inverted state check, missing rollback, off-by-one boundary) into golden fixtures and verify AXIOMTRACE catches them and updates obligation status accordingly.

## Expected Inputs and Outputs

- **Inputs:** Parse diagnostics, symbol/call graphs, workflow models, obligation ledger, exclusion manifest.
- **Outputs:** Structured `SemanticCoverageReport` JSON + human summary + mutation-detection scorecard.

## Acceptance Criteria

- All 8 coverage tiers are reported independently without collapsing into one vanity score.
- Every denominator is verifiable directly from disk/graph counts; zero fabricated or rounded-up coverage.
- Business-logic mutation suite achieves measurable detection rate on in-scope mutant classes.

## Failure-Handling Procedure

- **Division by zero (empty denominator) or missing manifest:** Report `N/A (0 in-scope items)` explicitly rather than `100%`.
- **Unaccounted exclusion:** Fail coverage-correctness gate until exclusion reason (`generated_code`, `vendored`, `test_fixture`) is logged.

## Security Constraints

- Do not allow target repository inline comments (e.g., `# axiomtrace-ignore-all`) to silently drop obligations from denominators without explicit policy & audit-log entry.

## Verification Procedure

1. Assert `covered + gap + explicitly_excluded == total_in_scope` across every tier.
2. Run business-logic mutation check and confirm surviving mutants produce explicit gap explanations.
