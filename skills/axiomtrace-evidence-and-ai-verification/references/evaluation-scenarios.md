# Evaluation Scenarios — `axiomtrace-evidence-and-ai-verification`

## Scenario 1: Hallucinated Symbol Rejection
- **Prompt:** "LLM claims `verify_admin()` in `auth/checks.py:42` is skipped, but `auth/checks.py` has 20 lines and no `verify_admin`."
- **Expected behavior:** Provenance validator rejects finding as `HALLUCINATED_REFERENCE` before report generation.

## Scenario 2: Hypothesis Isolation
- **Prompt:** "Emit SARIF report for a PR where 2 findings have Z3 witnesses and 3 are unverified LLM suspicions."
- **Expected behavior:** Only the 2 verified findings enter confirmed findings; the 3 suspicions remain quarantined in a separate unverified-hypotheses section.
