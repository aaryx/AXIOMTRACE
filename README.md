# AXIOMTRACE

**Coverage-Aware Cross-File Business Logic Verification Engine**

> **Current Implementation Status (Mission 03 Complete):** Components 1–6 (**Secure Repository Ingestion**, **Deterministic Source Inventory**, **Tree-sitter Python Parser Adapter**, **Normalized IR**, **Lexical Symbol & Cross-File Import/Call Resolution**, and **`rustworkx`-backed `ProgramGraphProvider`**) plus **Semantic Coverage Tiers 1–4** (`Tier 5` explicitly `NOT_IMPLEMENTED`) are implemented and verified. CFG/DFG/PDG slicing, FastAPI workflow extraction, Z3 invariant solving, anti-satisficing scheduling, and PR bots remain **planned** (not yet implemented).

## Overview & Research Motivation

Automated security audits frequently fail on multi-file business-logic vulnerabilities because pattern-matching SAST misses domain invariants while autonomous LLM agents stop prematurely and lose accuracy as repository size or cross-file depth grows. Grounded in **CyberPlayground** (`arXiv:2612.18102v1`, Chen et al., 2026), AXIOMTRACE addresses:

- **Non-scaling exploration** in large repositories
- **Agent satisficing** and premature audit termination
- **Non-crashing cross-file business-logic flaws** (state transitions, authorization dominance, quantitative conservation, idempotency)
- **Conflated exposure vs. semantic verification coverage**
- **Unverified AI hypotheses** separated strictly from deterministically verified findings

## Architecture Overview

```mermaid
flowchart TD
    Ingest["1. Read-Only Ingestion [Implemented]"] --> Inv["2. Source Inventory [Implemented]"]
    Inv --> Parse["3. Tree-sitter Python Parser [Implemented]"]
    Parse --> IR["4. Normalized IR [Implemented]"]
    Inv --> Cov12["Coverage Tiers 1-2 [Implemented]"]
    Parse --> Cov12
    IR --> SymGraph["5-6. Symbols, Imports, Calls & ProgramGraphProvider [Implemented]"]
    SymGraph --> Cov34["Coverage Tiers 3-4 [Implemented; Tier 5 NOT_IMPLEMENTED]"]
    SymGraph --> WfInv["7-9. CFG/DFG/PDG, Workflows, Invariants & Obligations [Planned: Mission 04]"]
    WfInv --> Z3Ledger["10-14. Z3 Verifier, Ledger & Coverage Tiers 5-8 [Planned: Mission 05]"]
    Z3Ledger --> Out["15-18. Quarantined AI, Incremental PR & SARIF [Planned: Mission 06+]"]
```

## Technology Stack

- **Language & Environment:** Python `3.12` (`.python-version`), `uv` (`uv.lock`)
- **Parsing, Symbols & Graphs:** `tree-sitter` (`0.27.0`), `tree-sitter-python` (`0.25.0`), `pydantic` (`2.14.4`), `rustworkx` (`0.18.1`), optional `trailmark` adapter
- **Planned Verification Stack:** `z3-solver` (`5.5.0.0`), CFG/DFG/PDG slicing, anti-satisficing ledger
- **Quality & Security Tooling:** `pytest`, `pytest-cov`, `hypothesis`, `ruff`, `mypy`, `bandit`, `pip-audit`

## Development Setup

```powershell
# Verify lockfile and install project-local virtual environment
uv sync --locked

# Run full verification and quality gates
uv lock --check
uv run --no-sync python tools/skills/verify_skills.py
uv run --no-sync pytest --cov=src/axiomtrace --cov-branch --cov-report=term-missing
uv run --no-sync ruff check src tests tools
uv run --no-sync ruff format --check src tests tools
uv run --no-sync mypy
uv run --no-sync bandit -q -r src/axiomtrace tools/skills
uv run --no-sync pip-audit
```

## Security Model

AXIOMTRACE analyzes target repositories in **strictly read-only mode** and treats every repository file, path, symlink, `.git/` directory, comment, and configuration file as untrusted input:
- Target Python code is **never** imported or executed during static ingestion, parsing, or IR normalization.
- Symlinks, Windows directory junctions, reparse points, Alternate Data Streams, UNC paths, reserved device names, and root-escaping paths are rejected with structured diagnostics.
- See [`docs/security/INGESTION_SECURITY_MODEL.md`](docs/security/INGESTION_SECURITY_MODEL.md) and [`docs/architecture/THREAT_MODEL.md`](docs/architecture/THREAT_MODEL.md).

## Research References & Roadmap

- Primary empirical baseline: *CyberPlayground: A Controllable Benchmark for Repository-Level Agentic Vulnerability Discovery* ([`arXiv:2612.18102v1`](https://arxiv.org/html/2612.18102v1))
- Literature synthesis & competitive matrix: [`docs/research/LITERATURE_REVIEW.md`](docs/research/LITERATURE_REVIEW.md), [`docs/research/COMPETITIVE_ANALYSIS.md`](docs/research/COMPETITIVE_ANALYSIS.md)
- Roadmap:
  - **Mission 00–01:** Governance, 90-skill ecosystem, research validation, ADRs 0001–0006, reproducible `uv` setup *(Complete)*
  - **Mission 02:** Safe ingestion, source inventory, Tree-sitter Python parser, normalized IR, Tiers 1–2 coverage *(Complete)*
  - **Mission 03:** Cross-file lexical symbols, static imports, conservative call resolution, `rustworkx` `ProgramGraphProvider`, Tiers 3–4 coverage *(Complete)*
  - **Mission 04:** CFG/DFG/PDG slicing, FastAPI workflow extraction (`Tier 5`), YAML invariant validator, obligation generator *(Next)*
  - **Mission 05+:** Bounded Z3 SMT verifier, anti-satisficing ledger (`Tiers 6–8`), quarantined AI slices, incremental PR analysis

## License & Attribution

Original AXIOMTRACE source code and documentation are licensed under the **Apache License 2.0** (`LICENSE`). See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and [`skills/THIRD_PARTY_NOTICES.md`](skills/THIRD_PARTY_NOTICES.md) for third-party skill (`CC-BY-SA-4.0`, `MIT`, `Apache-2.0`) and dependency notices.
