# AXIOMTRACE Quality Gates

No mission or pull request may be marked complete unless every applicable gate passes with fresh command output and exit code `0`.

| Gate | Command / Check | Failure Policy |
| :--- | :--- | :--- |
| **G1. Skill Integrity** | `uv run python tools/skills/verify_skills.py` | Blocks merge on any schema, hash, symlink, or broken-link error |
| **G2. Skill Infra Tests** | `uv run pytest tests/skills` (or `unittest`) | Blocks merge on any failure |
| **G3. Lint & Format** | `uv run ruff check .` and `uv run ruff format --check .` | Blocks merge on any lint or formatting error |
| **G4. Type Safety** | `uv run mypy` | Blocks merge on any strict typing violation |
| **G5. Code & Dep Security** | `uv run bandit -r tools tests` and `uv run pip-audit` | Blocks on unmitigated medium/high findings or known CVEs |
| **G6. Unit & Property Tests** | `uv run pytest` | Blocks on any failed test; skipped tests require explicit justification |
| **G7. Reproducible Lockfile** | `uv lock --check` | Blocks if `pyproject.toml` and `uv.lock` diverge |
| **G8. Evidence Honesty** | Manual + schema audit | Blocks if `UNKNOWN`/`UNSUPPORTED` is mapped to `PASS` or `AI_HYPOTHESIS` leaks into `CONFIRMED_FINDING` |
| **G9. Secret Hygiene** | Secret scan + `git diff` review | Blocks on any secret token, `.staging*`, or unreviewed third-party dump |

## Reporting Rules
Every gate in a mission completion report MUST be labeled strictly as one of:
- `VERIFIED` (command executed after final edit, exit `0`, full output inspected)
- `PARTIAL` / `PARTIALLY VERIFIED` (scoped/subset run or non-blocking warning)
- `FAILED` (non-zero exit code)
- `NOT EXECUTED` / `NOT VERIFIED`
