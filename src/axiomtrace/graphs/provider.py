"""Provider-independent ProgramGraphProvider protocol (ADR-0002)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, runtime_checkable

from axiomtrace.graphs.models import (
    GraphEdgeKind,
    GraphNode,
    ProgramGraphDocument,
    TraversalResult,
)
from axiomtrace.ir.nodes import IRDocument
from axiomtrace.symbols.call_resolver import CallResolutionResult
from axiomtrace.symbols.import_resolver import ImportResolutionResult
from axiomtrace.symbols.models import RepositorySymbolTable


@runtime_checkable
class ProgramGraphProvider(Protocol):
    """Abstract interface decoupling graph construction & queries from concrete backends."""

    @property
    def provider_name(self) -> str:
        """Unique identifier of the graph provider implementation."""

    def build_graph(
        self,
        ir_document: IRDocument,
        symbol_table: RepositorySymbolTable,
        import_result: ImportResolutionResult,
        call_result: CallResolutionResult,
    ) -> ProgramGraphDocument:
        """Construct a validated ProgramGraphDocument from Mission 02/03 analysis outputs."""

    def callers_of(
        self,
        graph: ProgramGraphDocument,
        node_id: str,
        *,
        edge_kinds: Iterable[GraphEdgeKind] | None = None,
    ) -> tuple[GraphNode, ...]:
        """Return immediate incoming neighbor nodes (optionally filtered by edge kind)."""

    def callees_of(
        self,
        graph: ProgramGraphDocument,
        node_id: str,
        *,
        edge_kinds: Iterable[GraphEdgeKind] | None = None,
    ) -> tuple[GraphNode, ...]:
        """Return immediate outgoing neighbor nodes (optionally filtered by edge kind)."""

    def reachable_from(
        self,
        graph: ProgramGraphDocument,
        start_node_id: str,
        *,
        max_depth: int = 8,
        max_nodes: int = 500,
        edge_kinds: Iterable[GraphEdgeKind] | None = None,
    ) -> TraversalResult:
        """Perform cycle-safe bounded forward reachability from start_node_id."""

    def reverse_reachable_from(
        self,
        graph: ProgramGraphDocument,
        target_node_id: str,
        *,
        max_depth: int = 8,
        max_nodes: int = 500,
        edge_kinds: Iterable[GraphEdgeKind] | None = None,
    ) -> TraversalResult:
        """Perform cycle-safe bounded reverse reachability toward target_node_id."""

    def paths_between(
        self,
        graph: ProgramGraphDocument,
        source_id: str,
        target_id: str,
        *,
        max_depth: int = 6,
        max_paths: int = 32,
    ) -> tuple[tuple[str, ...], ...]:
        """Return bounded simple paths between two node IDs without infinite cycle loops."""
