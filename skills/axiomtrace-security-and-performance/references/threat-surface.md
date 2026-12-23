# AXIOMTRACE Hostile-Target Threat Surface

1. **Filesystem & Symlink Traversal:** Crafted repo symlink pointing to `/etc/passwd` or `~/.ssh` -> MUST verify `resolved.is_relative_to(repo_root)` before reading.
2. **Argument Injection in Git/Tools:** Filenames starting with `--` passed to `git` or external scanners -> MUST separate flags with `--`.
3. **Parser / Graph DoS:** Deeply nested ASTs, gigantic generated bundles, combinatorial call explosion -> MUST enforce per-file size, depth, and node/edge caps.
4. **Untrusted Repo Execution:** `.git/hooks`, `setup.py`, `conftest.py`, `Makefile` -> NEVER execute target code or hooks during static/symbolic analysis.
5. **Prompt Injection:** Malicious instructions hidden in comments/strings/PR bodies -> MUST fence as passive data and verify all findings deterministically.
