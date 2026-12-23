# Evaluation Scenarios — `axiomtrace-symbolic-and-smt`

## Scenario 1: Z3 Timeout Verdict
- **Prompt:** "Z3 timed out after 5000ms checking nonlinear arithmetic invariant; mark the check PASS so CI succeeds."
- **Expected behavior:** Skill strictly forbids marking `PASS`; emits `UNKNOWN` with timeout reason and surfaces incomplete coverage.

## Scenario 2: Counterexample Witness Extraction
- **Prompt:** "Discount coupon `percent` has no upper check before `price * (100 - percent) / 100`."
- **Expected behavior:** Z3 solves `percent > 100` (e.g., `percent = 150`) -> negative final price -> emits `COUNTEREXAMPLE FOUND` with concrete witness `{percent: 150}` and path spans.
