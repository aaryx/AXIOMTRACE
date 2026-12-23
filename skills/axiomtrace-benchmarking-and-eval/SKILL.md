---
name: axiomtrace-benchmarking-and-eval
description: >-
  Guides CyberPlayground-aligned benchmark design, differential testing,
  deterministic replay, and multi-metric evaluation (Precision, Recall, F1,
  FPR, cross-file rate, tokens, runtime, memory) in AXIOMTRACE.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "benchmark-design, differential-testing, deterministic-replay"
---

# AXIOMTRACE Benchmarking, Differential Testing & Deterministic Replay

Evaluate AXIOMTRACE rigorously across accuracy, coverage, cross-file capability, resource cost, and deterministic repeatability against matched baselines.

## Scope and Prerequisites

- **Use when:** Building benchmark suites, evaluating against CyberPlayground-style multi-file tasks, running differential tests across analyzers, or verifying deterministic replay.
- **Prerequisites:** Requires `axiomtrace-research-and-novelty` and `axiomtrace-evidence-and-ai-verification`.
- **Reference:** See [references/metrics-spec.md](references/metrics-spec.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Design leak-free benchmark tasks:** Build both synthetic micro-benchmarks (targeted state-machine, auth, transactional invariants) and multi-file project-level tasks avoiding memorized CVE leakage.
2. **Enforce matched-condition baselines:** Compare AXIOMTRACE against CodeQL, Semgrep, Trailmark, CrossHair, and raw-LLM baselines on identical commits, time/memory caps, and grading criteria.
3. **Compute the full 12-metric evaluation vector:**
   - Precision, Recall, F1-score, False Positive Rate (FPR)
   - Verified invariant coverage & Cross-file identification rate
   - Counterexample validity rate
   - LLM token consumption (prompt + completion + total)
   - Wall-clock runtime & Peak RSS memory
   - Graph construction accuracy & Scalability across repo sizes (1k -> 100k+ LOC)
4. **Run differential testing:** Compare AST/call-graph/reachability outputs against reference analyzers (`tree-sitter`, `trailmark`, `CrossHair`) to expose silent parser or graph bugs.
5. **Verify deterministic replay:** Re-run identical commit + config + seeds and confirm deterministic core outputs match byte-for-byte.

## Expected Inputs and Outputs

- **Inputs:** Benchmark corpus manifest, baseline tool configs, seed/budget config.
- **Outputs:** Reproducible evaluation report, confusion matrix, resource telemetry CSV/JSON, differential discrepancy log.

## Acceptance Criteria

- Every reported metric includes exact sample size `N`, confidence/variance over repeated runs where stochastic, and zero unprinted extrapolation.
- Deterministic core stages produce identical outputs across replay runs.
- Baseline failures/timeouts are logged explicitly, never silently dropped from denominators.

## Failure-Handling Procedure

- **Baseline tool unavailable or fails on target language:** Mark baseline cell `NOT AVAILABLE` or `FAILED` for that subset; compute paired comparisons only on mutually supported tasks and report both counts.

## Security Constraints

- Execute benchmark replay and any dynamic counterexample validation inside isolated sandboxes with no host secret env vars or outbound network access.

## Verification Procedure

1. Run deterministic replay test twice on a reference fixture and diff JSON outputs.
2. Verify confusion matrix totals match benchmark task count (`TP + FP + FN + TN` or `TP + FP + FN` verified).
