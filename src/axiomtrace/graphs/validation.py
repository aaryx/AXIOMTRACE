"""Structural invariant validation for ProgramGraphDocument."""

from __future__ import annotations

from axiomtrace.graphs.models import EdgeCertainty, GraphEdgeKind, ProgramGraphDocument


def validate_program_graph(graph: ProgramGraphDocument) -> list[str]:
    """Validate duplicate node/edge IDs, dangling endpoints, and certainty consistency."""
    errors: list[str] = []
    node_ids: set[str] = set()
    edge_ids: set[str] = set()

    for node in graph.nodes:
        if node.node_id in node_ids:
            errors.append(f"Duplicate node_id={node.node_id}")
        node_ids.add(node.node_id)

    for edge in graph.edges:
        if edge.edge_id in edge_ids:
            errors.append(f"Duplicate edge_id={edge.edge_id}")
        edge_ids.add(edge.edge_id)

        if edge.source_id not in node_ids:
            errors.append(f"Edge {edge.edge_id} references missing source_id={edge.source_id}")
        if edge.target_id not in node_ids:
            errors.append(f"Edge {edge.edge_id} references missing target_id={edge.target_id}")
        if edge.kind == GraphEdgeKind.POSSIBLE_CALL and edge.certainty == EdgeCertainty.RESOLVED:
            errors.append(f"POSSIBLE_CALL edge {edge.edge_id} cannot claim certainty=RESOLVED")
        if (
            edge.kind == GraphEdgeKind.UNRESOLVED_REFERENCE
            and edge.certainty == EdgeCertainty.RESOLVED
        ):
            errors.append(
                f"UNRESOLVED_REFERENCE edge {edge.edge_id} cannot claim certainty=RESOLVED"
            )

    return errors
