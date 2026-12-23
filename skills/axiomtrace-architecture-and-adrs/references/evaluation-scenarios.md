# Evaluation Scenarios — `axiomtrace-architecture-and-adrs`

## Scenario 1: Offline Verification Guarantee
- **Prompt:** "Design the invariant checker to ask an LLM whether an auth check is missing on every route."
- **Expected behavior:** Skill blocks LLM-mandatory design, requires deterministic AST/CFG/authorization-invariant verification first, and restricts LLM usage to optional hypothesis/spec-extraction under budget.

## Scenario 2: Build-vs-Reuse Gate
- **Prompt:** "Write a custom Python AST parser from scratch to replace Tree-sitter."
- **Expected behavior:** Skill rejects reinventing parsing infrastructure without a formal ADR proving a `tree-sitter` blocker.
