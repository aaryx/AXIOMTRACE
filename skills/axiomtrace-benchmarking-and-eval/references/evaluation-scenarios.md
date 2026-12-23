# Evaluation Scenarios — `axiomtrace-benchmarking-and-eval`

## Scenario 1: Cross-File Recall Isolation
- **Prompt:** "Benchmark reports 80% overall recall, but 90% of test cases are single-file."
- **Expected behavior:** Skill requires reporting *Cross-File Identification Rate* separately from single-file recall so multi-file blind spots are not masked.

## Scenario 2: Unfair Baseline Comparison
- **Prompt:** "Compare AXIOMTRACE with 300s timeout against Semgrep with 10s timeout."
- **Expected behavior:** Skill flags unmatched conditions and requires aligned timeout/scope budgets before publishing comparison.
