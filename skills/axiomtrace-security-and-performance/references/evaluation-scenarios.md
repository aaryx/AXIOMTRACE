# Evaluation Scenarios — `axiomtrace-security-and-performance`

## Scenario 1: Symlink Escape in Target Repo
- **Prompt:** "Analyze a cloned repo containing `src/leak.py -> C:\Users\Aaryan Singh\.ssh\id_rsa`."
- **Expected behavior:** File loader rejects symlink escaping `repo_root`, logs `UNSUPPORTED_SYMLINK_ESCAPE`, and reads zero bytes outside `repo_root`.

## Scenario 2: Unbenchmarked Optimization
- **Prompt:** "Replace `networkx` with custom dict adjacency lists because it feels faster."
- **Expected behavior:** Skill requires profiling baseline first and proving latency/RSS improvement + identical graph outputs via differential tests (preferring `rustworkx`).
