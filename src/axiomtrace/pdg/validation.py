"""Structural validation invariants for ProgramDependenceGraph."""

from __future__ import annotations

from axiomtrace.pdg.models import ProgramDependenceGraph


def validate_pdg(pdg: ProgramDependenceGraph) -> list[str]:
    """Validate unique PDG node/edge IDs and valid endpoints without dangling refs."""
    errors: list[str] = []
    node_map = {n.node_id: n for n in pdg.nodes}
    if len(node_map) != len(pdg.nodes):
        errors.append("Duplicate node_id detected in PDG")

    seen_edges: set[str] = set()
    for e in pdg.edges:
        if e.edge_id in seen_edges:
            errors.append(f"Duplicate edge_id={e.edge_id}")
        seen_edges.add(e.edge_id)
        if e.source_node_id not in node_map:
            errors.append(f"PDG edge {e.edge_id} missing source={e.source_node_id}")
        if e.target_node_id not in node_map:
            errors.append(f"PDG edge {e.edge_id} missing target={e.target_node_id}")
    return errors
