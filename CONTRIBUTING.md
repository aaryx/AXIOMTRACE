# Contributing to AXIOMTRACE

All contributions must follow [`AGENTS.md`](AGENTS.md), [`docs/governance/DEVELOPMENT_WORKFLOW.md`](docs/governance/DEVELOPMENT_WORKFLOW.md), and [`docs/governance/QUALITY_GATES.md`](docs/governance/QUALITY_GATES.md).

## Requirements

1. **Architecture Before Code:** Propose core design changes via ADRs in `docs/architecture/adr/`.
2. **Test-Driven Development:** Write failing unit, property, or adversarial security tests before implementing production logic (`>=90%` branch coverage target).
3. **Deterministic & Read-Only Core:** Never introduce mandatory LLM calls or target-code execution into core analysis pipelines.
4. **Local Quality Gates:** Before opening a PR, run:
   ```powershell
   uv lock --check
   uv run --no-sync python tools/skills/verify_skills.py
   uv run --no-sync pytest --cov=src/axiomtrace --cov-branch
   uv run --no-sync ruff check src tests tools
   uv run --no-sync ruff format --check src tests tools
   uv run --no-sync mypy
   uv run --no-sync bandit -q -r src/axiomtrace tools/skills
   uv run --no-sync pip-audit
   ```
5. **Conventional Commits:** Prefix commit messages with `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `perf:`, `security:`, `chore:`, or `ci:`.
