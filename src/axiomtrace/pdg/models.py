"""Typed schemas for Program Dependence Graphs combining CFG, DFG, and Interproc edges."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from axiomtrace.core.diagnostics import Diagnostic
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.models import EvidenceProvenance


class PDGNodeKind(StrEnum):
    """Canonical node categories inside a repository Program Dependence Graph."""

    ENTRY = "ENTRY"
    EXIT = "EXIT"
    PARAMETER = "PARAMETER"
    STATEMENT = "STATEMENT"
    CONTROL_PREDICATE = "CONTROL_PREDICATE"
    LOOP_HEADER = "LOOP_HEADER"
    EXCEPTION_HANDLER = "EXCEPTION_HANDLER"
    CALL_SITE = "CALL_SITE"
    UNRESOLVED_BOUNDARY = "UNRESOLVED_BOUNDARY"


class PDGEdgeKind(StrEnum):
    """Explicit dependency semantics without hiding uncertainty."""

    CONTROL_DEPENDENCY = "CONTROL_DEPENDENCY"
    DATA_DEPENDENCY = "DATA_DEPENDENCY"
    POSSIBLE_DEPENDENCY = "POSSIBLE_DEPENDENCY"
    CALL_DEPENDENCY = "CALL_DEPENDENCY"
    RETURN_DEPENDENCY = "RETURN_DEPENDENCY"
    UNKNOWN_DEPENDENCY = "UNKNOWN_DEPENDENCY"


class PDGNode(BaseModel):
    """Single statement, predicate, parameter, entry/exit, or unresolved boundary node."""

    model_config = ConfigDict(frozen=True)

    node_id: str
    kind: PDGNodeKind
    label: str
    file_id: str
    relative_path: str
    function_symbol_id: str | None = None
    function_qualified_name: str
    cfg_id: str | None = None
    cfg_block_id: str | None = None
    statement_id: str | None = None
    ir_node_id: str | None = None
    symbol_id: str | None = None
    span: SourceSpan | None = None
    defined_names: tuple[str, ...] = ()
    used_names: tuple[str, ...] = ()
    call_ir_node_ids: tuple[str, ...] = ()
    evidence: EvidenceProvenance | None = None


class PDGEdge(BaseModel):
    """Directed dependence edge with explicit certainty and provenance."""

    model_config = ConfigDict(frozen=True)

    edge_id: str
    kind: PDGEdgeKind
    source_node_id: str
    target_node_id: str
    variable_name: str | None = None
    certainty: str = "DEFINITE"
    reason: str = ""
    is_fabricated: bool = False
    evidence: EvidenceProvenance | None = None


class ProcedureDominanceSummary(BaseModel):
    """Dominator and synthetic-exit post-dominator metadata per procedure."""

    model_config = ConfigDict(frozen=True)

    cfg_id: str
    qualified_name: str
    reachable_blocks_count: int
    unreachable_blocks_count: int
    used_synthetic_exit: bool = True
    had_non_terminating_nodes: bool = False
    non_terminating_block_ids: tuple[str, ...] = ()
    immediate_dominators: dict[str, str | None]
    immediate_post_dominators: dict[str, str | None]


class ProgramDependenceGraph(BaseModel):
    """Complete deterministic repository Program Dependence Graph."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "axiomtrace.pdg.v1"
    repo_id: str
    snapshot_id: str
    content_hash: str = ""
    nodes: tuple[PDGNode, ...] = ()
    edges: tuple[PDGEdge, ...] = ()
    procedure_dominance: tuple[ProcedureDominanceSummary, ...] = ()
    completeness: str = "COMPLETE"
    diagnostics: tuple[Diagnostic, ...] = ()
