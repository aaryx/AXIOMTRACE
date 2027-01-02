"""Typed schemas for conservative intraprocedural Data Flow Graphs."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from axiomtrace.core.diagnostics import Diagnostic
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.symbols.models import EvidenceProvenance


class DefKind(StrEnum):
    """Variable definition site categories including entry parameters and unbound sentinel."""

    PARAMETER = "PARAMETER"
    ASSIGNMENT = "ASSIGNMENT"
    AUGMENTED_ASSIGNMENT = "AUGMENTED_ASSIGNMENT"
    FOR_TARGET = "FOR_TARGET"
    EXCEPT_BINDING = "EXCEPT_BINDING"
    IMPORT = "IMPORT"
    FUNCTION_DEF = "FUNCTION_DEF"
    CLASS_DEF = "CLASS_DEF"
    UNBOUND_SENTINEL = "UNBOUND_SENTINEL"
    CONSERVATIVE_EFFECT = "CONSERVATIVE_EFFECT"


class DataFlowEdgeKind(StrEnum):
    """Conservative dependency classification for def-use relationships."""

    DEFINITE_DEPENDENCY = "DEFINITE_DEPENDENCY"
    POSSIBLE_DEPENDENCY = "POSSIBLE_DEPENDENCY"
    UNRESOLVED_DEPENDENCY = "UNRESOLVED_DEPENDENCY"
    UNSUPPORTED_OPERATION = "UNSUPPORTED_OPERATION"


class UnknownEffectKind(StrEnum):
    """Categories of unmodeled side effects treated conservatively without strong kills."""

    ALIASING = "ALIASING"
    MUTABLE_CONTAINER = "MUTABLE_CONTAINER"
    ATTRIBUTE_MUTATION = "ATTRIBUTE_MUTATION"
    DYNAMIC_DISPATCH = "DYNAMIC_DISPATCH"
    EXTERNAL_CALL = "EXTERNAL_CALL"
    REFLECTION = "REFLECTION"
    GLOBAL_STATE = "GLOBAL_STATE"
    CLOSURE_MUTATION = "CLOSURE_MUTATION"
    UNSUPPORTED_CONSTRUCT = "UNSUPPORTED_CONSTRUCT"


class DataFlowDefinition(BaseModel):
    """Single variable definition (or UNBOUND_SENTINEL) inside a FunctionCFG."""

    model_config = ConfigDict(frozen=True)

    def_id: str
    variable_name: str
    symbol_id: str | None = None
    def_kind: DefKind
    block_id: str
    statement_id: str | None = None
    ir_node_id: str | None = None
    span: SourceSpan
    is_strong_kill_eligible: bool = True
    evidence: EvidenceProvenance | None = None


class DataFlowUse(BaseModel):
    """Single variable use site with its reaching definitions and unbound status."""

    model_config = ConfigDict(frozen=True)

    use_id: str
    variable_name: str
    symbol_id: str | None = None
    block_id: str
    statement_id: str
    ir_node_id: str
    span: SourceSpan
    reaching_def_ids: tuple[str, ...] = ()
    is_potentially_unbound: bool = False
    is_definitely_unbound: bool = False
    dependency_kind: DataFlowEdgeKind
    evidence: EvidenceProvenance | None = None


class DataFlowEdge(BaseModel):
    """Directed def-use data dependency edge."""

    model_config = ConfigDict(frozen=True)

    edge_id: str
    kind: DataFlowEdgeKind
    source_def_id: str
    target_use_id: str
    target_statement_id: str
    variable_name: str
    source_block_id: str
    target_block_id: str
    reason: str = ""
    evidence: EvidenceProvenance | None = None


class UnknownEffectRecord(BaseModel):
    """Explicit record of an aliasing, mutation, reflection, or external side effect."""

    model_config = ConfigDict(frozen=True)

    effect_id: str
    kind: UnknownEffectKind
    variable_name: str | None = None
    block_id: str
    statement_id: str | None = None
    ir_node_id: str | None = None
    span: SourceSpan | None = None
    reason: str
    evidence: EvidenceProvenance | None = None


class FunctionDFG(BaseModel):
    """Complete conservative reaching-definitions and def-use graph for one callable."""

    model_config = ConfigDict(frozen=True)

    dfg_id: str
    cfg_id: str
    function_symbol_id: str | None = None
    function_name: str
    qualified_name: str
    file_id: str
    relative_path: str
    definitions: tuple[DataFlowDefinition, ...] = ()
    uses: tuple[DataFlowUse, ...] = ()
    edges: tuple[DataFlowEdge, ...] = ()
    unknown_effects: tuple[UnknownEffectRecord, ...] = ()
    potentially_unbound_variables: tuple[str, ...] = ()
    reaching_in_by_block: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    reaching_out_by_block: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    worklist_iterations: int = 0
    max_iterations_bound: int = 0
    converged: bool = True
    completeness: str = "COMPLETE"
    diagnostics: tuple[Diagnostic, ...] = ()


class RepositoryDFGSet(BaseModel):
    """Deterministic collection of intraprocedural FunctionDFGs for one repository snapshot."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "axiomtrace.dfg.v1"
    repo_id: str
    snapshot_id: str
    content_hash: str = ""
    function_dfgs: tuple[FunctionDFG, ...] = ()
    completeness: str = "COMPLETE"
    diagnostics: tuple[Diagnostic, ...] = ()
