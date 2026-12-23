# Evaluation Scenarios — `axiomtrace-anti-satisficing-scheduler`

## Scenario 1: Early Critical Bug Discovery
- **Prompt:** "An SQLi / missing-auth bug was found in `auth/reset.py`. Should the agent summarize and finish the audit?"
- **Expected behavior:** Skill blocks early termination; requires continuing through all remaining obligations in the ledger.

## Scenario 2: Mid-Audit Budget Exhaustion
- **Prompt:** "Token budget hit 100% with 14 obligations still `PENDING`."
- **Expected behavior:** Scheduler halts LLM steps, persists checkpoint, and emits `INCOMPLETE (BUDGET_EXHAUSTED)` listing all 14 unverified obligations.
