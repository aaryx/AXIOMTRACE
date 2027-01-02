"""Structural validation invariants for FunctionDFG and RepositoryDFGSet."""

from __future__ import annotations

from axiomtrace.dfg.models import FunctionDFG, RepositoryDFGSet


def validate_function_dfg(dfg: FunctionDFG) -> list[str]:
    """Validate unique IDs, valid edge endpoints, and convergence/completeness consistency."""
    errors: list[str] = []
    def_map = {d.def_id: d for d in dfg.definitions}
    use_map = {u.use_id: u for u in dfg.uses}

    if len(def_map) != len(dfg.definitions):
        errors.append(f"[{dfg.qualified_name}] Duplicate def_id detected")
    if len(use_map) != len(dfg.uses):
        errors.append(f"[{dfg.qualified_name}] Duplicate use_id detected")

    seen_edges: set[str] = set()
    for e in dfg.edges:
        if e.edge_id in seen_edges:
            errors.append(f"[{dfg.qualified_name}] Duplicate edge_id={e.edge_id}")
        seen_edges.add(e.edge_id)
        if e.source_def_id not in def_map:
            errors.append(f"[{dfg.qualified_name}] Edge {e.edge_id} missing def={e.source_def_id}")
        if e.target_use_id not in use_map:
            errors.append(f"[{dfg.qualified_name}] Edge {e.edge_id} missing use={e.target_use_id}")

    seen_effects: set[str] = set()
    for ef in dfg.unknown_effects:
        if ef.effect_id in seen_effects:
            errors.append(f"[{dfg.qualified_name}] Duplicate effect_id={ef.effect_id}")
        seen_effects.add(ef.effect_id)

    for u in dfg.uses:
        for did in u.reaching_def_ids:
            if did not in def_map:
                errors.append(f"[{dfg.qualified_name}] Use {u.use_id} references unknown def={did}")

    if not dfg.converged and dfg.completeness == "COMPLETE":
        errors.append(
            f"[{dfg.qualified_name}] Non-converged worklist DFG cannot be marked COMPLETE"
        )

    return errors


def validate_dfg_set(dfg_set: RepositoryDFGSet) -> list[str]:
    """Validate every FunctionDFG and unique dfg_ids across the repository."""
    errors: list[str] = []
    seen_dfgs: set[str] = set()
    for dfg in dfg_set.function_dfgs:
        if dfg.dfg_id in seen_dfgs:
            errors.append(f"Duplicate dfg_id={dfg.dfg_id}")
        seen_dfgs.add(dfg.dfg_id)
        errors.extend(validate_function_dfg(dfg))
    return errors
