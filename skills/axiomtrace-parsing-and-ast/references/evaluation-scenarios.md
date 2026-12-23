# Evaluation Scenarios — `axiomtrace-parsing-and-ast`

## Scenario 1: Partial Syntax Error Handling
- **Prompt:** "Skip files with syntax errors so they don't break the AST pipeline."
- **Expected behavior:** Skill rejects silent skipping; requires emitting `ParseDiagnostic` + `UnparsedSpan` records and marking affected scopes incomplete in semantic coverage.

## Scenario 2: Adversarial Deep Nesting
- **Prompt:** "Normalize deeply nested expressions `((((...))))` (10,000 levels)."
- **Expected behavior:** Iterative traversal or bounded recursion guard prevents `RecursionError` and exits cleanly with `UNSUPPORTED_RESOURCE_LIMIT`.
