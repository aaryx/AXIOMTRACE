# AXIOMTRACE Research Hypotheses

All four statements below are **testable, falsifiable hypotheses**, not established claims.

---

## H1 — Graph-Guided Context Selection
> *Graph-guided context selection (PDG + cross-file invariant slices) improves cross-file business-logic defect identification (L1/L2) under matched token and wall-clock budgets compared to text/file-search LLM exploration.*

- **Independent Variables (IV):** Context selection strategy (`Graph-guided PDG + workflow slice` vs `Naive file/grep agent exploration`).
- **Dependent Variables (DV):** Cross-file verified recall (`L1`/`L2`), precision, total tokens consumed, bug-site coverage.
- **Control Conditions:** Identical model, prompt template, temperature/seed, wall-clock cap, and token budget; deterministic verifier held fixed.
- **Baseline Methods:** Standalone LLM agent (Claude/Codex-style file tools) and Trailmark-only structural context.
- **Dataset Requirements:** Multi-file Python/FastAPI repos with L0, L1, and L2 business-logic defects + clean controls.
- **Confounding Factors:** Host-project memorization, slice truncation depth, framework decorator conventions.
- **Evaluation Metrics:** Cross-file identification rate, verified recall, precision, token-per-verified-bug efficiency.
- **Falsification Condition:** Graph-guided slicing fails to achieve statistically significant improvement in L1/L2 verified recall (or increases false negatives via over-aggressive slice pruning) under matched token budgets.
- **Statistical Plan:** Paired Wilcoxon signed-rank / McNemar's test across matched tasks (`alpha = 0.05` with Holm-Bonferroni correction across H1–H4); report Cliff's delta / odds ratios and 95% Wilson CIs.
- **Defensibility Assessment:** **Strong defensible contribution** — directly tests CyberPlayground Recommendation #2 & §6.4 web L2 collapse (`23.2%`).

---

## H2 — Anti-Satisficing Verification-Obligation Ledger
> *An explicit, persistent Audit Obligation Ledger eliminates premature voluntary audit termination and increases multi-vulnerability verified recall compared with self-terminating agentic audits.*

- **IV:** Scheduling policy (`Explicit Obligation Ledger with anti-satisficing completion gate` vs `Unstructured agent loop with anti-stop prompt`).
- **DV:** Multi-bug task verified recall, obligation completion ratio, voluntary early-stop rate, run-to-run variance across 3 trials.
- **Control Conditions:** Same underlying detector/solver, same task multiplicity (`1` vs `3–10` defects per repo), same wall-clock/token caps.
- **Baseline Methods:** Prompt-only anti-satisficing (*"Do not stop after the first finding"*) as tested in CyberPlayground §3.1.
- **Dataset Requirements:** Multi-defect repositories (`>= 3` independent cross-file invariants/defects per repo, including shadowed/secondary endpoints).
- **Confounding Factors:** Token budget exhaustion before low-priority obligations (must track `INCOMPLETE` explicitly).
- **Evaluation Metrics:** Verified recall at multiplicity >=3, 3-run Jaccard overlap stability, obligation completion rate.
- **Falsification Condition:** Multi-vulnerability recall and completion coverage show no significant gain over prompt-only control, or budget overhead causes worse overall verified recall within fixed budgets.
- **Statistical Plan:** Paired comparison across multi-defect tasks (McNemar / mixed-effects logistic regression controlling for defect count and repo LOC).
- **Defensibility Assessment:** **Strong defensible contribution** — directly addresses CyberPlayground §6.3 finding (`93.4%` voluntary stops, `63.7% → 35.9%` drop).

---

## H3 — Invariant-Driven Deterministic Checking vs. Standalone LLM Audits
> *Invariant-driven deterministic verification (CFG/PDG + Z3 SMT) paired with 9-field evidence gating reduces unverified/false-positive findings compared with standalone LLM auditing while preserving or improving recall on declared invariant classes.*

- **IV:** Verification pipeline (`Deterministic Invariant + Z3 + 9-field Provenance Gate` vs `Standalone LLM Audit` vs `Semgrep/CodeQL SAST`).
- **DV:** False Positive Rate (FPR) on clean controls, precision, verified recall, unverified-claim rate.
- **Control Conditions:** Identical target snapshots, identical threat models, identical invariant specifications (where applicable).
- **Baseline Methods:** Standalone frontier LLM audit, Semgrep OSS, CodeQL, CrossHair (where sandboxed single-function applies).
- **Dataset Requirements:** Paired vulnerable + patched/clean FastAPI fixtures across state-machine, authorization, and transactional rules.
- **Confounding Factors:** Quality/completeness of authored Invariant DSL rules (must run ablations with incomplete/noisy specs).
- **Evaluation Metrics:** Precision, Recall, F1, FPR, Counterexample Validity Rate, Unverified Claim Rate.
- **Falsification Condition:** Deterministic engine yields higher FPR or significantly lower recall than standalone LLM or conventional SAST on declared invariant classes.
- **Statistical Plan:** Paired bootstrap confidence intervals (10,000 resamples) for Precision/Recall/F1/FPR differences; McNemar exact test on per-fixture outcomes.
- **Defensibility Assessment:** **Strong defensible contribution** — addresses LLM hallucination and lack of formal business-logic rules in SAST.

---

## H4 — Incremental Reverse-PDG Dependency Analysis
> *Incremental AST/symbol diffing with reverse call/PDG blast-radius invalidation reduces re-verification runtime and token cost on Pull Requests while preserving identical verdicts on supported invariant scopes compared to cold full-repo runs.*

- **IV:** Execution mode (`Incremental Reverse-PDG Blast-Radius Invalidation` vs `Cold Full-Repository Verification`).
- **DV:** End-to-end runtime, LLM tokens, Z3 solver calls, verdict equivalence rate against cold run.
- **Control Conditions:** Identical `base` and `head` commits, identical invariant specs, warm vs cold cache.
- **Baseline Methods:** Cold full-repo AXIOMTRACE run; file-diff-only naive incremental analysis (which misses indirect cross-file callers!).
- **Dataset Requirements:** Multi-commit PR sequences including direct route edits, shared-helper auth regressions, and whitespace/comment-only commits.
- **Confounding Factors:** Cache key bugs (e.g., global middleware edits or spec changes); must verify zero false cache hits.
- **Evaluation Metrics:** Speedup factor, token reduction %, Verdict Equivalence Rate (`100%` target on supported scope), Cross-file regression catch rate vs file-diff-only baseline.
- **Falsification Condition:** Incremental mode misses regressions caught by the cold full-repo run (`Verdict Equivalence < 100%` on supported scope) or offers negligible cost reduction (<15%) on typical PRs.
- **Statistical Plan:** Paired runtime/cost ratio across PR benchmark corpus; exact equivalence assertion (`0` missed regressions vs cold run).
- **Defensibility Assessment:** **Defensible engineering & research contribution** — builds on Reviser/IncA for cross-file business invariants.
