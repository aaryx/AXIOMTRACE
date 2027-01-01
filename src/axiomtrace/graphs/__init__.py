"""Provider-independent program graph models, providers, serialization, and validation."""

from axiomtrace.graphs.models import (
    EdgeCertainty,
    GraphEdge,
    GraphEdgeKind,
    GraphMetadata,
    GraphNode,
    GraphNodeKind,
    ProgramGraphDocument,
    TraversalResult,
)
from axiomtrace.graphs.provider import ProgramGraphProvider
from axiomtrace.graphs.rustworkx_provider import RustworkxProgramGraphProvider
from axiomtrace.graphs.serialization import compute_graph_hash, graph_from_json, graph_to_json
from axiomtrace.graphs.trailmark_adapter import (
    TrailmarkCompatibilityReport,
    probe_trailmark_adapter,
)
from axiomtrace.graphs.validation import validate_program_graph

__all__ = [
    "EdgeCertainty",
    "GraphEdge",
    "GraphEdgeKind",
    "GraphMetadata",
    "GraphNode",
    "GraphNodeKind",
    "ProgramGraphDocument",
    "ProgramGraphProvider",
    "RustworkxProgramGraphProvider",
    "TrailmarkCompatibilityReport",
    "TraversalResult",
    "compute_graph_hash",
    "graph_from_json",
    "graph_to_json",
    "probe_trailmark_adapter",
    "validate_program_graph",
]
