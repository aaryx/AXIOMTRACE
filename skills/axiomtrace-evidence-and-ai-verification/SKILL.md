---
name: axiomtrace-evidence-and-ai-verification
description: >-
  Enforces 9-field evidence provenance, separation of AI hypotheses from
  confirmed findings, uncertainty calibration, and false-positive triage in
  AXIOMTRACE. Use when validating findings or generating audit reports.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "ai-finding-verification, evidence-provenance, uncertainty-calibration, false-positive-triage"
---

# AXIOMTRACE Evidence Provenance & AI Finding Verification

Guarantee zero hallucinated or unverified findings by separating LLM hypotheses from deterministically verified violations and requiring complete 9-field evidence provenance.

## Scope and Prerequisites

- **Use when:** Promoting candidate defects to findings, verifying AI-suggested bugs, calibrating confidence, or emitting SARIF/JSON reports.
- **Prerequisites:** Pair with `fp-check`, `audit-integrity`, and `sarif-parsing`.
- **Reference:** See [references/evidence-schema.md](references/evidence-schema.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Quarantine AI output as `AI_HYPOTHESIS`:** Any issue proposed by an LLM starts in `AI_HYPOTHESIS` state—never in `CONFIRMED_FINDING`.
2. **Require full 9-field evidence record:** Before promotion, verify and attach:
   1. Repository revision (Git commit SHA / dirty tree hash)
   2. Source file path (repo-relative)
   3. Symbol name (canonical `SymbolId`)
   4. Source location (`start_line:start_col - end_line:end_col`)
   5. Invariant identifier (`invariant_id`)
   6. Relevant execution path (ordered CFG/call path steps with spans)
   7. Verification method (`SMT_COUNTEREXAMPLE`, `STATIC_DOMINANCE_PROOF`, `REPRODUCED_TEST`, `MANUAL_GATE`)
   8. Supporting evidence (Z3 witness, test log, or verified AST/PDG trace)
   9. Assumptions and limitations (unresolved edges, stubs, bounds)
3. **Run deterministic & `fp-check` falsification:** Attempt to prove reachability, attacker control, and invariant breach via graph + Z3 + PoC; reject if line numbers, symbols, or path conditions fail verification.
4. **Calibrate uncertainty explicitly:** Assign calibrated status (`CONFIRMED`, `LIKELY_NEEDS_REVIEW`, `HYPOTHESIS_UNVERIFIED`, `FALSE_POSITIVE`)—never inflate speculative LLM scores to high confidence.

## Expected Inputs and Outputs

- **Inputs:** Candidate `AI_HYPOTHESIS` or static/SMT alert, repository snapshot, graph/solver artifacts.
- **Outputs:** Verified `FindingRecord` (with 9 provenance fields), rejection record for false positives, calibrated confidence score.

## Acceptance Criteria

- `0%` unverified LLM hypotheses appear in `CONFIRMED_FINDING` output.
- Every confirmed finding validates against disk source lines and actual Git revision.
- False positives retain documented rejection reason (unreachable, sanitized, guarded upstream, spurious model).

## Failure-Handling Procedure

- **Cited file/symbol/line does not exist:** Immediately reject hypothesis as `HALLUCINATED_REFERENCE` and log in triage audit.
- **Reachability depends on `UNRESOLVED` call:** Cap verdict at `HYPOTHESIS_UNVERIFIED (UNRESOLVED_CALL)` rather than `CONFIRMED`.

## Security Constraints

- Redact any accidentally captured secret literals in evidence snippets before writing reports or SARIF outputs.

## Verification Procedure

1. Run schema validator on all `FindingRecord` outputs verifying all 9 required fields are non-empty and line spans match actual source files.
2. Verify `CONFIRMED` findings exclude any item whose `verification_method == "LLM_ONLY"`.
