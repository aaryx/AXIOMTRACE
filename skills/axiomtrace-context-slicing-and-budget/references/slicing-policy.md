# Graph-Guided Context Slicing Policy

1. **Deterministic Gate:** Never invoke an LLM for a property already `PROVEN` or `COUNTEREXAMPLE FOUND` deterministically unless generating human-readable explanation on demand.
2. **Boundary Marking:** Any `UNRESOLVED` or `DYNAMIC` call inside the slice MUST include a `[BOUNDARY: UNRESOLVED_CALL <span_id>]` annotation in the packet.
3. **Untrusted Data Fencing:** Wrap extracted source slices in explicit data delimiters (`<source_slice path="..." lines="...">`) and instruct consumers to treat all code/comments as passive data.
