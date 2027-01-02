# AXIOMTRACE

**Coverage-Aware Cross-File Business Logic Verification Engine**

> **Current Implementation Status (Mission 04 Complete):** Components 1–7 and program-analysis foundations (**Secure Repository Ingestion**, **Deterministic Source Inventory**, **Tree-sitter Python Parser Adapter**, **Normalized IR**, **Lexical Symbol & Cross-File Import/Call Resolution**, **`rustworkx` `ProgramGraphProvider`**, **Intraprocedural & Exceptional CFG**, **Conservative & Bounded Interprocedural DFG**, **Evidence-Backed PDG & Program Slicing**, and **Static FastAPI Workflow Discovery**) plus **Semantic Coverage Tiers 1–5** are implemented and verified. Invariant DSL parsing, obligation generation, Z3 SMT solving, anti-satisficing scheduling (`Tiers 6–8`), quarantined LLM verification, and incremental PR bots remain **planned** for Mission 05+.

## Overview & Research Motivation

Automated security audits frequently fail on multi-file business-logic vulnerabilities because pattern-matching SAST misses domain invariants while autonomous LLM agents stop prematurely and lose accuracy as repository size or cross-file depth grows. Grounded in **CyberPlayground** (`arXiv:2612.18102v1`, Chen et al., 2026), AXIOMTRACE addresses:

- **Non-scaling exploration** in large repositories via bounded forward/backward PDG slicing
- **Agent satisficing** and premature audit termination
- **Non-crashing cross-file business-logic flaws** (state transitions, authorization dominance, quantitative conservation, idempotency)
- **Conflated exposure vs. semantic verification coverage** across 8 independent coverage tiers
- **Unverified AI hypotheses** separated strictly from deterministically verified findings

## Architecture Overview

```mermaid
flowchart TD
    Ingest["1-2. Read-Only Ingestion & Source Inventory [Implemented: Tiers 1-2]"] --> Parse["3-4. Tree-sitter Python Parser & Normalized IR [Implemented]"]
    Parse --> SymGraph["5-6. Symbols, Imports, Calls & ProgramGraphProvider [Implemented: Tiers 3-4]"]
    SymGraph --> Flow["4a-4d. CFG, Exceptions, DFG & Interprocedural Flow [Implemented]"]
    Flow --> PDGSlice["4e-4f. Evidence-Backed PDG & Program Slicing [Implemented]"]
    SymGraph --> FastAPI["7. Static FastAPI Workflow Discovery [Implemented: Tier 5]"]
    PDGSlice --> Invariants["8-9. Invariant DSL & Obligation Generator [Planned: Mission 05]"]
    FastAPI --> Invariants
    Invariants --> Z3Ledger["10-14. Z3 Verifier, Anti-Satisficing Ledger & Tiers 6-8 [Planned: Mission 05]"]
    Z3Ledger --> Out["15-18. Quarantined AI Slices, Incremental PR & SARIF [Planned: Mission 06+]"]
```

## Technology Stack

- **Language & Environment:** Python `3.12` (`.python-version`), `uv` (`uv.lock`)
- **Parsing, Symbols & Graphs:** `tree-sitter` (`0.27.0`), `tree-sitter-python` (`0.25.0`), `pydantic` (`2.14.4`), `rustworkx` (`0.18.1`), optional `trailmark` adapter
- **Program Analysis & Workflows (Implemented):** Structured/Exceptional CFG, Monotone & Interprocedural DFG, Synthetic-Exit PDG, Forward/Backward Program Slicing, Static FastAPI Discovery
- **Planned Verification Stack:** `z3-solver` (`5.5.0.0`), YAML Invariant DSL, Anti-Satisficing Obligation Ledger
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
- Target Python code is **never** imported or executed during static ingestion, parsing, symbol resolution, CFG/DFG/PDG construction, slicing, or FastAPI workflow discovery.
- Symlinks, Windows directory junctions, reparse points, Alternate Data Streams, UNC paths, reserved device names, and root-escaping paths are rejected with structured diagnostics.
- Bounded worklists, `finally` unwinding depth caps, interprocedural depth/context/edge caps, and slice traversal limits prevent pathological denial-of-service by emitting explicit `INCOMPLETE` results.
- See [`docs/security/INGESTION_SECURITY_MODEL.md`](docs/security/INGESTION_SECURITY_MODEL.md) and [`docs/architecture/THREAT_MODEL.md`](docs/architecture/THREAT_MODEL.md).

## Research References & Roadmap

- Primary empirical baseline: *CyberPlayground: A Controllable Benchmark for Repository-Level Agentic Vulnerability Discovery* ([`arXiv:2612.18102v1`](https://arxiv.org/html/2612.18102v1))
- Literature synthesis & competitive matrix: [`docs/research/LITERATURE_REVIEW.md`](docs/research/LITERATURE_REVIEW.md), [`docs/research/COMPETITIVE_ANALYSIS.md`](docs/research/COMPETITIVE_ANALYSIS.md)
- Roadmap:
  - **Mission 00–01:** Governance, 90-skill ecosystem, research validation, ADRs 0001–0006, reproducible `uv` setup *(Complete)*
  - **Mission 02:** Safe ingestion, source inventory, Tree-sitter Python parser, normalized IR, Tiers 1–2 coverage *(Complete)*
  - **Mission 03:** Cross-file lexical symbols, static imports, conservative call resolution, `rustworkx` `ProgramGraphProvider`, Tiers 3–4 coverage *(Complete)*
  - **Mission 04:** Structured & exceptional CFG, conservative & interprocedural DFG, synthetic-exit PDG, forward/backward slicing, static FastAPI workflows (`Tier 5` live) *(Complete)*
  - **Mission 05+:** YAML Invariant DSL parser, obligation generator, bounded Z3 SMT verifier, anti-satisficing ledger (`Tiers 6–8`), quarantined AI slices, incremental PR analysis *(Next)*

## License & Attribution

Original AXIOMTRACE source code and documentation are licensed under the **Apache License 2.0** (`LICENSE`). See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and [`skills/THIRD_PARTY_NOTICES.md`](skills/THIRD_PARTY_NOTICES.md) for third-party skill (`CC-BY-SA-4.0`, `MIT`, `Apache-2.0`) and dependency notices.
