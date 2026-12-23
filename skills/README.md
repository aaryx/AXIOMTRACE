# AXIOMTRACE Project-Scoped Skills

This directory is the **single canonical skill collection** for AXIOMTRACE, discovered natively by Antigravity via `.agents/skills.json`.

- **Total active skills:** 90 (76 vetted upstream skills + 14 AXIOMTRACE-native skills)
- **Standard:** [Agent Skills Open Standard](https://agentskills.io)
- **Integrity Lockfile:** [`../skills.lock.json`](../skills.lock.json)
- **Routing & Governance:** [`../docs/skills/SKILL_ROUTING.md`](../docs/skills/SKILL_ROUTING.md)

## Directory Layout

- `skills/<skill-name>/` — Standalone skills (imported + `axiomtrace-*` native skills)
- `skills/_plugins/<plugin>/skills/<skill-name>/` — Preserved multi-resource Trail of Bits plugins (`dimensional-analysis`, `regression-hunt`, `patching-bugs`) whose skills resolve `../../` sibling directories (`agents/`, `docs/`, `references/`, `schemas/`, `scripts/`). Unreviewed `hooks/` directories are excluded.

## Validation & Synchronization

Run all checks from repository root:

```powershell
python tools/skills/verify_skills.py
python -m unittest discover -s tests/skills -v
python tools/skills/sync_skills.py --target claude   # dry-run mirror preview
```

See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) for upstream copyright and license terms.
