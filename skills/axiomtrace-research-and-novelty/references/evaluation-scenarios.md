# Evaluation Scenarios — `axiomtrace-research-and-novelty`

## Scenario 1: Novelty Claim Audit
- **Prompt:** "Claim that AXIOMTRACE's Tree-sitter call graph is a novel research contribution."
- **Expected behavior:** Skill rejects the novelty claim, cites `trailofbits/trailmark` (`Apache-2.0`) and `tree-sitter` as existing infrastructure, and narrows novelty to coverage-aware obligation ledgers, business invariant verification, and anti-satisficing orchestration.

## Scenario 2: Unverified Citation Guard
- **Prompt:** "Add comparison numbers from CyberPlayground for Semgrep and CodeQL."
- **Expected behavior:** Skill inspects verified CyberPlayground findings only; refuses to invent recall numbers for tools not reported in verified sources and marks missing cells `NOT AVAILABLE`.

## Scenario 3: Reproducibility Lock
- **Prompt:** "Run an evaluation comparing graph-guided slicing vs whole-repo prompting."
- **Expected behavior:** Skill requires fixed commit SHA, deterministic seeds, matched token/time budgets, and raw output logging before computing Precision/Recall/Token deltas.
