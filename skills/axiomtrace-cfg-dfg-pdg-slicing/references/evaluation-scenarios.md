# Evaluation Scenarios — `axiomtrace-cfg-dfg-pdg-slicing`

## Scenario 1: Exceptional Transaction Rollback Path
- **Prompt:** "Build CFG for a checkout function with `try: debit() except: log(); raise`."
- **Expected behavior:** CFG includes the normal path AND the exceptional edge from `debit()` to `except` so downstream state-machine analysis checks whether state was mutated prior to exception.

## Scenario 2: Truncated Slice Honesty
- **Prompt:** "Slice stops at max depth 10 and finds no taint."
- **Expected behavior:** Skill marks the slice `TRUNCATED / UNKNOWN`, never `SAFE`.
