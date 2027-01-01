"""Typed schemas for Python lexical scopes, declarations, references, and closures."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from axiomtrace.core.diagnostics import Diagnostic
from axiomtrace.ir.source_span import SourceSpan


class ScopeKind(StrEnum):
    """Supported Python lexical scope categories."""

    MODULE = "MODULE"
    CLASS = "CLASS"
    FUNCTION = "FUNCTION"
    ASYNC_FUNCTION = "ASYNC_FUNCTION"
    COMPREHENSION = "COMPREHENSION"
    LAMBDA = "LAMBDA"


class SymbolKind(StrEnum):
    """Declared symbol kinds tracked in AXIOMTRACE symbol tables."""

    MODULE = "MODULE"
    CLASS = "CLASS"
    FUNCTION = "FUNCTION"
    ASYNC_FUNCTION = "ASYNC_FUNCTION"
    METHOD = "METHOD"
    PARAMETER = "PARAMETER"
    VARIABLE = "VARIABLE"
    IMPORT_ALIAS = "IMPORT_ALIAS"
    UNKNOWN = "UNKNOWN"


class SymbolResolutionStatus(StrEnum):
    """Declaration resolution status without over-claiming runtime semantics."""

    RESOLVED = "RESOLVED"
    IMPORTED_BINDING = "IMPORTED_BINDING"
    GLOBAL_DECLARED = "GLOBAL_DECLARED"
    NONLOCAL_DECLARED = "NONLOCAL_DECLARED"
    AMBIGUOUS = "AMBIGUOUS"
    DYNAMIC = "DYNAMIC"
    UNRESOLVED = "UNRESOLVED"
    UNSUPPORTED = "UNSUPPORTED"


class ReferenceKind(StrEnum):
    """Syntactic usage role of a symbol reference."""

    READ = "READ"
    WRITE = "WRITE"
    CALL = "CALL"
    ATTRIBUTE_BASE = "ATTRIBUTE_BASE"
    IMPORT_TARGET = "IMPORT_TARGET"
    BASE_CLASS = "BASE_CLASS"
    TYPE_ANNOTATION = "TYPE_ANNOTATION"
    DECORATOR = "DECORATOR"


class ReferenceResolutionStatus(StrEnum):
    """Conservative resolution status for every reference site."""

    RESOLVED = "RESOLVED"
    CANDIDATE = "CANDIDATE"
    DYNAMIC = "DYNAMIC"
    UNRESOLVED = "UNRESOLVED"
    EXTERNAL = "EXTERNAL"
    UNSUPPORTED = "UNSUPPORTED"


class EvidenceProvenance(BaseModel):
    """Source evidence anchoring a symbol, reference, or closure capture."""

    model_config = ConfigDict(frozen=True)

    file_id: str
    relative_path: str
    ir_node_id: str
    span: SourceSpan
    rule: str


class ScopeRecord(BaseModel):
    """Single lexical scope frame with explicit nesting and global/nonlocal directives."""

    model_config = ConfigDict(frozen=True)

    scope_id: str
    kind: ScopeKind
    name: str
    qualified_name: str
    parent_scope_id: str | None
    child_scope_ids: tuple[str, ...] = ()
    file_id: str
    relative_path: str
    span: SourceSpan
    ir_node_id: str
    global_names: tuple[str, ...] = ()
    nonlocal_names: tuple[str, ...] = ()


class SymbolRecord(BaseModel):
    """Canonical symbol declaration record distinct from usage references."""

    model_config = ConfigDict(frozen=True)

    symbol_id: str
    name: str
    qualified_name: str
    kind: SymbolKind
    scope_id: str
    file_id: str
    relative_path: str
    snapshot_id: str
    declaration_span: SourceSpan
    ir_node_id: str
    resolution_status: SymbolResolutionStatus
    shadows_symbol_id: str | None = None
    evidence: EvidenceProvenance


class ReferenceRecord(BaseModel):
    """Recorded identifier reference with explicit resolution classification."""

    model_config = ConfigDict(frozen=True)

    reference_id: str
    name: str
    reference_kind: ReferenceKind
    scope_id: str
    file_id: str
    relative_path: str
    snapshot_id: str
    span: SourceSpan
    ir_node_id: str
    resolution_status: ReferenceResolutionStatus
    target_symbol_id: str | None = None
    candidate_symbol_ids: tuple[str, ...] = ()
    resolution_reason: str = ""
    evidence: EvidenceProvenance


class ClosureCaptureRecord(BaseModel):
    """Recorded lexical capture from an enclosing non-module function/lambda scope."""

    model_config = ConfigDict(frozen=True)

    capture_id: str
    inner_scope_id: str
    outer_scope_id: str
    symbol_name: str
    target_symbol_id: str
    is_nonlocal: bool
    evidence: EvidenceProvenance


class UnsupportedSymbolConstruct(BaseModel):
    """Explicit record for dynamic or unmodeled binding/reference constructs."""

    model_config = ConfigDict(frozen=True)

    record_id: str
    file_id: str
    relative_path: str
    scope_id: str
    ir_node_id: str
    construct_kind: str
    reason: str
    span: SourceSpan


class ModuleSymbolTable(BaseModel):
    """Deterministic lexical scopes, declarations, and references for one module."""

    model_config = ConfigDict(frozen=True)

    file_id: str
    relative_path: str
    module_name: str
    root_scope_id: str
    scopes: tuple[ScopeRecord, ...] = ()
    symbols: tuple[SymbolRecord, ...] = ()
    references: tuple[ReferenceRecord, ...] = ()
    closure_captures: tuple[ClosureCaptureRecord, ...] = ()
    unsupported_constructs: tuple[UnsupportedSymbolConstruct, ...] = ()
    completeness: str
    diagnostics: tuple[Diagnostic, ...] = ()


class RepositorySymbolTable(BaseModel):
    """Top-level serializable symbol table for a repository snapshot."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = Field(default="1.0.0")
    repo_id: str
    snapshot_id: str
    modules: tuple[ModuleSymbolTable, ...] = ()
    completeness: str
    content_hash: str | None = None
