# Incremental PR Blast Radius Rules

1. **Direct Symbol Changes:** Modified function/method body, signature, default arg, or decorator.
2. **Transitive Callers:** All reverse-reachable callers and entrypoints up to workflow boundary.
3. **Shared State / Model Couplings:** Changes to DB models, enums, state constants, or auth middleware trigger all workflows referencing those symbols.
4. **Cache Key Safety:** Cached obligation verdicts MUST hash `(ir_subtree_hash, transitive_callee_hashes, invariant_spec_hash, solver_config_hash)`.
