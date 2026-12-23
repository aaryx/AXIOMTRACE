# AXIOMTRACE Development Workflow

All engineering work in AXIOMTRACE follows the 13-step mission lifecycle in [`AGENTS.md`](../../AGENTS.md) and mission-scoped skill routing in [`SKILL_ROUTING.md`](../skills/SKILL_ROUTING.md).

## 1. Environment & Tooling

- **Project Python:** Pinned via `.python-version` (`3.12`) and managed exclusively via `uv` (`uv.lock` committed, `.venv` gitignored).
- **Command Execution:** Run all Python tools through `uv run --no-sync` / `uv run` rather than modifying global Python installations.
- **No Product Implementation Without ADRs:** Any new core subsystem under `src/` requires a specification and accepted ADR in `docs/architecture/` first.

## 2. Standard Development Loop

1. **Select Skills:** Activate primary and supporting skills for the mission per `SKILL_ROUTING.md`.
2. **Isolate & Plan:** Write an implementation plan (`writing-plans`) with explicit interfaces, assumptions, and negative/adversarial test cases.
3. **TDD Red-Green-Refactor:** Write failing unit and Hypothesis property tests before writing implementation code (`test-driven-development`).
4. **Static Checks:** Run `uv run ruff check .`, `uv run ruff format --check .`, and `uv run mypy`.
5. **Security & Integrity Checks:** Run `uv run bandit`, `uv run pip-audit`, and `uv run python tools/skills/verify_skills.py`.
6. **Differential & Coverage Verification:** Verify 8-tier semantic coverage accounting and mutation resistance where applicable.
7. **Review & Commit:** Inspect full `git diff`, verify completion evidence (`verification-before-completion`), and commit cohesive units locally without pushing unless explicitly approved.
