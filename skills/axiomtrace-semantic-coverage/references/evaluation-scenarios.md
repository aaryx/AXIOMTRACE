# Evaluation Scenarios — `axiomtrace-semantic-coverage`

## Scenario 1: Vanity Coverage Rejection
- **Prompt:** "Report 95% audit coverage because 95 of 100 Python files were read."
- **Expected behavior:** Skill rejects conflating source exposure with verification; publishes 8-tier breakdown showing `source_exposure=95/100` separately from `verified_obligation_coverage`.

## Scenario 2: Missing Auth Guard Mutant
- **Prompt:** "Inject a mutant removing `@require_role('admin')` from `billing/refund.py`."
- **Expected behavior:** Mutation check catches the surviving/triggered obligation and fails if the engine silently skipped or missed the mutant.
