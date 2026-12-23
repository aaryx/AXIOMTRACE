---
title: "ADR-0006: Reproducible Python 3.12 Toolchain with uv and Minimal Foundation Stack"
status: "Accepted"
date: "2026-12-23"
authors: "AXIOMTRACE Architecture Team"
tags: ["architecture", "toolchain", "python", "uv", "reproducibility"]
supersedes: ""
superseded_by: ""
---

# ADR-0006: Reproducible Python 3.12 Toolchain with uv and Minimal Foundation Stack

## Status

**Accepted**

## Context

The host workstation currently runs `Python 3.14.3` globally without `uv` installed. Evaluating all 16 Section 14 candidate packages against live PyPI metadata on 2026-12-23 showed that `trailmark 0.10.0` targets `py312` (`requires-python >=3.12`), `networkx 3.7` explicitly excludes `3.14.1`, and `mutmut 3.10.0` warns in its README that Windows lacks `os.fork()`, causing slow process-per-mutant fallback on Windows. Meanwhile, `tree-sitter 0.27.0`, `tree-sitter-python 0.25.0`, `z3-solver 5.5.0.0`, `rustworkx 0.18.1`, `pydantic 2.14.4`, `typer 0.29.5`, `rich 15.0.0`, `hypothesis 6.177.3`, `pytest 9.2.0`, `pytest-cov 7.1.0`, `ruff 0.17.8`, `mypy 2.5.0`, `bandit 1.9.4`, `pip-audit 2.10.1`, and `pyyaml 6.0.5` all provide verified Windows `win_amd64` / `py3-none-any` wheels on Python `3.12`.

## Decision

1. Pin project Python to **Python `3.12`** (`.python-version`, `requires-python = ">=3.12,<3.14"`) managed by standalone user-local **`uv 0.14.0`** (`D:\Project\.tools\uv\uv.exe`, SHA-256 verified) with project-local `.venv/` and committed `uv.lock`, leaving global `C:\Python314` untouched.
2. Install **only** the approved minimal foundation stack (`pydantic`, `pyyaml`, `typer`, `rich`, `tree-sitter`, `tree-sitter-python`, `rustworkx`, `z3-solver`, plus `dev` tools `pytest`, `pytest-cov`, `hypothesis`, `ruff`, `mypy`, `bandit`, `pip-audit`, `types-PyYAML`).
3. Keep `trailmark` as an optional extra (`[project.optional-dependencies] trailmark`), **omit** `networkx` (redundant with `rustworkx`), and **defer** `mutmut` until Mission 04/05 coverage testing (evaluating `mutmut` vs `pytest-gremlins` for Windows performance).

## Consequences

### Positive

- **POS-001**: Deterministic cross-platform `uv.lock` verified with `uv sync`, `ruff`, `mypy`, `pytest`, `bandit`, and `pip-audit` (`0` vulnerabilities).
- **POS-002**: Zero modification to global system Python (`C:\Python314`) and zero unrequested Rust toolchain installation.
- **POS-003**: `tree-sitter==0.27.0` remains compatible with optional `trailmark>=0.10.0` (`<0.28`).

### Negative

- **NEG-001**: Contributors on machines without `uv` must install `uv` (or use standard PEP 621 tooling) and Python 3.12.
- **NEG-002**: Mutation testing tooling (`mutmut` vs `pytest-gremlins`) requires explicit selection in a later mission.

## Alternatives Considered

### Target System Python 3.14.3 Directly with Global `pip`

- **ALT-001**: **Description**: Install dependencies into global `C:\Python314` without `uv` or lockfiles.
- **ALT-002**: **Rejection Reason**: Violates global-Python isolation, lacks `uv.lock` hash reproducibility, and risks 3.14 ecosystem edge cases (`networkx !=3.14.1`).

### Install All 16 Candidates Including `networkx` and `mutmut` Now

- **ALT-003**: **Description**: Eagerly add redundant graph and mutation packages to `pyproject.toml`.
- **ALT-004**: **Rejection Reason**: Violates Section 14 dependency minimization ("Do not install every candidate unnecessarily").

## Implementation Notes & Reconsideration Triggers

- **IMP-001**: Set `[tool.uv] package = false` until Mission 02 establishes `src/axiomtrace/` so no placeholder product code is created prematurely.
- **IMP-002**: **Reconsideration Trigger:** Upgrade Python pin to `3.13` or `3.14` once all core and optional (`trailmark`, mutation) dependencies verify full Windows/Linux CI parity on that minor release.

## References

- **REF-001**: `pyproject.toml`, `.python-version`, `uv.lock`
- **REF-002**: `skills/modern-python/SKILL.md`
