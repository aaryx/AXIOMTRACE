## Summary
- Briefly describe the mission/scope and affected components.

## Checklist
- [ ] Aligned with [`AGENTS.md`](AGENTS.md) and relevant ADRs (`docs/architecture/adr/`).
- [ ] Added/updated unit, property-based, security, or integration tests (`>=90%` branch coverage target).
- [ ] `uv lock --check` and `python tools/skills/verify_skills.py` pass.
- [ ] `pytest`, `ruff check`, `ruff format --check`, `mypy`, `bandit`, and `pip-audit` pass with exit code `0`.
- [ ] Updated `CHANGELOG.md` and architecture/testing docs if behavior changed.
