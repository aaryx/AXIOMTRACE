# Threats to Validity

| Category | Specific Threat | Concrete Mitigation in AXIOMTRACE Methodology |
| :--- | :--- | :--- |
| **Internal Validity** | **Satisficing / Early-Stop Confound:** Baseline LLM stops early even with anti-stop prompt | Log voluntary termination vs budget exhaustion timestamps; run split-task and 3-run union controls |
| **Internal Validity** | **Spec Quality Circularity:** Hand-tuned invariants crafted specifically after seeing synthetic bugs | Pre-register invariant templates from domain specs before fixture authoring; test sensitivity to noisy/partial specs |
| **Internal Validity** | **Solver Model Gaps:** Z3 over-approximates external DB/ORM calls creating spurious counterexamples | Validate every `COUNTEREXAMPLE_FOUND` against path feasibility and mark unmodeled external boundaries explicitly |
| **External Validity** | **Python/FastAPI MVP Bias:** Results on Python/FastAPI may not generalize directly to dynamic Flask/Django or Go/TS | Explicitly scope claims to MVP subset; test across diverse handler styles (depends, middleware, routers, services) |
| **External Validity** | **Synthetic vs Real Realism Gap:** Injected business mutations may be simpler than organic prod bugs | Measure mechanism/structural complexity (`L0`/`L1`/`L2` hop count) and include real OSS Python projects |
| **Construct Validity** | **Exposure vs Verification Conflation:** High file coverage or static identification treated as detection | Report all 10 semantic coverage tiers separately; distinguish `IDENTIFIED_AT_SITE` from `VERIFIED_RECALL` |
| **Construct Validity** | **Unsupported Construct Masking:** Silently skipping dynamic/async code inflates verified % | Require `UNSUPPORTED` and `UNKNOWN` obligations inside denominators; audit denominator deltas |
| **Conclusion Validity** | **Small-Sample Stochasticity:** LLM run variance (CyberPlayground <40% 3-run overlap) | Run repeated trials (`>= 3`), use paired non-parametric tests + Holm-Bonferroni correction, publish confidence intervals |
| **Integrity Validity** | **Benchmark Leakage / Reward Hacking:** LLM recognizes OSS repo or inspects git history | Strip `.git` history and test directories in blind benchmark sandboxes; audit execution trajectories |
