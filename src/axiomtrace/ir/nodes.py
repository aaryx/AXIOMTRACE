"""Normalized IR node schema, unsupported-construct records, and IRDocument."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from axiomtrace.core.diagnostics import Diagnostic
from axiomtrace.ir.source_span import SourceSpan
from axiomtrace.parsing.diagnostics import ParserMetadata


class IRNodeKind(StrEnum):
    """Language-agnostic normalized IR node kinds (no resolved semantic claims)."""

    MODULE = "MODULE"
    IMPORT = "IMPORT"
    FUNCTION = "FUNCTION"
    ASYNC_FUNCTION = "ASYNC_FUNCTION"
    PARAMETER = "PARAMETER"
    CLASS = "CLASS"
    DECORATOR = "DECORATOR"
    ASSIGNMENT = "ASSIGNMENT"
    CALL = "CALL"
    ATTRIBUTE = "ATTRIBUTE"
    LITERAL = "LITERAL"
    NAME_REF = "NAME_REF"
    OPERATOR = "OPERATOR"
    COLLECTION = "COLLECTION"
    SUBSCRIPT = "SUBSCRIPT"
    TYPE_ANNOTATION = "TYPE_ANNOTATION"
    COMPREHENSION = "COMPREHENSION"
    PATTERN_MATCH = "PATTERN_MATCH"
    CONDITIONAL = "CONDITIONAL"
    LOOP = "LOOP"
    RETURN = "RETURN"
    RAISE = "RAISE"
    TRY_EXCEPT = "TRY_EXCEPT"
    WITH_CONTEXT = "WITH_CONTEXT"
    AWAIT = "AWAIT"
    NOOP_STMT = "NOOP_STMT"
    SYNTAX_ERROR = "SYNTAX_ERROR"
    MISSING_CST = "MISSING_CST"
    UNSUPPORTED = "UNSUPPORTED"


class NormalizationStatus(StrEnum):
    """Normalization completeness status per IR node."""

    NORMALIZED = "NORMALIZED"
    PARTIAL = "PARTIAL"
    UNSUPPORTED = "UNSUPPORTED"


class UnsupportedConstruct(BaseModel):
    """Explicit record of syntax or construct not semantically modeled by MVP IR."""

    model_config = ConfigDict(frozen=True)

    node_id: str
    file_id: str
    cst_type: str
    reason: str
    span: SourceSpan


class IRNode(BaseModel):
    """Single deterministic normalized IR node."""

    model_config = ConfigDict(frozen=True)

    node_id: str
    kind: IRNodeKind
    parent_id: str | None
    child_ids: tuple[str, ...] = ()
    file_id: str
    span: SourceSpan
    symbol_name: str | None = None
    cst_type: str = ""
    normalization_status: NormalizationStatus = NormalizationStatus.NORMALIZED
    unsupported_reason: str | None = None


class IRModule(BaseModel):
    """Normalized IR for a single source file."""

    model_config = ConfigDict(frozen=True)

    file_id: str
    relative_path: str
    file_byte_length: int = Field(ge=0)
    parse_status: str
    completeness: str  # COMPLETE | PARTIAL | INCOMPLETE
    nodes: tuple[IRNode, ...] = ()
    unsupported_constructs: tuple[UnsupportedConstruct, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()


class IRDocument(BaseModel):
    """Top-level serializable Normalized IR package for a repository snapshot."""

    model_config = ConfigDict(frozen=True)

    schema_version: str = "1.0.0"
    repo_id: str
    snapshot_id: str
    manifest_snapshot_id: str
    parser_metadata: tuple[ParserMetadata, ...] = ()
    modules: tuple[IRModule, ...] = ()
    completeness: str  # COMPLETE | PARTIAL | INCOMPLETE
    content_hash: str | None = None
