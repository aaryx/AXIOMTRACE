# Agent Client Compatibility Report

## 1. Active Client Discovery Mechanism

- **Active Environment:** Google Antigravity on Windows 11 (`PowerShell 5.1.26100.10248`, `Python 3.14.3`, `Git 2.53.0.windows.3`, `gh 2.100.0`).
- **Native Antigravity Discovery:** `.agents/skills.json` registers four directory entries using workspace-relative paths:
  1. `skills` (excluding `_plugins`)
  2. `skills/_plugins/dimensional-analysis/skills`
  3. `skills/_plugins/regression-hunt/skills`
  4. `skills/_plugins/patching-bugs/skills`
- **Benefit:** Zero duplicate skill directories on disk and zero Windows symlinks/junctions needed, while preserving every `../../` cross-resource link inside bundled Trail of Bits plugins (`dimensional-analysis`, `regression-hunt`, `patching-bugs`).

## 2. Multi-Client Portability Matrix

| Client | Discovery Path | Compatibility Status | Synchronization Method |
| :--- | :--- | :--- | :--- |
| **Google Antigravity** | `.agents/skills.json` -> `skills/` | **VERIFIED (Native)** | Zero-copy native manifest |
| **Codex / OpenCode / Gemini CLI** | `.agents/skills/` | **COMPATIBLE (On-Demand)** | `python tools/skills/sync_skills.py --target agents --apply` (gitignored mirror) |
| **Claude Code** | `.claude/skills/` | **COMPATIBLE (On-Demand)** | `python tools/skills/sync_skills.py --target claude --apply` (gitignored mirror) |
| **GitHub Copilot** | `.github/skills/` | **COMPATIBLE (On-Demand)** | `python tools/skills/sync_skills.py --target github --apply` (gitignored mirror) |

> **Note for On-Demand Mirrors:** Skills inside `skills/_plugins/*` (`dimensional-analysis`, `regression-hunt`, `patching-bugs`) rely on `../../` plugin-level directories (`scripts/`, `references/`, `schemas/`, `agents/`). Antigravity's `.agents/skills.json` preserves these links natively; flat-directory mirrors in `.claude/skills/` or `.github/skills/` copy each skill directory cleanly, so external plugin-root `../../` scripts should be invoked from `skills/_plugins/<plugin>/` if a flat mirror is used.

## 3. Known Upstream Metadata & Host Warnings (5 Skills)

`tools/skills/verify_skills.py` validated all **90/90** skills with **0 errors** and **5 compatibility warnings** for upstream non-core frontmatter keys (accepted in default mode, flagged under `--strict-extensions`):

| Skill | Extension Key | Origin | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `atheris` | `type: fuzzer` | Trail of Bits | Ignored gracefully by Open Standard parsers; no runtime error |
| `coverage-analysis` | `type` | Trail of Bits | Ignored gracefully by Open Standard parsers; no runtime error |
| `fuzzing-dictionary` | `type` | Trail of Bits | Ignored gracefully by Open Standard parsers; no runtime error |
| `fuzzing-obstacles` | `type` | Trail of Bits | Ignored gracefully by Open Standard parsers; no runtime error |
| `property-based-testing` | `effort: low` | Trail of Bits | Claude/Codex hint only; ignored gracefully by Antigravity |

## 4. Host-Specific Features Excluded or Adapted

- **Unreviewed Lifecycle Hooks (`fp-check/hooks`, `modern-python/hooks`):** Excluded for security; `fp-check` gate checklists and `modern-python` `uv`/`ruff`/`ty` guidelines remain fully usable via `SKILL.md` + `references/`.
- **Claude JS `Workflow` Runner (`code-improver`, optional in `semgrep-rule-variant-creator`):** `code-improver` hard-requires `workflows/improve.js` (Claude `Workflow` tool) and was rejected. `semgrep-rule-variant-creator` remains usable manually via its `references/` guides.
- **Bash Scripts in Imported Skills on Windows:** Several Trail of Bits / Superpowers helper `.sh` scripts assume POSIX `bash`; on Windows, run Python helpers directly (`python ...`) or use Git Bash / WSL2 / Linux CI when invoking POSIX shell scripts.
- **Subagent Delegation Skills (`subagent-driven-development`, `dispatching-parallel-agents`):** Compatible with Antigravity's native `invoke_subagent` tool when explicit user delegation is authorized.
