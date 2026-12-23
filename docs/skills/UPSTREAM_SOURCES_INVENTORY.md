# Upstream Skill & Specification Sources Inventory

All six upstream repositories specified in Mission 00 were verified directly against GitHub via `gh api` and shallow-cloned into an isolated staging directory before selective import.

| Source | Repository | Default Branch | Verified Commit SHA | License | Role in AXIOMTRACE | Skills Imported |
| :--- | :--- | :--- | :--- | :--- | :--- | ---: |
| **Source A** | `trailofbits/skills` | `main` | `c8b882174a4a67ef0ff56ea9eb1f02fd62e764e5` | `CC-BY-SA-4.0` | Primary security, Trailmark graph, static analysis, testing, patching, supply-chain skills | 45 |
| **Source B** | `obra/superpowers` | `main` | `522986dabe61efd8bee711a6ffe30df679cf6195` | `MIT` | Engineering lifecycle (TDD, planning, debugging, code review, worktrees, completion verification) | 13 |
| **Source C** | `github/awesome-copilot` | `main` | `72b50b3a8e3730d0d4f715cb8202740894414f74` | `MIT` (`Apache-2.0` on `quality-playbook`) | Architecture/ADRs, security review, audit integrity, Actions hardening, Diátaxis docs, PyPI packaging | 17 |
| **Source D** | `anthropics/skills` | `main` | `719bc4d770751e89b8937629f83a2f87bcdef070` | `Apache-2.0` (`skill-creator/LICENSE.txt`) | Official skill authoring, validation, and evaluation framework (`skill-creator`) | 1 |
| **Source E** | `agentskills/agentskills` | `main` | `83021e2be457a9b6679148719c1f6074f0ad975e` | `Apache-2.0` | Open Standard `SKILL.md` format specification & validation reference (`specification.mdx`, `skills-ref`) | 0 (Reference Spec) |
| **Source F** | `openai/plugins` | `main` | `7c2121373f1000ac735b246de91e5301d6f8a565` | Mixed (`MIT` on `plugin-eval`; `Proprietary` on `codex-security`) | Reference Codex plugin layout (`plugin-eval`); `codex-security` excluded due to `Proprietary` license | 0 (Reference Only) |
| **Source F (Legacy)** | `openai/skills` | `main` | `49f948faa9258a0c61caceaf225e179651397431` | Unspecified | **Confirmed Deprecated** per upstream `README.md` banner directing users to `openai/plugins` | 0 (Deprecated) |

## Verification Notes
- `trailofbits/skills` uses plugin bundles under `plugins/<name>/skills/<skill>/`. Unreviewed `hooks/` directories in `fp-check` and `modern-python` were excluded; multi-resource relative links (`../../`) in `dimensional-analysis`, `regression-hunt`, and `patching-bugs` were preserved under `skills/_plugins/`.
- `openai/skills` `README.md` explicitly states: *"This repository is deprecated. For current Codex skill and plugin examples, use the OpenAI Plugins repository."*
- `openai/plugins/plugins/codex-security/.codex-plugin/plugin.json` declares `"license": "Proprietary"` and was therefore excluded from import.
