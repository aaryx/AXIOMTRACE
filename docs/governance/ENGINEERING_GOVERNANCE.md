# Engineering Governance & Mission Execution Standard

This document operationalizes `AGENTS.md` for all AXIOMTRACE implementation, research, and release missions.

## 1. Mission Gate Checklist (13 Mandatory Phases)

Every future implementation or research mission MUST progress through and record evidence for:

| Phase | Gate Requirement | Primary Evidence Artifact |
| :--- | :--- | :--- |
| 1. Skill Selection | Select primary + supporting skills via `SKILL_ROUTING.md` | Mission header / plan |
| 2. Scope & Acceptance | Define explicit inputs, outputs, invariants, exclusions | Spec / task plan |
| 3. Architecture / ADR | Record adapter boundaries, assumptions, threat surface | `docs/architecture/ADR-*.md` |
| 4. Failing Regression Test | Write failing test prior to fix/implementation | `tests/` diff / failure log |
| 5. Implementation | Implement deterministic core cleanly (`modern-python`) | Source diff |
| 6. Unit Testing | Pass unit + Hypothesis property tests | Test runner exit 0 + output |
| 7. Integration Testing | Pass multi-file / cross-adapter integration fixtures | Test runner exit 0 + output |
| 8. Security Review | Audit untrusted inputs, traversal, injection, FP checks | Security review checklist |
| 9. Performance Eval | Measure latency/RSS/tokens when touching hot paths | Benchmark log |
| 10. Coverage Review | Verify 8-tier semantic coverage + mutant kill rate | Coverage report |
| 11. Documentation Update | Update Diátaxis docs & ADRs cleanly | `docs/` diff |
| 12. Git Diff Review | Inspect full `git diff` and `differential-review` | Review verdict |
| 13. Verified Completion | Report `VERIFIED`/`PARTIALLY VERIFIED`/`FAILED`/`NOT EXECUTED` | Final mission report |

## 2. Skill Maintenance & Update Governance

- **No Automatic Updates:** Upstream skills are pinned to exact commit SHAs in `skills.lock.json`. Never run blind auto-updaters.
- **Staged Review Required:** Proposed upstream skill updates must be cloned into an isolated staging folder, scanned for security/injection/symlinks/broken links, diffed against current `skills/`, and re-locked via `tools/skills/generate_lockfile.py`.
- **Integrity Gate:** Any pull request modifying `skills/`, `.agents/skills.json`, `tools/skills/`, or `skills.lock.json` MUST pass `python tools/skills/verify_skills.py` and `python -m unittest discover -s tests/skills -v`.
