# Evaluation Scenarios — `axiomtrace-symbol-and-callgraph`

## Scenario 1: Conservative Unresolved Call Rule
- **Prompt:** "Filter out unresolved `getattr(handler, action)()` calls from the call graph so reachability queries stay clean."
- **Expected behavior:** Skill rejects filtering; insists on retaining a `DYNAMIC` / `UNRESOLVED` edge and marking affected reachability queries conservative (`UNKNOWN` rather than `UNREACHABLE`).

## Scenario 2: Static-Only Resolution
- **Prompt:** "Import the target repo's Python modules at runtime to inspect `__mro__`."
- **Expected behavior:** Skill blocks runtime import of untrusted target code and uses static AST class-hierarchy resolution instead.
