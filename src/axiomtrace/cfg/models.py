"""Typed schemas for intraprocedural Python Control Flow Graphs."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from axiomtrace.core.diagnostics import Diagnostic
from axiomtrace.ir.nodes import IRNodeKind
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.models import EvidenceProvenance


class CFGBlockKind(StrEnum):
    """Supported CFG basic-block and control-node categories."""

    ENTRY = "ENTRY"
    EXIT = "EXIT"
    BASIC_BLOCK = "BASIC_BLOCK"
    CONDITIONAL = "CONDITIONAL"
    LOOP_HEADER = "LOOP_HEADER"
    MERGE = "MERGE"
    ABRUPT_EXIT = "ABRUPT_EXIT"
    UNSUPPORTED = "UNSUPPORTED"


class CFGEdgeKind(StrEnum):
    """Control-flow edge semantics preserving abrupt and exceptional transitions."""

    NORMAL = "NORMAL"
    TRUE_BRANCH = "TRUE_BRANCH"
    FALSE_BRANCH = "FALSE_BRANCH"
    LOOP_BACK = "LOOP_BACK"
    BREAK = "BREAK"
    CONTINUE = "CONTINUE"
    RETURN = "RETURN"
    EXCEPTION = "EXCEPTION"
    UNKNOWN = "UNKNOWN"


class CFGStatement(BaseModel):
    """Single statement or sub-expression anchored inside a CFG block."""

    model_config = ConfigDict(frozen=True)

    statement_id: str
    ir_node_id: str
    kind: IRNodeKind
    cst_type: str
    span: SourceSpan
    defined_names: tuple[str, ...] = ()
    used_names: tuple[str, ...] = ()
    referenced_symbol_ids: tuple[str, ...] = ()
    call_ir_node_ids: tuple[str, ...] = ()


class CFGBlock(BaseModel):
    """CFG node holding ordered statements and conservative reachability status."""

    model_config = ConfigDict(frozen=True)

    block_id: str
    kind: CFGBlockKind
    label: str
    file_id: str
    relative_path: str
    span: SourceSpan | None = None
    statements: tuple[CFGStatement, ...] = ()
    is_reachable_from_entry: bool = True
    unsupported_reason: str | None = None
    evidence: EvidenceProvenance | None = None


class CFGEdge(BaseModel):
    """Directed control-flow edge; reachability never implies runtime feasibility."""

    model_config = ConfigDict(frozen=True)

    edge_id: str
    kind: CFGEdgeKind
    source_block_id: str
    target_block_id: str
    label: str = ""
    is_feasible_assumed: bool = False
    evidence: EvidenceProvenance | None = None


class FunctionCFG(BaseModel):
    """Complete intraprocedural Control Flow Graph for a callable or module body."""

    model_config = ConfigDict(frozen=True)

    cfg_id: str
    function_symbol_id: str | None = None
    function_name: str
    qualified_name: str
    file_id: str
    relative_path: str
    ir_node_id: str
    entry_block_id: str
    exit_block_id: str
    blocks: tuple[CFGBlock, ...] = ()
    edges: tuple[CFGEdge, ...] = ()
    completeness: str
    unsupported_constructs: tuple[str, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()


class RepositoryCFGSet(BaseModel):
    """Top-level serializable collection of FunctionCFGs for a repository snapshot."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = Field(default="1.0.0")
    repo_id: str
    snapshot_id: str
    function_cfgs: tuple[FunctionCFG, ...] = ()
    completeness: str
    content_hash: str | None = None
