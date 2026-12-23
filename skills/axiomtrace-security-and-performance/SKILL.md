---
name: axiomtrace-security-and-performance
description: >-
  Guides threat modeling of AXIOMTRACE itself (untrusted repos, parser DoS,
  prompt injection, solver bounds) and performance engineering across large
  repositories. Use when hardening engine internals or profiling scalability.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "threat-modeling, performance-engineering"
---

# AXIOMTRACE Self-Security & Performance Engineering

Harden AXIOMTRACE against hostile target repositories while scaling graph construction and verification across large codebases.

## Scope and Prerequisites

- **Use when:** Reviewing AXIOMTRACE threat surfaces (parsers, path handling, subprocesses, solver limits, LLM prompts) or optimizing graph/memory/CPU performance.
- **Prerequisites:** Pair with `threat-model-analyst` (STRIDE-A), `sharp-edges`, and `modern-python`.
- **Reference:** See [references/threat-surface.md](references/threat-surface.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Model hostile-repository threat boundaries:** Treat every analyzed repo's filenames, symlinks, encodings, AST depth, Semgrep/git outputs, and comments as untrusted attacker-controlled input.
2. **Enforce strict filesystem & subprocess safety:** Reject symlink traversal escaping target root, reject `shell=True` subprocesses, validate CLI arguments against flag injection (`--`), and disable network access in offline stages.
3. **Bound CPU, memory, and solver resources:** Cap per-file bytes, Tree-sitter nesting depth, graph traversal depth, fixpoint iterations, and Z3 `timeout` / `memory` limits.
4. **Profile before optimizing:** Measure parse time, graph build (`rustworkx` vs `networkx`), slice latency, and Z3 solve time on realistic multi-thousand-LOC repos.
5. **Optimize hot paths safely:** Use `rustworkx` indexed graphs, incremental hashing, and deterministic worker pools without sacrificing soundness or determinism.

## Expected Inputs and Outputs

- **Inputs:** Subsystem design/code, large-repo profile traces, threat-model scope.
- **Outputs:** Threat-model controls checklist, resource-limit config, benchmarked latency/RSS optimization diff.

## Acceptance Criteria

- Zero path-traversal or symlink-escape vulnerabilities when auditing crafted repos.
- Every subprocess invocation uses argument arrays (`shell=False`) and explicit timeouts.
- Performance optimizations include before/after benchmark numbers on identical inputs and preserve exact semantic outputs.

## Failure-Handling Procedure

- **Pathological input triggers resource cap:** Quarantine offending file/obligation with `UNSUPPORTED_RESOURCE_LIMIT`, keep engine alive, and record gap in coverage ledger.

## Security Constraints

- Never execute setup scripts, git hooks, `Makefile` targets, or Python imports from an untrusted repository under audit.

## Verification Procedure

1. Run adversarial fixture tests (symlink outside root, zip-bomb/huge file, deep nesting, `--option` filenames, prompt-injection comments).
2. Run profiling benchmark before and after performance changes to confirm speedup without output drift.
