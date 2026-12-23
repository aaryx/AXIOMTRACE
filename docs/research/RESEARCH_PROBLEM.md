# AXIOMTRACE Research Problem Statement

## 1. Problem Context

Repository-level automated security auditing faces a structural gap between **pattern-matching static analysis** (fast, deterministic, but blind to domain-specific cross-file business invariants) and **autonomous LLM auditing agents** (flexible semantic reasoning, but stochastic, unverified, prone to premature termination, and blind to large-codebase exploration limits).

Empirical evidence from **CyberPlayground** (`arXiv:2612.18102v1`, Chen et al., 2026) across **178** blind repository-level audit tasks and **501** synthesized vulnerabilities in **90** open-source projects demonstrates four verified failure modes in current frontier agentic auditors:

1. **Non-scaling exploration:** As repository first-party size increases 29-fold (from 16.6k to 481k mean LOC), code read by agents less than doubles (9.8k to 17.8k lines), dropping source share inspected from **59.1%** (<30k LOC) to **3.7%** (≥300k LOC), bug-site coverage from **93.8%** to **26.4%**, and verified recall from **52.8%** to **13.9%**.
2. **Satisficing & premature termination:** **93.4%** of default runs stop voluntarily before the 2-hour cap and **0** hit the 1,500-turn cap, yet verified recall drops from **63.7%** (1–3 bugs) to **35.9%** (≥7 bugs). Splitting 7 high-multiplicity tasks into 93 single-bug tasks lifts pooled verified recall from **27.7%** to **35.2%** (at 11.7×–17.5× cost), and combining 3 independent runs expands recall by **42%–47%**. Agents stop because they satisfice after early discoveries rather than exhausting obligations.
3. **Subagent context fragmentation:** Enabling subagents lifts bug-site coverage (**72.0% → 89.9%**) and recall (**37.4% → 44.5%**) at **2.6×** cost, but identification on newly reached sites drops to **36.6%** (vs **62.9%** on main-agent sites) because workers lack shared architectural/invariant context.
4. **Non-crashing cross-file business-logic blindness:** Without crash/sanitizer signals, web-suite verified recall drops to **8.1%–37.2%** (vs **34.5%–66.7%** memory-suite). On inspected sites in the web suite, identification collapses from **63.6%** (L0 single-function) to **43.3%** (L1 single chain) to **23.2%** (L2 project-level cross-file logic), with **48.6%** of L2 targets read in full without identification.

## 2. Distinguished Diagnostics vs. Detection Accuracy

Following CyberPlayground's decomposition, AXIOMTRACE strictly distinguishes:
- **Source exposure** (bytes/lines opened),
- **Bug-site coverage** (whether vulnerable lines were parsed/inspected),
- **Identification at covered sites** (whether the flaw was recognized among inspected code—e.g., 23.2% for web L2), and
- **Verified recall / precision** (independently confirmed findings against ground truth).

Conflating file exposure or covered-site identification with repository-wide detection accuracy masks unexplored attack surfaces and unverified false positives.

## 3. Research Objective

Design and validate a **local-first, deterministic-core, coverage-aware cross-file business-logic verification architecture** that:
1. Extracts deterministic structural, control-flow, data-flow, and dependence graphs (explicitly preserving unresolved/dynamic edge uncertainty),
2. Verifies declared cross-file business workflows, state machines, authorization dominance, and transactional invariants via bounded symbolic/SMT analysis (`Z3`) with reproducible counterexamples,
3. Tracks every independent verification obligation in a persistent **Audit Obligation Ledger** to eliminate premature satisficing and publish honest 10-metric semantic audit coverage, and
4. Uses optional LLM reasoning only over minimal graph-guided slices, strictly quarantined behind deterministic 9-field provenance verification.
