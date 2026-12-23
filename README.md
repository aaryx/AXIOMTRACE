# AXIOMTRACE

**Coverage-Aware Cross-File Business Logic Verification Engine**

> **Project Status:** Research, Architecture, Governance & Environment Foundation (Mission 01). Product source implementation begins in Mission 02.

## Quick Environment Setup (Local-First)

AXIOMTRACE pins Python `3.12` via `.python-version` and manages dependencies reproducibly with `uv`:

```powershell
# Verify lockfile and create/sync .venv (no global Python changes)
uv sync --locked

# Run validation & quality gates
uv run --no-sync python tools/skills/verify_skills.py
uv run --no-sync pytest
uv run --no-sync ruff check .
uv run --no-sync mypy
uv run --no-sync bandit -q -r tools/skills
uv run --no-sync pip-audit
```

## Key Documents

- **Governance & Routing:** [`AGENTS.md`](AGENTS.md), [`docs/skills/SKILL_ROUTING.md`](docs/skills/SKILL_ROUTING.md)
- **Research Baseline & Hypotheses:** [`docs/research/RESEARCH_PROBLEM.md`](docs/research/RESEARCH_PROBLEM.md), [`docs/research/RESEARCH_HYPOTHESES.md`](docs/research/RESEARCH_HYPOTHESES.md)
- **Architecture & ADRs:** [`docs/architecture/SYSTEM_ARCHITECTURE.md`](docs/architecture/SYSTEM_ARCHITECTURE.md), [`docs/architecture/adr/`](docs/architecture/adr/)
