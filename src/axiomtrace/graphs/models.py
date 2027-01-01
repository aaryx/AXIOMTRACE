"""Provider-independent program graph schemas and conservative uncertainty types."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.models import EvidenceProvenance


class GraphNodeKind(StrEnum):
    """Supported structural and reference node categories in Mission 03 graphs."""

    MODULE = "MODULE"
    SCOPE = "SCOPE"
    FUNCTION = "FUNCTION"
    CLASS = "CLASS"
    SYMBOL = "SYMBOL"
    CALL_SITE = "CALL_SITE"
    UNRESOLVED_REFERENCE = "UNRESOLVED_REFERENCE"


class GraphEdgeKind(StrEnum):
    """Supported relationship edge categories in Mission 03 graphs."""

    DECLARES = "DECLARES"
    CONTAINS = "CONTAINS"
    IMPORTS = "IMPORTS"
    REFERENCES = "REFERENCES"
    CALLS = "CALLS"
    POSSIBLE_CALL = "POSSIBLE_CALL"
    UNRESOLVED_REFERENCE = "UNRESOLVED_REFERENCE"


class EdgeCertainty(StrEnum):
    """Conservative confidence taxonomy aligned with edge-taxonomy.md and ADR-0002."""

    RESOLVED = "RESOLVED"
    CANDIDATE = "CANDIDATE"
    DYNAMIC = "DYNAMIC"
    UNRESOLVED = "UNRESOLVED"
    EXTERNAL_DEPENDENCY = "EXTERNAL_DEPENDENCY"


class GraphNode(BaseModel):
    """Canonical node inside a provider-independent ProgramGraphDocument."""

    model_config = ConfigDict(frozen=True)

    node_id: str
    kind: GraphNodeKind
    name: str
    qualified_name: str
    file_id: str
    relative_path: str
    span: SourceSpan
    ir_node_id: str | None = None
    symbol_id: str | None = None
    is_external: bool = False
    is_uncertain: bool = False
    attributes: dict[str, str] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    """Directed typed relationship edge with explicit certainty and evidence provenance."""

    model_config = ConfigDict(frozen=True)

    edge_id: str
    kind: GraphEdgeKind
    source_id: str
    target_id: str
    certainty: EdgeCertainty
    rule: str
    evidence: EvidenceProvenance | None = None


class GraphMetadata(BaseModel):
    """Provider version, completeness, and unsupported/deferred capability declaration."""

    model_config = ConfigDict(frozen=True)

    provider_name: str
    provider_version: str
    schema_version: str = "1.0.0"
    completeness: str
    cfg_dfg_pdg_status: str = "NOT_IMPLEMENTED_DEFERRED_TO_MISSION_04"
    edge_certainty_counts: dict[str, int] = Field(default_factory=dict)


class TraversalResult(BaseModel):
    """Bounded traversal outcome explicitly exposing truncation and uncertainty."""

    model_config = ConfigDict(frozen=True)

    start_node_id: str
    visited_node_ids: tuple[str, ...]
    traversed_edge_ids: tuple[str, ...]
    truncated: bool
    max_depth: int = Field(ge=0)
    max_nodes: int = Field(ge=1)
    encountered_uncertain_edges: bool = False


class ProgramGraphDocument(BaseModel):
    """Serializable provider-independent repository program graph."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "1.0.0"
    repo_id: str
    snapshot_id: str
    metadata: GraphMetadata
    nodes: tuple[GraphNode, ...] = ()
    edges: tuple[GraphEdge, ...] = ()
    content_hash: str | None = None
