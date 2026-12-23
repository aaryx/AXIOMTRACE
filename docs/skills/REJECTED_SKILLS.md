# Duplicate, Deferred, and Rejected Skills Report

Documents every discovered skill from `D:\Project\Skills` and upstream GitHub sources that was **not** imported into AXIOMTRACE, with explicit technical, licensing, compatibility, or deduplication reasons.

## 1. Central Personal Library (`D:\Project\Skills`)

| Entry | Count | Reason for Non-Import / Rejection |
| :--- | ---: | :--- |
| Frontend, UI, Animation, Design, Slides (`animate`, `animate-expo`, `animation-performance`, `animation-vocabulary`, `apple-design`, `ask-sonner`, `awesome-design-md`, `banner-design`, `brand`, `break-ui`, `choreograph`, `design`, `design-system`, `emil-design-eng`, `find-animation-opportunities`, `gestures`, `impeccable`, `improve-animations`, `mobile-native`, `pick-ui-library`, `prototype`, `remove-animations`, `review-animations`, `slides`, `taste-skill`, `ui-styling`, `ui-ux-pro-max`, `unslop`) | 28 | Irrelevant to AXIOMTRACE's backend program-analysis and formal verification core; retained read-only in `D:\Project\Skills` per global UI rule |
| `playwright-cli`, `write-swift` | 2 | Out of scope (browser UI testing & Swift language) |
| `unslop-writing` | 1 | Superseded for AXIOMTRACE engineering/architecture docs by `awesome-copilot/documentation-writer` (Diátaxis framework); remains available in `D:\Project\Skills` |
| `Claude-Desktop-BugHunter` (65 `.zip` archives) | 1 dir (65 zips) | **REJECTED** — Not `SKILL.md` Open Standard format; offensive bug-bounty bundles including `hunt-captcha-bypass.zip` conflict with safety rules |

## 2. Upstream Source Exclusions & Deduplication

| Source | Skill / Plugin | Reason |
| :--- | :--- | :--- |
| `openai/skills` | Entire repository | **DEPRECATED UPSTREAM** — `README.md` directs users to `openai/plugins` |
| `openai/plugins` | `codex-security` (20 skills) | **REJECTED (License)** — `.codex-plugin/plugin.json` specifies `"license": "Proprietary"` |
| `trailofbits/skills` | `insecure-defaults` | **REJECTED (Format)** — Uses Claude Code slash-command `commands/audit.md` rather than Agent Skills `SKILL.md` |
| `trailofbits/skills` | `code-improver` (`code-improver`, `pr-improver`, `skill-improver`) | **REJECTED (Compatibility)** — Hard-depends on Claude Code JS `Workflow` engine (`../../workflows/improve.js`) |
| `trailofbits/skills` | `rust-review` | **DEFERRED (Conditional)** — AXIOMTRACE core is Python; defer unless Rust components are authored |
| `trailofbits/skills` | `trailmark/{crypto-protocol-diagram, mermaid-to-proverif, genotoxic, vector-forge, taint-trace}` | **REJECTED (Scope)** — Cryptographic protocol modeling (ProVerif), Solidity/Foundry mutation (`genotoxic`), crypto vectors (`vector-forge`), and PHP/Psalm/Joern taint repair (`taint-trace`) are outside core scope |
| `trailofbits/skills` | `testing-handbook-skills/{address-sanitizer, aflpp, cargo-fuzz, constant-time-testing, harness-writing, libafl, libfuzzer, ossfuzz, ruzzy, testing-handbook-generator, wycheproof}` | **REJECTED (Scope)** — C/C++/Rust/Ruby/crypto fuzzing and handbook generator; kept `atheris`, `coverage-analysis`, `fuzzing-dictionary`, `fuzzing-obstacles` for Python parser fuzzing |
| `trailofbits/skills` | `fp-check/hooks`, `modern-python/hooks` | **REJECTED (Security)** — Unreviewed lifecycle hooks and PATH shell shims excluded during import |
| `obra/superpowers` | `using-superpowers` | **REJECTED (Governance Conflict)** — Session-start mandatory pre-response override conflicts with `AGENTS.md` progressive disclosure & deterministic routing |
| `obra/superpowers` | `writing-skills` | **REJECTED (Duplicate + Broken Link)** — Superseded by official `anthropics/skills/skill-creator` (`Apache-2.0` with eval suite); `writing-skills` also references excluded `../using-superpowers/references/gemini-tools.md` |
| `github/awesome-copilot` | `codeql` | **DUPLICATE AVOIDED** — Selected `trailofbits/static-analysis/codeql` (deeper DB quality checks + `sarif-parsing` integration) |
| `github/awesome-copilot` | `create-implementation-plan` | **DUPLICATE AVOIDED** — Selected `obra/superpowers/writing-plans` (stronger TDD & verification alignment) |
| `github/awesome-copilot` | `review-and-refactor` | **DUPLICATE AVOIDED** — Selected `obra/superpowers/requesting-code-review` + `receiving-code-review` |
| `github/awesome-copilot` | `ruff-recursive-fix` | **DUPLICATE AVOIDED** — Subsumed by `trailofbits/modern-python` (`uv` + `ruff` + `ty`/`mypy`) |
| `github/awesome-copilot` | `pytest-coverage` | **REJECTED (Philosophy Conflict)** — Pushes 100% blind line coverage, conflicting with AXIOMTRACE's semantic obligation coverage (`quality-playbook` + `test-gap-audit` selected instead) |
| `github/awesome-copilot` | `bug-reproduction-brief` | **DUPLICATE AVOIDED** — Subsumed by `obra/superpowers/systematic-debugging` + `trailofbits/patching-bugs` |
| `github/awesome-copilot` | `api-breaking-change-detector` | **REJECTED (Scope)** — C# Web API / TypeScript DTO checker; irrelevant to AXIOMTRACE |
| `github/awesome-copilot` | `build-evidence-map`, `context-map`, `eval-driven-dev`, `skill-distribution-audit`, `verify-agent-action`, `git-commit` | **NOT IMPORTED (Overlap / Scope)** — Replaced by AXIOMTRACE-native provenance/slicing/eval skills, `tools/skills/verify_skills.py`, and `finishing-a-development-branch` |
