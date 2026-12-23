# Mission 02 Implementation Plan: Safe Ingestion, Tree-sitter Lowering & Normalized IR

> **For agentic workers:** Follow `AGENTS.md`, `SKILL_ROUTING.md` (`axiomtrace-parsing-and-ast`, `axiomtrace-security-and-performance`, `test-driven-development`, `property-based-testing`, `modern-python`, `verification-before-completion`).

**Goal:** Implement the deterministic, read-only foundation layers of AXIOMTRACE (`1. Repository Ingestion`, `2. Source Inventory`, `3. Tree-sitter Parser Adapters`, and `4. Normalized AST IR`) with strict hostile-repo security guards and 100% parse-byte coverage accounting.

**Architecture:** Read-only repository ingestion (`pathlib` + symlink/junction containment + size caps) feeds `tree-sitter-python` parsing into a deterministic, span-preserving normalized IR (`pydantic` models) where every CST `ERROR`/`MISSING` or unhandled construct emits an explicit `UnsupportedConstruct` record.

**Tech Stack:** Python `3.12`, `uv`, `tree-sitter`, `tree-sitter-python`, `pydantic`, `pytest`, `hypothesis`, `ruff`, `mypy`, `bandit`.

**Spec:** [`docs/architecture/SYSTEM_ARCHITECTURE.md`](../architecture/SYSTEM_ARCHITECTURE.md), [`docs/architecture/COMPONENT_BOUNDARIES.md`](../architecture/COMPONENT_BOUNDARIES.md), [`docs/architecture/MVP_SCOPE.md`](../architecture/MVP_SCOPE.md), [`docs/architecture/THREAT_MODEL.md`](../architecture/THREAT_MODEL.md).

## Global Constraints

- Zero execution or dynamic `import` of analyzed repository files.
- Symlinks and Windows junctions escaping `repo_root` MUST be rejected and recorded as `FAILED_INGESTION`.
- `parsed_bytes + unparsed_bytes == total_source_bytes` invariant MUST hold on every file.
- Every IR node ID MUST be deterministic across Windows and Linux.
- Enable `[tool.uv] package = true` with `hatchling` or `uv_build` only when `src/axiomtrace/` is introduced in Task 1.

## Review Focus (5 High-Risk Failure Modes)

1. Symlinks or Windows directory junctions (`mklink /J`) escaping repository root.
2. Deeply nested Python syntax (`((((...))))` 5,000+ levels) triggering `RecursionError` during IR lowering.
3. Mixed encodings, BOMs, CRLF/LF differences, and non-UTF-8 binary masquerading as `.py`.
4. Filenames starting with `--` passed to Git revision/diff inspection.
5. Silent dropping of Tree-sitter `ERROR`, `MISSING`, or unsupported constructs (`eval`, `getattr`, `match`, async generators) from coverage denominators.

---

## Planned Tasks (TDD Order)

1. **Task 1 — Package Layout & Core Domain Schemas:** Switch `pyproject.toml` to package layout (`src/axiomtrace/`), define `RepoSnapshot`, `SourceInventoryManifest`, `ParseDiagnostic`, `UnsupportedConstruct`, and `IRModule` schemas with strict unit tests.
2. **Task 2 — Safe Repository Ingestion & Inventory:** TDD implementation of symlink/junction guards, `--` git CLI isolation, exclusion manifests, and Tier 1 (`Source Inventory Coverage`) accounting.
3. **Task 3 — Tree-sitter Python Parser Adapter:** Iterative CST traversal with byte-cap, depth-cap, timeout handling, and `ERROR`/`MISSING` extraction.
4. **Task 4 — Normalized AST IR Lowerer & Tier 2 Coverage:** Deterministic lowering of Python modules, functions, FastAPI decorators, calls, assignments, branches, loops, and `try`/`except`/`finally` blocks, plus Hypothesis property tests and adversarial nesting/encoding tests.
5. **Task 5 — Quality Gates & Differential Check:** Full `pytest`, `hypothesis`, `ruff`, `mypy`, `bandit`, `pip-audit`, `verify_skills.py`, and Mission 02 differential review.
