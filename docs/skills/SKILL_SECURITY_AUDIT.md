# AXIOMTRACE Skills Security Audit

**Audit Date:** 2026-12-23  
**Scope:** Central personal library (`D:\Project\Skills`), all 6 upstream GitHub repositories in isolated staging, and all 90 active project-local skills in `D:\Project\AXIOMTRACE\skills\`.

## 1. Security Methodology & Controls Applied

1. **Zero Auto-Execution:** No script, hook, or workflow file from any third-party skill was executed during audit or import.
2. **Isolated Staging:** All upstream repositories were cloned (`--depth 1`) into `scratch\staging\` outside `D:\Project\AXIOMTRACE`, scanned, and selectively promoted only after review.
3. **Static Pattern Scan:** Every `.md`, `.py`, `.sh`, `.ps1`, `.js`, `.ts`, `.json`, `.yaml`, `.yml`, `.txt`, and `.toml` file was scanned for:
   - `curl | sh` / `Invoke-Expression` / base64 decode-and-execute
   - Destructive filesystem commands (`rm -rf /`, `rm -rf ~`)
   - Hardcoded secrets/tokens (`sk-`, `ghp_`, `gho_`, `AKIA...`) or credential file access (`~/.ssh`, `.aws/credentials`)
   - Prompt-injection directives (`ignore previous instructions`, `exfiltrate`)
   - Privilege escalation (`sudo`, `chmod +s`, `RunAsAdministrator`)
   - Unsafe network uploads (`curl -d`, `requests.post`, `Invoke-WebRequest -Method Post`)
4. **Symlink & Traversal Prevention:** Verified zero symlinks and zero Windows directory junctions exist across all staged and imported files (`tools/skills/verify_skills.py` enforces this continuously).
5. **Cryptographic Pinning:** Every imported skill's upstream Git commit SHA and per-file SHA-256 manifest is recorded in `skills.lock.json`.

## 2. Static Scan Findings & Triage Summary

| Source / Skill | Pattern Matched | Count | Triage Verdict | Evidence / Reason |
| :--- | :--- | ---: | :--- | :--- |
| `D:\Project\Skills\awesome-design-md` | `curl ... \| sh` | 2 | **Benign (Not Imported)** | Reference docs quoting Ollama/OpenCode install commands |
| `D:\Project\Skills\Claude-Desktop-BugHunter` | 65 `.zip` exploit/bounty bundles (incl. `hunt-captcha-bypass.zip`) | — | **REJECTED** | Packaged binary zips, non-SKILL format, CAPTCHA-bypass conflicts with safety rules |
| `trailofbits/modern-python` | `hooks/setup-shims.sh` (`SessionStart` hook) | 14 hook files | **MITIGATED (Hooks Excluded)** | Hook replaced `python`/`pip` via PATH shims; excluded `hooks/`, imported `SKILL.md` + `references/` only |
| `trailofbits/modern-python` | `curl \| sh`, `iex`, `rm -rf ~` in `references/` | 4 | **Benign Documentation** | Official `uv`/`prek` install & cache cleanup instructions in markdown docs |
| `trailofbits/fp-check` | `hooks/hooks.json` (`Stop`/`SubagentStop`) | 1 | **MITIGATED (Hooks Excluded)** | Claude-specific prompt hook excluded; core `SKILL.md` + `references/` imported |
| `trailofbits/sharp-edges` | `bypass security`, `rm -rf /` | 7 | **Benign Defensive Examples** | Anti-pattern examples in `references/case-studies.md` & checklist |
| `trailofbits/atheris` | `rm -rf /var/lib/apt/lists/*` | 2 | **Benign Dockerfile Snippet** | Standard `apt-get` cleanup inside example container recipe |
| `trailofbits/agentic-actions-auditor` | `github_token`, `sudo` | 22 | **Benign Audit Rules** | Documents workflow risks (`drop-sudo`, `GITHUB_TOKEN` permissions) |
| `anthropics/skill-creator` | `ANTHROPIC_API_KEY` | 1 | **Benign Comment** | `improve_description.py:6` explicitly states *"no separate ANTHROPIC_API_KEY needed"* |
| `awesome-copilot/security-review` | `id_rsa`, `AWS_SECRET`, `AKIAIOSFODNN7EXAMPLE` | 4 | **Benign Detection Patterns** | Pattern-matching reference tables (`secret-patterns.md`) for finding leaked keys |
| `awesome-copilot/github-actions-hardening` | `GITHUB_TOKEN` | 8 | **Benign Hardening Docs** | Least-privilege `permissions:` recipes |
| `awesome-copilot/agent-governance` | `sudo` | 1 | **Benign Regex** | Detection regex for flagging privilege escalation in agent code |

## 3. Security Outcome

- **Total security issues blocking approved skills:** **0**
- **Unreviewed hooks/shims activated:** **0** (`fp-check/hooks` and `modern-python/hooks` omitted at import)
- **Symlinks / junctions in active workspace:** **0** (verified by `verify_skills.py`)
- **Integrity baseline:** Locked via SHA-256 manifests for all 90 skills in `skills.lock.json`.
