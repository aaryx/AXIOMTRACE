# Evaluation Scenarios — `axiomtrace-incremental-pr-analysis`

## Scenario 1: Indirect Auth Regression in Helper
- **Prompt:** "PR edits `services/authz.py:can_edit()` returning `True` on edge case; no route files were edited."
- **Expected behavior:** Reverse call/PDG blast radius invalidates all route obligations depending on `can_edit()` and catches broken authorization invariant.

## Scenario 2: Cache Key Invalidation
- **Prompt:** "Invariant spec changed while Python source stayed identical."
- **Expected behavior:** Cache key includes `invariant_spec_hash`, forcing re-verification cleanly.
