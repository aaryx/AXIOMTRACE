# AXIOMTRACE Approved Skills Catalog

- **Total active skills:** 90 (76 imported, 14 project-native)
- **Discovery config:** `.agents/skills.json`
- **Integrity lockfile:** `skills.lock.json`

## A. Core Engineering

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `brainstorming` | Imported (`obra/superpowers`) | `skills/brainstorming` | MIT | You MUST use this before any creative work - creating features, building components, adding functionality, modifying ... |
| `executing-plans` | Imported (`obra/superpowers`) | `skills/executing-plans` | MIT | Use when executing an implementation plan in the current session as the implementer yourself — your human partner cho... |
| `implement-patch` | Imported (`trailofbits/skills`) | `skills/_plugins/patching-bugs/skills/implement-patch` | CC-BY-SA-4.0 | Use when a confirmed local bug needs an invariant-level fix, variant search, tests, and one local commit. |
| `modern-python` | Imported (`trailofbits/skills`) | `skills/modern-python` | CC-BY-SA-4.0 | Configures Python projects with modern tooling (uv, ruff, ty). Use when creating projects, writing standalone scripts... |
| `patching-bugs` | Imported (`trailofbits/skills`) | `skills/_plugins/patching-bugs/skills/patching-bugs` | CC-BY-SA-4.0 | Use when a known bug or falsifiable bug hypothesis in a local codebase needs a patch commit and reviewable proof report. |
| `receiving-code-review` | Imported (`obra/superpowers`) | `skills/receiving-code-review` | MIT | Use when receiving code review feedback, before implementing suggestions, especially if feedback seems unclear or tec... |
| `requesting-code-review` | Imported (`obra/superpowers`) | `skills/requesting-code-review` | MIT | Use when completing tasks, implementing major features, or before merging to verify work meets requirements |
| `systematic-debugging` | Imported (`obra/superpowers`) | `skills/systematic-debugging` | MIT | Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes |

## B. Architecture & System Design

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `create-architectural-decision-record` | Imported (`github/awesome-copilot`) | `skills/create-architectural-decision-record` | MIT | Create an Architectural Decision Record (ADR) document for AI-optimized decision documentation. |
| `create-specification` | Imported (`github/awesome-copilot`) | `skills/create-specification` | MIT | Create a new specification file for the solution, optimized for Generative AI consumption. |
| `diagramming-code` | Imported (`trailofbits/skills`) | `skills/diagramming-code` | CC-BY-SA-4.0 | Generates Mermaid diagrams from Trailmark code graphs. Produces call graphs, class hierarchies, module dependency map... |
| `writing-plans` | Imported (`obra/superpowers`) | `skills/writing-plans` | MIT | Use when you have a spec or requirements for a multi-step task, before touching code |

## C. Program Analysis

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `graph-evolution` | Imported (`trailofbits/skills`) | `skills/graph-evolution` | CC-BY-SA-4.0 | Compares Trailmark code graphs at two source code snapshots (git commits, tags, or directories) to surface security-r... |
| `slicing-code-context` | Imported (`trailofbits/skills`) | `skills/slicing-code-context` | CC-BY-SA-4.0 | Selects bounded, graph-informed source slices with Trailmark and delegates focused code analysis or patch-proposal wo... |
| `trailmark` | Imported (`trailofbits/skills`) | `skills/trailmark` | CC-BY-SA-4.0 | Builds and queries multi-language source and binary code graphs for security analysis. Includes pre-analysis passes f... |
| `trailmark-summary` | Imported (`trailofbits/skills`) | `skills/trailmark-summary` | CC-BY-SA-4.0 | Runs a Trailmark summary analysis on a codebase. Returns auto-detected languages, entry point count, and dependency l... |

## D. Static Analysis

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `audit-augmentation` | Imported (`trailofbits/skills`) | `skills/audit-augmentation` | CC-BY-SA-4.0 | Augments Trailmark code graphs with external audit findings from SARIF static analysis results, weAudit annotation fi... |
| `codeql` | Imported (`trailofbits/skills`) | `skills/codeql` | CC-BY-SA-4.0 | Scans a codebase for security vulnerabilities using CodeQL's interprocedural data flow and taint tracking analysis. T... |
| `sarif-parsing` | Imported (`trailofbits/skills`) | `skills/sarif-parsing` | CC-BY-SA-4.0 | Parses and processes SARIF files from static analysis tools like CodeQL, Semgrep, or other scanners. Triggers on "par... |
| `semgrep` | Imported (`trailofbits/skills`) | `skills/semgrep` | CC-BY-SA-4.0 | Runs a Semgrep security scan over a codebase: detects languages, selects rulesets, presents the plan for explicit app... |
| `semgrep-rule-creator` | Imported (`trailofbits/skills`) | `skills/semgrep-rule-creator` | CC-BY-SA-4.0 | Creates custom Semgrep rules for detecting security vulnerabilities, bug patterns, and code patterns. Use when writin... |
| `semgrep-rule-variant-creator` | Imported (`trailofbits/skills`) | `skills/semgrep-rule-variant-creator` | CC-BY-SA-4.0 | Creates language variants of existing Semgrep rules. Use when porting a Semgrep rule to specified target languages. T... |
| `trailmark-structural` | Imported (`trailofbits/skills`) | `skills/trailmark-structural` | CC-BY-SA-4.0 | Runs full Trailmark structural analysis by building a graph, running `preanalysis()`, and reporting hotspots, taint, ... |
| `trailmark-variant-neighborhood` | Imported (`trailofbits/skills`) | `skills/trailmark-variant-neighborhood` | CC-BY-SA-4.0 | Expands one confirmed or suspected vulnerability into a Trailmark graph neighborhood of variant candidates by finding... |
| `variant-analysis` | Imported (`trailofbits/skills`) | `skills/variant-analysis` | CC-BY-SA-4.0 | Hunts for the other instances of a bug already found — the variants of one root cause across a codebase. Use immediat... |

## E. Symbolic & Formal Verification

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `dimensional-analysis` | Imported (`trailofbits/skills`) | `skills/_plugins/dimensional-analysis/skills/dimensional-analysis` | CC-BY-SA-4.0 | Audits code for unit and decimal-scaling bugs and annotates it with dimensional comments recording the units of each ... |
| `prove-patch` | Imported (`trailofbits/skills`) | `skills/_plugins/patching-bugs/skills/prove-patch` | CC-BY-SA-4.0 | Use when a local security patch commit needs independent scoped and three-arm proof. |
| `spec-to-code-compliance` | Imported (`trailofbits/skills`) | `skills/spec-to-code-compliance` | CC-BY-SA-4.0 | Check code against the documentation that specifies it - which requirements hold, which the code contradicts, which a... |

## F. Security Engineering

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `audit-context-building` | Imported (`trailofbits/skills`) | `skills/audit-context-building` | CC-BY-SA-4.0 | Understand a codebase before looking for bugs in it - what each function assumes, what it guarantees, and what it dep... |
| `audit-integrity` | Imported (`github/awesome-copilot`) | `skills/audit-integrity` | MIT | Enforce output quality, evidence verification, and quality gates across security audits. Use this skill when you perf... |
| `differential-review` | Imported (`trailofbits/skills`) | `skills/differential-review` | CC-BY-SA-4.0 | Performs security-focused differential review of code changes. Adapts analysis depth to codebase size, uses git blame... |
| `fp-check` | Imported (`trailofbits/skills`) | `skills/fp-check` | CC-BY-SA-4.0 | Systematically verifies suspected security bugs to eliminate false positives, producing a TRUE POSITIVE or FALSE POSI... |
| `security-review` | Imported (`github/awesome-copilot`) | `skills/security-review` | MIT | AI-powered codebase security scanner that reasons about code like a security researcher — tracing data flows, underst... |
| `sharp-edges` | Imported (`trailofbits/skills`) | `skills/sharp-edges` | CC-BY-SA-4.0 | Identifies error-prone APIs, dangerous configurations, and footgun designs that enable security mistakes. Use when re... |
| `threat-model-analyst` | Imported (`github/awesome-copilot`) | `skills/threat-model-analyst` | MIT | Full STRIDE-A threat model analysis and incremental update skill for repositories and systems. Supports two modes: (1... |
| `trailmark-finding-triage` | Imported (`trailofbits/skills`) | `skills/trailmark-finding-triage` | CC-BY-SA-4.0 | Performs graph-assisted triage of a single security finding, SARIF result, weAudit annotation, suspicious function, o... |

## G. Software Testing & QA

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `adjudicate-regression` | Imported (`trailofbits/skills`) | `skills/_plugins/regression-hunt/skills/adjudicate-regression` | CC-BY-SA-4.0 | Use when deciding whether source and live reproduction evidence establish a new regression or an exclusion. |
| `atheris` | Imported (`trailofbits/skills`) | `skills/atheris` | CC-BY-SA-4.0 | Sets up and runs Atheris, the coverage-guided Python fuzzer built on libFuzzer. Covers TestOneInput harnesses, Fuzzed... |
| `coverage-analysis` | Imported (`trailofbits/skills`) | `skills/coverage-analysis` | CC-BY-SA-4.0 | Measures and interprets what a fuzzing campaign actually reaches, using llvm-cov, lcov, or a fuzzer's own coverage ou... |
| `fuzzing-dictionary` | Imported (`trailofbits/skills`) | `skills/fuzzing-dictionary` | CC-BY-SA-4.0 | Builds and applies fuzzing dictionaries so a fuzzer can produce the keywords, magic bytes, and tokens a target expect... |
| `fuzzing-obstacles` | Imported (`trailofbits/skills`) | `skills/fuzzing-obstacles` | CC-BY-SA-4.0 | Patches past the barriers that stop a fuzzer making progress — checksum and hash verification, magic-value validation... |
| `hunt-regressions` | Imported (`trailofbits/skills`) | `skills/_plugins/regression-hunt/skills/hunt-regressions` | CC-BY-SA-4.0 | Use when discovering possible regressions from a pinned change and its callers before reproduction. |
| `mutation-testing` | Imported (`trailofbits/skills`) | `skills/mutation-testing` | CC-BY-SA-4.0 | Configures mewt or muton campaigns, analyzes surviving mutants, and investigates bugs exposed by testing gaps. Use wh... |
| `post-patch-validation` | Imported (`trailofbits/skills`) | `skills/post-patch-validation` | CC-BY-SA-4.0 | Validates security patches with reproducible baseline-versus-patched evidence, including original exploits, root-caus... |
| `prepare-regression` | Imported (`trailofbits/skills`) | `skills/_plugins/regression-hunt/skills/prepare-regression` | CC-BY-SA-4.0 | Use when pinning before/after sources and collecting PR or commit context for a regression investigation. |
| `property-based-testing` | Imported (`trailofbits/skills`) | `skills/property-based-testing` | CC-BY-SA-4.0 | Writes, reviews, and debugs property-based tests — Hypothesis, fast-check, proptest, jqwik, rapid, and Echidna or Med... |
| `quality-playbook` | Imported (`github/awesome-copilot`) | `skills/quality-playbook` | Apache-2.0 | Run a complete quality engineering audit on any codebase. Derives behavioral requirements from the code, generates sp... |
| `regression-hunt` | Imported (`trailofbits/skills`) | `skills/_plugins/regression-hunt/skills/regression-hunt` | CC-BY-SA-4.0 | Use when investigating regressions in PRs or commits, coordinating a regression campaign, or resuming saved progress. |
| `replay-regression` | Imported (`trailofbits/skills`) | `skills/_plugins/regression-hunt/skills/replay-regression` | CC-BY-SA-4.0 | Use when independently verifying a supplied PoC against fresh live before/after deployments. |
| `report-regressions` | Imported (`trailofbits/skills`) | `skills/_plugins/regression-hunt/skills/report-regressions` | CC-BY-SA-4.0 | Use when assembling or refreshing an evidence-linked regression report from saved campaign decisions. |
| `reproduce-bug` | Imported (`trailofbits/skills`) | `skills/_plugins/patching-bugs/skills/reproduce-bug` | CC-BY-SA-4.0 | Use when a named runtime or compiler bug in a local repository needs independent reproduction. |
| `reproduce-regression` | Imported (`trailofbits/skills`) | `skills/_plugins/regression-hunt/skills/reproduce-regression` | CC-BY-SA-4.0 | Use when deploying before/after systems and building a live-system PoC for a regression candidate. |
| `test-driven-development` | Imported (`obra/superpowers`) | `skills/test-driven-development` | MIT | Use when implementing any feature or bugfix, before writing implementation code |
| `test-gap-audit` | Imported (`github/awesome-copilot`) | `skills/test-gap-audit` | MIT | Run a read-only audit for missing, weak, stale, or mis-scoped test coverage. If the user does not name a scope, audit... |
| `validate-bug` | Imported (`trailofbits/skills`) | `skills/_plugins/patching-bugs/skills/validate-bug` | CC-BY-SA-4.0 | Use when a bug PoC package needs an independent rerun and judgment before patching. |
| `verification-before-completion` | Imported (`obra/superpowers`) | `skills/verification-before-completion` | MIT | Use when about to claim work is complete, fixed, or passing, before committing or creating PRs - requires running ver... |

## I. Research & Literature Review

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `create-technical-spike` | Imported (`github/awesome-copilot`) | `skills/create-technical-spike` | MIT | Create time-boxed technical spike documents for researching and resolving critical development decisions before imple... |

## J. Git & GitHub Operations

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `finishing-a-development-branch` | Imported (`obra/superpowers`) | `skills/finishing-a-development-branch` | MIT | Use when implementation is complete, all tests pass, and you need to decide how to integrate the work |
| `trailmark-review-gate` | Imported (`trailofbits/skills`) | `skills/trailmark-review-gate` | CC-BY-SA-4.0 | Runs a Trailmark structural review gate over a branch, pull request, fix commit, release diff, or git ref range to de... |
| `using-git-worktrees` | Imported (`obra/superpowers`) | `skills/using-git-worktrees` | MIT | Use when starting feature work that needs isolation from current workspace or before executing implementation plans -... |

## K. DevSecOps & Supply-Chain Security

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `agentic-actions-auditor` | Imported (`trailofbits/skills`) | `skills/agentic-actions-auditor` | CC-BY-SA-4.0 | Audits GitHub Actions workflows for security vulnerabilities in AI agent integrations including Claude Code Action, G... |
| `dependabot` | Imported (`github/awesome-copilot`) | `skills/dependabot` | MIT | Comprehensive guide for configuring and managing GitHub Dependabot. Use this skill when users ask about creating or o... |
| `github-actions-efficiency` | Imported (`github/awesome-copilot`) | `skills/github-actions-efficiency` | MIT | Audit GitHub Actions workflow efficiency and recommend fixes to reduce CI minutes and costs. |
| `github-actions-hardening` | Imported (`github/awesome-copilot`) | `skills/github-actions-hardening` | MIT | Security hardening reviewer for GitHub Actions workflow files (.github/workflows/*.yml). Reasons about the Actions th... |
| `secret-scanning` | Imported (`github/awesome-copilot`) | `skills/secret-scanning` | MIT | Guide for configuring and managing GitHub secret scanning, push protection, custom patterns, and secret alert remedia... |
| `supply-chain-risk-auditor` | Imported (`trailofbits/skills`) | `skills/supply-chain-risk-auditor` | CC-BY-SA-4.0 | Audits a project's dependencies for supply-chain risk: version-matched advisories for direct dependencies and the ful... |

## L. AI Agents & Evaluation

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `agent-governance` | Imported (`github/awesome-copilot`) | `skills/agent-governance` | MIT | Patterns and techniques for adding governance, safety, and trust controls to AI agent systems. Use this skill when: -... |
| `agent-owasp-compliance` | Imported (`github/awesome-copilot`) | `skills/agent-owasp-compliance` | MIT | Check any AI agent codebase against the OWASP Agentic Security Initiative (ASI) Top 10 risks. Use this skill when: - ... |
| `agentic-eval` | Imported (`github/awesome-copilot`) | `skills/agentic-eval` | MIT | Patterns and techniques for evaluating and improving AI agent outputs. Use this skill when: - Implementing self-criti... |
| `diagnosing-superpowers` | Imported (`obra/superpowers`) | `skills/diagnosing-superpowers` | MIT | Use when a superpowers session went wrong and your human partner wants to know why — repeated work, ignored plans, st... |
| `dispatching-parallel-agents` | Imported (`obra/superpowers`) | `skills/dispatching-parallel-agents` | MIT | Use when facing 2+ independent tasks that can be worked on without shared state or sequential dependencies |
| `skill-creator` | Imported (`anthropics/skills`) | `skills/skill-creator` | Apache-2.0 | Create new skills, modify and improve existing skills, and measure skill performance. Use when users want to create a... |
| `subagent-driven-development` | Imported (`obra/superpowers`) | `skills/subagent-driven-development` | MIT | Use when executing implementation plans with independent tasks in the current session |

## M. Documentation & Release Engineering

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `documentation-writer` | Imported (`github/awesome-copilot`) | `skills/documentation-writer` | MIT | Diátaxis Documentation Expert. An expert technical writer specializing in creating high-quality software documentatio... |
| `open-sourcing` | Imported (`trailofbits/skills`) | `skills/open-sourcing` | CC-BY-SA-4.0 | This skill should be used when the user asks to "open source this project", "prepare this repository for public relea... |
| `python-pypi-package-builder` | Imported (`github/awesome-copilot`) | `skills/python-pypi-package-builder` | MIT | End-to-end skill for building, testing, linting, versioning, and publishing a production-grade Python library to PyPI... |

## Z. AXIOMTRACE-Native Core Capabilities

| Skill Name | Origin | Location | License | Summary |
| :--- | :--- | :--- | :--- | :--- |
| `axiomtrace-anti-satisficing-scheduler` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-anti-satisficing-scheduler` | Apache-2.0 | Implements persistent Audit Obligation Ledgers, priority scheduling, and anti-satisficing guarantees so audits never ... |
| `axiomtrace-architecture-and-adrs` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-architecture-and-adrs` | Apache-2.0 | Defines AXIOMTRACE system architecture, adapter boundaries, dependency minimization, and Architecture Decision Record... |
| `axiomtrace-benchmarking-and-eval` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-benchmarking-and-eval` | Apache-2.0 | Guides CyberPlayground-aligned benchmark design, differential testing, deterministic replay, and multi-metric evaluat... |
| `axiomtrace-business-invariants` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-business-invariants` | Apache-2.0 | Models cross-file business workflows, finite state machines, authorization invariants, transactional integrity, and t... |
| `axiomtrace-cfg-dfg-pdg-slicing` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-cfg-dfg-pdg-slicing` | Apache-2.0 | Guides intra- and interprocedural Control Flow Graph (CFG), Data Flow Graph (DFG), Program Dependence Graph (PDG), an... |
| `axiomtrace-context-slicing-and-budget` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-context-slicing-and-budget` | Apache-2.0 | Guides graph-guided context slicing and LLM token budget optimization in AXIOMTRACE so models inspect minimal PDG/cal... |
| `axiomtrace-evidence-and-ai-verification` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-evidence-and-ai-verification` | Apache-2.0 | Enforces 9-field evidence provenance, separation of AI hypotheses from confirmed findings, uncertainty calibration, a... |
| `axiomtrace-incremental-pr-analysis` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-incremental-pr-analysis` | Apache-2.0 | Guides incremental GitHub Pull Request and diff impact analysis in AXIOMTRACE using AST/symbol diffs, reverse call/PD... |
| `axiomtrace-parsing-and-ast` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-parsing-and-ast` | Apache-2.0 | Guides Tree-sitter integration, concrete-to-normalized AST lowering, span preservation, parse-error accounting, and p... |
| `axiomtrace-research-and-novelty` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-research-and-novelty` | Apache-2.0 | Guides scientific methodology, literature synthesis, novelty validation, and reproducible research protocols for AXIO... |
| `axiomtrace-security-and-performance` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-security-and-performance` | Apache-2.0 | Guides threat modeling of AXIOMTRACE itself (untrusted repos, parser DoS, prompt injection, solver bounds) and perfor... |
| `axiomtrace-semantic-coverage` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-semantic-coverage` | Apache-2.0 | Defines and verifies AXIOMTRACE's 8-tier semantic audit coverage model, explicit denominators and exclusions, and bus... |
| `axiomtrace-symbol-and-callgraph` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-symbol-and-callgraph` | Apache-2.0 | Guides cross-file symbol resolution, call graph construction, interprocedural dispatch modeling, and conservative edg... |
| `axiomtrace-symbolic-and-smt` | Project-Native (`AXIOMTRACE`) | `skills/axiomtrace-symbolic-and-smt` | Apache-2.0 | Guides bounded symbolic execution, Z3 SMT constraint encoding, 6-state verification verdicts, and concrete counterexa... |
