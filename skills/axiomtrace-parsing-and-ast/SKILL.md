---
name: axiomtrace-parsing-and-ast
description: >-
  Guides Tree-sitter integration, concrete-to-normalized AST lowering, span
  preservation, parse-error accounting, and parser fuzzing for AXIOMTRACE. Use
  when building language frontends, AST normalizers, or parser robustness tests.
license: Apache-2.0
metadata:
  author: axiomtrace-team
  version: "1.0.0"
  covers: "tree-sitter-engineering, ast-normalization, parser-fuzzing"
---

# AXIOMTRACE Parsing & AST Normalization

Lower multi-language Tree-sitter concrete syntax trees into a deterministic, span-preserving normalized AST IR while accounting for every unparsed or unsupported construct.

## Scope and Prerequisites

- **Use when:** Adding Tree-sitter grammars, normalizing language ASTs into AXIOMTRACE IR, or fuzzing parser frontends.
- **Prerequisites:** Pair with `property-based-testing` (Hypothesis) and `atheris` (Python fuzzing) for parser robustness.
- **Reference:** See [references/ir-invariants.md](references/ir-invariants.md) and [references/evaluation-scenarios.md](references/evaluation-scenarios.md).

## Step-by-Step Workflow

1. **Pin grammar versions:** Record exact Tree-sitter runtime and language grammar versions; verify deterministic CST output across Windows and Linux.
2. **Preserve full source provenance:** Attach `(file_path, start_byte, end_byte, start_line, start_col, end_line, end_col)` and content SHA-256 to every IR node.
3. **Explicitly lower syntax errors & unsupported nodes:** Convert `ERROR` / `MISSING` CST nodes and unhandled language constructs into explicit `UnparsedSpan` / `UnsupportedNode` IR records—never drop them silently.
4. **Normalize deterministically:** Canonicalize control constructs (branches, loops, calls, assignments, exceptions, decorators, async/await) while preserving evaluation order and short-circuit semantics.
5. **Fuzz and property-test the normalizer:** Run Hypothesis structured AST generators and Atheris byte-level fuzzing to guarantee zero unhandled exceptions, infinite recursion, or memory blowups on malformed inputs.

## Expected Inputs and Outputs

- **Inputs:** Source file bytes, language identifier, grammar configuration.
- **Outputs:** Normalized AST IR module, parse-coverage metrics (`parsed_nodes`, `error_nodes`, `unsupported_nodes`), deterministic node IDs.

## Acceptance Criteria

- Byte-identical normalized IR across repeated runs and OS platforms.
- Zero silent drops: `100%` of Tree-sitter `ERROR`/`MISSING` nodes and unsupported node types are counted in parsed-source coverage denominators.
- Parser survives malformed/deeply nested/non-UTF-8 inputs with bounded stack and memory.

## Failure-Handling Procedure

- **Syntax error or encoding error:** Emit structured `ParseDiagnostic`, preserve partial AST where valid, and mark affected symbols `PARTIAL_PARSE` in coverage ledger.
- **Recursion depth / timeout limit hit:** Abort file cleanly, record `UNSUPPORTED_RESOURCE_LIMIT`, and continue remaining repository files.

## Security Constraints

- Enforce strict file-size, nesting-depth, and timeout caps on untrusted repositories; never evaluate source macros/code during parsing.

## Verification Procedure

1. Run unit tests on valid, syntax-broken, and adversarial inputs (deep nesting, null bytes, mixed encodings).
2. Verify `parsed_bytes + unparsed_bytes == total_source_bytes` accounting invariant.
3. Run Hypothesis/Atheris smoke fuzzing from `tests/`.
