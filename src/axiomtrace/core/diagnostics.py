"""Structured diagnostic models for ingestion, inventory, parsing, and IR."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class DiagnosticSeverity(StrEnum):
    """Severity levels for AXIOMTRACE operational and analysis diagnostics."""

    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class DiagnosticCode(StrEnum):
    """Canonical diagnostic codes across pipeline boundaries."""

    UNSAFE_PATH = "UNSAFE_PATH"
    UNSAFE_SYMLINK_OR_JUNCTION = "UNSAFE_SYMLINK_OR_JUNCTION"
    CASE_COLLISION = "CASE_COLLISION"
    OVERSIZED_FILE = "OVERSIZED_FILE"
    UNREADABLE_FILE = "UNREADABLE_FILE"
    CHANGED_DURING_ANALYSIS = "CHANGED_DURING_ANALYSIS"
    RESOURCE_LIMIT_EXCEEDED = "RESOURCE_LIMIT_EXCEEDED"
    DEADLINE_EXCEEDED = "DEADLINE_EXCEEDED"
    GIT_METADATA_UNAVAILABLE = "GIT_METADATA_UNAVAILABLE"
    UNSUPPORTED_ENCODING = "UNSUPPORTED_ENCODING"
    SYNTAX_ERROR = "SYNTAX_ERROR"
    MISSING_CST_NODE = "MISSING_CST_NODE"
    PARTIAL_PARSE = "PARTIAL_PARSE"
    PARSE_FAILED = "PARSE_FAILED"
    UNSUPPORTED_SYNTAX = "UNSUPPORTED_SYNTAX"
    IR_VALIDATION_ERROR = "IR_VALIDATION_ERROR"
    UNRESOLVED_SYMBOL = "UNRESOLVED_SYMBOL"
    AMBIGUOUS_SYMBOL = "AMBIGUOUS_SYMBOL"
    DYNAMIC_CONSTRUCT = "DYNAMIC_CONSTRUCT"
    SYMBOL_VALIDATION_ERROR = "SYMBOL_VALIDATION_ERROR"


class DiagnosticSpan(BaseModel):
    """Lightweight line/byte reference attached to diagnostics without raw source dumps."""

    model_config = ConfigDict(frozen=True)

    start_byte: int = Field(ge=0)
    end_byte: int = Field(ge=0)
    start_line: int = Field(ge=1)
    start_column: int = Field(ge=0)
    end_line: int = Field(ge=1)
    end_column: int = Field(ge=0)


class Diagnostic(BaseModel):
    """Structured diagnostic event avoiding secret or full-source leakage."""

    model_config = ConfigDict(frozen=True)

    code: DiagnosticCode
    severity: DiagnosticSeverity
    message: str = Field(min_length=1, max_length=512)
    relative_path: str | None = None
    file_id: str | None = None
    span: DiagnosticSpan | None = None
